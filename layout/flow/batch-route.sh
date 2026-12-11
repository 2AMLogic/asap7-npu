#!/usr/bin/env bash
#
# layout/flow/batch-route.sh -- run layout/flow/run.sh as a `repo-script` job on
# the batch fleet (2am infra/aws/repo-script-batch.md), where one long P&R unit
# fits and a shared dispatch worker is not occupied for hours. Submit with:
#
#   <2am>/infra/aws/repo-script-submit.py --source-dir . --script layout/flow/batch-route.sh \
#       --shard "<RECORD_DATE> <FLOW_TIMEOUT_S>" \
#       --shard-output 0:layout/records/<RECORD_DATE>-asap7-n8 \
#       --output layout/records/<RECORD_DATE>-asap7-n8 --issue 105 --capacity on-demand --pip py7zr \
#       --requirements layout/flow/batch-requirements.txt --wait-for-capacity 600
#
# Argument 1 is the record date label (run.sh's RECORD_DATE); argument 2, if
# given, is run.sh's FLOW_TIMEOUT_S and must leave the job's boot, setup and
# collection inside the submitter's --timeout (the image profile's cap: 7200 s
# on heavy, 28800 s on heavylong). The default, 6600 s, is heavy's.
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
export RECORD_DATE="${1:?usage: batch-route.sh RECORD_DATE [FLOW_TIMEOUT_S]}"
for t in klt openroad yosys python3 git /usr/bin/time; do
  if command -v "$t" >/dev/null 2>&1; then echo "batch-route: $t -> $(command -v "$t")"
  else echo "batch-route: MISSING tool: $t" >&2; fi
done
# The pinned klt (layout/flow/batch-requirements.txt) is installed into the job
# venv, which is first on PATH. Refuse to route with any other build: the image's
# klt predates the post-route diagnostics this record depends on (#105).
PIN="$(sed -n 's/^klayout-tools @ .*@\([0-9a-f]\{40\}\)$/\1/p' layout/flow/batch-requirements.txt)"
if [[ "${KLT_PIN_CHECK:-1}" == 1 ]]; then
  [[ -n "${PIN}" ]] || { echo "batch-route: no klt pin in batch-requirements.txt" >&2; exit 2; }
  KLT_METADATA="$(python3 - <<'PY'
import json
from importlib.metadata import PackageNotFoundError, distribution

try:
    dist = distribution("klayout-tools")
except PackageNotFoundError:
    raise SystemExit(0)

direct_url = json.loads(dist.read_text("direct_url.json") or "{}")
print(direct_url.get("vcs_info", {}).get("commit_id", ""))
print(dist.locate_file(""))
PY
)"
  KLT_COMMIT="${KLT_METADATA%%$'\n'*}"
  KLT_LOCATION="${KLT_METADATA#*$'\n'}"
  [[ "${KLT_COMMIT}" == "${PIN}" ]] || { echo "batch-route: klt is not the pinned build (have '${KLT_COMMIT}', want ${PIN}); klt -> $(command -v klt)" >&2; exit 2; }
  echo "batch-route: klt pin ${KLT_COMMIT} (${KLT_LOCATION:-unknown location}); $(klt --version)"
fi
export PATH="$(pwd)/layout/flow/batch-bin:${PATH}"   # uvx stand-in (the image has no uv)
export OPENROAD_THREADS="${OPENROAD_THREADS:-$(nproc)}"
export FLOW_TIMEOUT_S="${2:-${FLOW_TIMEOUT_S:-6600}}"
exec layout/flow/run.sh
