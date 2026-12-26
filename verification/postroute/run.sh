#!/usr/bin/env bash
#
# verification/postroute/run.sh -- the bit-exact suite on the post-route
# gate-level netlist with SS SDF back-annotation (issue #82), through the
# pinned `klt functional-verification`. One run of the request in this
# directory; the tool's transcripts and response land in work/.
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

KLT="${KLT:-uvx --from klayout-tools[functional-verification] @ git+https://github.com/2AMLogic/klayout-tools@ce6583fe1e8ffc01c8e47731a19f5e8abc217f15 klt}"
SDF_RECORD="${SDF_RECORD:-layout/records/2026-12-26-sta-postroute-n8}"
export NPU_SEED="${NPU_SEED:-1041897654}"
export ARRAY_N="${ARRAY_N:-8}"

mkdir -p "${HERE}/work"
gunzip -c "${SDF_RECORD}/npu_top_RVT_SS.sdf.gz" > "${HERE}/work/npu_top_RVT_SS.sdf"
echo "sdf stream sha256 $(sha256sum "${HERE}/work/npu_top_RVT_SS.sdf" | cut -d' ' -f1)"
echo "netlist sha256   $(sha256sum layout/records/2026-12-08-asap7-n8/npu_top_postroute.v | cut -d' ' -f1)"

REQ="${HERE}/functional-verification-request.json"
if [[ -n "${TESTCASE:-}" ]]; then
  # beside the committed request, so its relative paths still resolve
  REQ="${HERE}/functional-verification-request.${TESTCASE}.json"
  python3 -I - "${HERE}/functional-verification-request.json" "${REQ}" "${TESTCASE}" <<'PY'
import json, sys
r = json.load(open(sys.argv[1]))
r["testbench"]["testcase"] = sys.argv[2]
json.dump(r, open(sys.argv[2], "w"), indent=2)
PY
fi
exec ${KLT} functional-verification "${REQ}" --format json
