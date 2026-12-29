#!/usr/bin/env bash
#
# layout/flow/batch-route.sh -- run layout/flow/run.sh as a `repo-script` job on
# the batch fleet (2am infra/aws/repo-script-batch.md), where one long P&R unit
# fits and a shared dispatch worker is not occupied for hours. Submit with:
#
#   <2am>/infra/aws/repo-script-submit.py --source-dir . --script layout/flow/batch-route.sh \
#       --shard "<RECORD_DATE> <FLOW_TIMEOUT_S> [<DEF_RECORD> <DEF_GZ_SHA256> <VIA_PAD_MAX_PLACEMENTS> <KLT_STACK_INTERVAL_S>]" \
#       --shard-output 0:layout/records/<RECORD_DATE>-asap7-n8 \
#       --output layout/records/<RECORD_DATE>-asap7-n8 --issue 105 --capacity on-demand --pip py7zr \
#       --requirements layout/flow/batch-requirements.txt --wait-for-capacity 600
#
# A full route may instead take request options as arguments 3 and on, each
# `VIA_IN_PIN=<bottom>:<top>` or `VIA_PAD_MAX_PLACEMENTS=<n>` (run.sh):
#       --shard "<RECORD_DATE> <FLOW_TIMEOUT_S> VIA_IN_PIN=M1:M2 VIA_PAD_MAX_PLACEMENTS=1000000"
#
# Argument 1 is the record date label (run.sh's RECORD_DATE); argument 2, if
# given, is run.sh's FLOW_TIMEOUT_S and must leave the job's boot, setup and
# collection inside the submitter's --timeout (the image profile's cap: 7200 s
# on heavy, 28800 s on heavylong). The default, 6600 s, is heavy's.
#
# With arguments 3 and 4 (a routed-DEF record and the sha256 of its committed
# npu_top.def.gz) the job runs merge-def.sh, the DEF->GDS merge alone, instead
# of run.sh; its record is layout/records/<RECORD_DATE>-from-def-asap7-n8.
# Argument 5, optional, is merge-def.sh's VIA_PAD_MAX_PLACEMENTS: the bound on
# top-level via placements at which klt's ASAP7 via_pad_trim pass stops
# (klayout-tools#11779). The n8 block has 782,073 against a default of 100,000,
# so a DEF replay that wants the trim run names it. Argument 6, optional, is
# that runner's KLT_STACK_INTERVAL_S, the interval of its Python stack sampler
# (default 0: no sampler; a number of seconds arms it).
#
# With hand-written PDN straps the route stage alone ran past 105 minutes on
# 16 vCPU for the n8 netlist (layout/records/2026-12-07-asap7-n8), more than
# heavy's cap holds. The request now takes klt's asap7 PDN preset
# (make-request.py), the route converges, and the flow finishes well inside
# the cap; the measured wall time is in layout/records/2026-12-08-asap7-n8.
#
# The instance's tools are the batch image's; the first lines of the log say
# which are missing if the image cannot run the flow. OpenROAD threads default
# to the instance's cores here (the 2-thread cap in run.sh is for the shared
# worker only).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
export RECORD_DATE="${1:?usage: batch-route.sh RECORD_DATE [FLOW_TIMEOUT_S [DEF_RECORD DEF_GZ_SHA256 [VIA_PAD_MAX_PLACEMENTS [KLT_STACK_INTERVAL_S]]]]}"
for t in openroad yosys python3 git /usr/bin/time; do
  if command -v "$t" >/dev/null 2>&1; then echo "batch-route: $t -> $(command -v "$t")"
  else echo "batch-route: MISSING tool: $t" >&2; fi
done
# The job venv is first on PATH. Use the CLI installed by the verified
# distribution for both the version log and the route.
PIN="$(sed -n 's/^klayout-tools @ .*@\([0-9a-f]\{40\}\)$/\1/p' layout/flow/batch-requirements.txt)"
[[ -n "${PIN}" ]] || { echo "batch-route: no klt pin in batch-requirements.txt" >&2; exit 2; }
KLT="$(python3 -I - "$PIN" <<'PY'
import json
import os
import sys
import sysconfig
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path

try:
    dist = distribution("klayout-tools")
except PackageNotFoundError:
    sys.exit("batch-route: klayout-tools is missing from the job's Python environment")

direct_url = json.loads(dist.read_text("direct_url.json") or "{}")
commit = direct_url.get("vcs_info", {}).get("commit_id", "")
pin = sys.argv[1]
if commit != pin:
    sys.exit(f"batch-route: klt is not the pinned build (have {commit!r}, want {pin})")

cli = Path(sysconfig.get_path("scripts")) / "klt"
if not any(os.path.abspath(dist.locate_file(file)) == str(cli) for file in dist.files or ()):
    sys.exit(f"batch-route: pinned distribution has no installed klt executable at {cli}")
if cli.is_symlink() or not cli.is_file() or not os.access(cli, os.X_OK):
    sys.exit(f"batch-route: pinned klt is not an executable file at {cli}")
print(cli)
PY
)" || exit 2
KLT_VERSION="$("$KLT" --version)"
echo "batch-route: klt pin ${PIN} (${KLT}); ${KLT_VERSION}"
export KLT
export KLT_COMMIT="${PIN}"
export PATH="$(pwd)/layout/flow/batch-bin:${PATH}"   # uvx stand-in (the image has no uv)
export OPENROAD_THREADS="${OPENROAD_THREADS:-$(nproc)}"
export FLOW_TIMEOUT_S="${2:-${FLOW_TIMEOUT_S:-6600}}"
if [[ "${3:-}" == VIA_IN_PIN=* || "${3:-}" == VIA_PAD_MAX_PLACEMENTS=* ]]; then
  for opt in "${@:3}"; do
    case "${opt}" in
      VIA_IN_PIN=?*|VIA_PAD_MAX_PLACEMENTS=?*) export "${opt?}" ;;
      *) echo "batch-route: unknown route option: ${opt}" >&2; exit 2 ;;
    esac
  done
elif [[ -n "${3:-}" ]]; then
  if [[ -n "${5:-}" ]]; then export VIA_PAD_MAX_PLACEMENTS="${5}"; fi
  if [[ -n "${6:-}" ]]; then export KLT_STACK_INTERVAL_S="${6}"; fi
  exec layout/flow/merge-def.sh "$3" "${4:?argument 4 is the sha256 of the DEF record npu_top.def.gz}"
fi
exec layout/flow/run.sh
