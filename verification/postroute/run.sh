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
python3 -I - "${SDF_RECORD}" "${HERE}/functional-verification-request.json" "${REQ}" "${TESTCASE:-}" <<'PY'
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import sys

record, request, output = map(Path, sys.argv[1:4])
run = json.loads((record / "run.json").read_text())
fv = json.loads(request.read_text())
netlist = (request.parent / fv["sources"][0]).resolve()
sdf = run["sdf"]
archive = record / sdf["file"]
stream = output.parent / sdf["file"].removesuffix(".gz")

def check(path, expected):
    with path.open("rb") as source:
        actual = hashlib.file_digest(source, "sha256").hexdigest()
    if actual != expected:
        sys.exit(f"SHA-256 mismatch: {path}")
    print(f"{actual}  {path}", file=sys.stderr)

check(netlist, run["route_record_sha256"][str(netlist.relative_to(Path.cwd()))])
check(archive, sdf["sha256_gz"])
with gzip.open(archive, "rb") as source, stream.open("wb") as dest:
    shutil.copyfileobj(source, dest)
check(stream, sdf["sha256_stream"])
# The copy lives in the run directory, so its paths are made absolute.
fv["sources"] = [str((request.parent / s).resolve()) for s in fv["sources"]]
bench = fv["testbench"]
bench["search_path"] = str((request.parent / bench["search_path"]).resolve())
fv["options"]["sdf"]["file"] = str(stream.resolve())
if sys.argv[4]:
    bench["testcase"] = sys.argv[4]
output.write_text(json.dumps(fv, indent=2))
PY
exec "${klt_cmd[@]}" functional-verification "${REQ}" --format json
