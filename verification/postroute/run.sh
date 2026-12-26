#!/usr/bin/env bash
#
# verification/postroute/run.sh -- the bit-exact suite on the post-route
# gate-level netlist with SS SDF back-annotation (issue #82), through the
# pinned `klt functional-verification`. One run of the request in this
# directory. Each invocation gets its own work/run.*/ holding its SDF, its
# copy of the request and klt's output directory, so concurrent runs cannot
# replace each other's verified inputs.
#
#   verification/postroute/run.sh
#
# Not a results writer: this only runs the request. A run worth keeping is
# copied into verification/records/ by hand as a new append-only record
# (record.json there says what was run and what came back).
#
# Environment:
#   KLT         the klt command (word-split). Default: the workflow pin
#               (.github/workflows/signoff.yml) with its cocotb extra, via uvx.
#   SDF_RECORD  layout record holding npu_top_RVT_SS.sdf.gz
#               (layout/flow/postroute-sdf.sh writes it)
#   NPU_SEED    random-test seed of the stamped suite (default: the RTL
#               record's 1041897654, so the same vectors are drawn)
#   ARRAY_N     default 8: the gate-level netlist has no parameter, and the
#               stamped bench reads the size from the environment
#   TESTCASE    optional: one @cocotb.test() name, for a probe
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "${HERE}/../.." && pwd)"
cd "${REPO}"

if [[ -n "${KLT:-}" ]]; then
  read -r -a klt_cmd <<< "${KLT}"
else
  pin="$(sed -nE 's#.*klayout-tools@([a-f0-9]{40})".*#\1#p' .github/workflows/signoff.yml)"
  [[ "${pin}" =~ ^[a-f0-9]{40}$ ]] || { echo "Expected one klt pin in signoff.yml" >&2; exit 1; }
  klt_cmd=(uvx --from "klayout-tools[functional-verification] @ git+https://github.com/2AMLogic/klayout-tools@${pin}" klt)
fi
SDF_RECORD="${SDF_RECORD:-layout/records/2026-12-26-spef-sta-postroute-n8}"
export NPU_SEED="${NPU_SEED:-1041897654}"
export ARRAY_N="${ARRAY_N:-8}"

mkdir -p "${HERE}/work"
RUN="$(mktemp -d "${HERE}/work/run.XXXXXXXX")"
REQ="${RUN}/request.json"
echo "run.sh: run directory ${RUN}" >&2
python3 -I "${HERE}/materialize.py" "${SDF_RECORD}" "${REQ}" "${TESTCASE:-}"
exec "${klt_cmd[@]}" functional-verification "${REQ}" --format json
