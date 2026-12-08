#!/usr/bin/env bash
#
# layout/flow/batch-route.sh -- run layout/flow/run.sh as a `repo-script` job on
# the batch fleet (2am infra/aws/repo-script-batch.md), where one long P&R unit
# fits and a shared dispatch worker is not occupied for hours. Submit with:
#
#   <2am>/infra/aws/repo-script-submit.py --source-dir . --script layout/flow/batch-route.sh \
#       --shard "<RECORD_DATE> <FLOW_TIMEOUT_S>" \
#       --shard-output 0:layout/records/<RECORD_DATE>-asap7-n8 \
#       --output layout/records/<RECORD_DATE>-asap7-n8 --issue 23 --capacity on-demand --pip py7zr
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
export PATH="$(pwd)/layout/flow/batch-bin:${PATH}"   # uvx stand-in (the image has no uv)
export OPENROAD_THREADS="${OPENROAD_THREADS:-$(nproc)}"
export FLOW_TIMEOUT_S="${2:-${FLOW_TIMEOUT_S:-6600}}"
exec layout/flow/run.sh
