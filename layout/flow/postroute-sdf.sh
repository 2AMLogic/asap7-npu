#!/usr/bin/env bash
#
# layout/flow/postroute-sdf.sh [ROUTE_RECORD] -- the post-route SS SDF of the
# routed n<N> design (issue #82): one `openroad` run of flow/postroute-sdf.tcl
# over the committed routed DEF, written as an append-only record
# layout/records/<RECORD_DATE>-sta-postroute-n<N>/ (default date: today, UTC;
# refuses an existing one).
#
#   layout/flow/postroute-sdf.sh                       # the 2026-12-08 route
#   RECORD_DATE=2027-01-01 layout/flow/postroute-sdf.sh layout/records/<date>-asap7-n<N>
#
# Nothing is placed, CTS'd or re-routed. The parasitics are the OpenRCX SPEF
# of that routed DEF, committed by the post-route STA record (SPEF_RECORD),
# read back at the SS corner: a predicted model against ASAP7, and
# "predicted" is how every number in the record is labelled. The DEF, the
# netlist and the SPEF's source DEF are checked against their records before
# anything runs; the SPEF archive is unpacked once, checked against its own
# record's digest before PDK setup, and that file is the one OpenROAD reads.
# The memory banks get no Liberty (the route's own `macros[].lib: null`), so
# no arc through a macro is timed; the SDF still carries the INTERCONNECT
# entries to and from their pins. The SDF is committed gzip-compressed
# (`npu_top_RVT_SS.sdf.gz`; the stream is over 60 MB raw); its sha256 is in
# run.json.
#
# Environment:
#   PDK_ROOT         throwaway ASAP7 root (layout/flow/make-pdk-root.sh plus
#                    sta-add-corners.sh build it if missing)
#                    default: ${TMPDIR:-/tmp}/asap7-npu-pdkroot
#   SPEF_RECORD      record holding npu_top.spef.gz, extracted from ROUTE_RECORD's
#                    DEF (default: layout/records/2026-12-26-sta-postroute-asap7-n8)
#   RECORD_DATE      record date label (default: today, UTC)
#   FLOW_TIMEOUT_S   stop the OpenROAD run after this many seconds (default 1800)
#   OPENROAD_THREADS thread cap applied by bin/openroad (default 2)
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "${HERE}/../.." && pwd)"
cd "${REPO}"

REC_IN="$(realpath --relative-to="${REPO}" -- "${1:-layout/records/2026-12-08-asap7-n8}")"
DATE="${RECORD_DATE:-$(date -u +%F)}"
N="$(basename "${REC_IN}" | sed -nE 's/^.*-n([0-9]+)$/\1/p')"
[[ -n "${N}" ]] || { echo "postroute-sdf.sh: cannot parse the array size from ${REC_IN}" >&2; exit 2; }
OUT="layout/records/${DATE}-sta-postroute-n${N}"
if [[ -e "${OUT}" ]]; then
  echo "postroute-sdf.sh: ${OUT} exists; records are append-only, pass RECORD_DATE" >&2
  exit 1
fi

# The route record pins the DEF and netlist; the SPEF record pins the DEF it
# was extracted from. The SPEF's own digest is checked where it is unpacked.
SPEF_RECORD="$(realpath --relative-to="${REPO}" -- "${SPEF_RECORD:-layout/records/2026-12-26-sta-postroute-asap7-n8}")"
python3 -I - "${HERE}" "${REC_IN}" "${SPEF_RECORD}" <<'PY'
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from record_common import verify_route_artifacts

route, spef = map(Path, sys.argv[2:])
try:
    record = verify_route_artifacts(route, ("npu_top.def.gz", "npu_top_postroute.v"))
except ValueError as error:
    sys.exit(f"postroute-sdf.sh: {error}")
sources = [l.split()[0] for l in (spef / "inputs.sha256").read_text().splitlines()
           if l.endswith("/npu_top.def.gz")]
if sources != [record["artifact_sha256"]["npu_top.def.gz"]]:
    sys.exit(f"postroute-sdf.sh: {spef} was not extracted from the DEF of {route}")
PY

mkdir -p "${HERE}/postroute-sdf-work"
WORK="$(mktemp -d "${HERE}/postroute-sdf-work/export.XXXXXXXX")"
# Clean up this invocation's scratch if any input or PDK preparation fails.
trap 'rm -rf -- "${WORK}"' EXIT
python3 -I - "${SPEF_RECORD}" "${WORK}/npu_top.spef" "${HERE}" <<'PY'
import re, sys, zlib
from pathlib import Path

# `python3 -I` keeps the flow directory off sys.path, and a heredoc has no
# __file__ to take it from: the script passes it.
sys.path.insert(0, sys.argv[3])
from spef_common import unpack_spef

spef, target = map(Path, sys.argv[1:3])
# This is the export's own rule, looser than STA replay's (spef_common.py): the
# record's `without *DATE:` digests as a set, so a custom SPEF_RECORD needs no
# raw pin and its *DATE line may be any.
want = set(re.findall(r"without \*DATE: ([0-9a-f]{64})",
                      (spef / "spef-derivation/determinism.txt").read_text()))
archive = spef / "npu_top.spef.gz"
try:
    _, digest = unpack_spef(archive, target, (b"*DATE",), strict_gzip=True)
except (OSError, zlib.error) as error:
    sys.exit(f"postroute-sdf.sh: {archive}: {error}")
if want != {digest}:
    sys.exit(f"postroute-sdf.sh: SHA-256 mismatch: {archive}")
PY

export PDK_ROOT="${PDK_ROOT:-${TMPDIR:-/tmp}/asap7-npu-pdkroot}"
if [[ ! -f "${PDK_ROOT}/asap7/klt-pdk.json" || ! -d "${PDK_ROOT}/asap7/asap7sc7p5t_28/views" ]] \
   || ! grep -q RVT_SS "${PDK_ROOT}/asap7/klt-pdk.json"; then
  "${HERE}/make-pdk-root.sh" "${PDK_ROOT}"
  "${HERE}/sta-add-corners.sh" "${PDK_ROOT}"
fi
VIEW="${PDK_ROOT}/asap7/asap7sc7p5t_28/views"
LIB="${PDK_ROOT}/asap7/asap7sc7p5t_28/lib"

# 1. Expand the DEF alongside the verified SPEF.
gunzip -c "${REC_IN}/npu_top.def.gz" > "${WORK}/npu_top.def"

# 2. one Liberty: the route's SS corner, five files, one header (they are
#    normalised to identical headers; the first file's is used)
python3 -I - "${LIB}" "${WORK}/asap7sc7p5t_RVT_SS.lib" <<'PY'
import glob, sys
lib, out = sys.argv[1], sys.argv[2]
files = sorted(glob.glob(lib + "/*_RVT_SS_*.lib"))
assert len(files) == 5, files
first = open(files[0], errors="replace").read()
parts = [first[:first.index("  cell (")]]
for p in files:
    t = open(p, errors="replace").read()
    body = t[t.index("  cell ("):].rstrip()
    assert body.endswith("}"), p
    parts.append(body[:-1].rstrip() + "\n")
parts.append("}\n")
open(out, "w").write("".join(parts))
PY

# 3. the route request's own clock period
PERIOD="$(python3 -I -c 'import json, sys; print(json.load(open(sys.argv[1]))["constraints"]["clock_period_ns"])' \
  "${REC_IN}/request.json")"

# 4. OpenROAD, timed from outside the tool. Keep its work directory for diagnostics.
trap - EXIT
echo "postroute-sdf.sh: work directory ${WORK}"
export PATH="${HERE}/bin:${PATH}"
START="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
export OPENROAD_SDF_LEF_TECH="${VIEW}/asap7_tech_1x.lef" \
       OPENROAD_SDF_LEF_CELLS="${VIEW}/asap7sc7p5t_28_R.lef" \
       OPENROAD_SDF_LEF_MACRO="${REPO}/layout/macros/npu_sram_bank.lef" \
       OPENROAD_SDF_LIBERTY="${WORK}/asap7sc7p5t_RVT_SS.lib" \
       OPENROAD_SDF_DEF="${WORK}/npu_top.def" \
       OPENROAD_SDF_SPEF="${WORK}/npu_top.spef" \
       OPENROAD_SDF_OUT="${WORK}/npu_top_RVT_SS.sdf" \
       OPENROAD_SDF_RPT="${WORK}/npu_top_ss.rpt" \
       OPENROAD_POSTROUTE_PERIOD_NS="${PERIOD}"
RC=0
env time -v -o "${WORK}/time-v.txt" timeout --kill-after=60 "${FLOW_TIMEOUT_S:-1800}" \
  openroad -exit -no_init "${HERE}/postroute-sdf.tcl" > "${WORK}/openroad.log" 2>&1 || RC=$?
END="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
if [[ "${RC}" -ne 0 || ! -s "${WORK}/npu_top_RVT_SS.sdf" ]]; then
  echo "postroute-sdf.sh: openroad exit ${RC}; see ${WORK}/openroad.log" >&2
  exit 1
fi

# 5. record
mkdir "${OUT}"
python3 -I - "${WORK}" "${OUT}" "${REPO}" "${PDK_ROOT}" <<'PY'
from pathlib import Path
import sys

work, out, repo, pdk = map(Path, sys.argv[1:])
for name in ("openroad.log", "time-v.txt"):
    with (work / name).open() as src, (out / name).open("w") as dst:
        for line in src:
            if "STA-1212" in line:
                continue
            line = line.replace(str(pdk), "<PDK_ROOT>").replace(str(work), "<work>")
            dst.write(line.replace(str(repo), "<checkout>"))
PY
gzip -n -9 -c "${WORK}/npu_top_RVT_SS.sdf" > "${OUT}/npu_top_RVT_SS.sdf.gz"
cp "${WORK}/npu_top_ss.rpt" "${OUT}/"
{
  sha256sum "${REC_IN}/npu_top.def.gz" "${REC_IN}/npu_top_postroute.v" "${REC_IN}/request.json" \
    "${SPEF_RECORD}/npu_top.spef.gz" \
    layout/macros/npu_sram_bank.lef layout/flow/postroute-sdf.sh layout/flow/postroute-sdf.tcl \
    layout/flow/record_common.py layout/flow/spef_common.py
  sha256sum "${VIEW}/asap7_tech_1x.lef" "${VIEW}/asap7sc7p5t_28_R.lef" "${LIB}"/*_RVT_SS_*.lib \
    | sed "s#  ${PDK_ROOT}/#  <PDK_ROOT>/#"
  echo "sha256 (merged, not committed)  $(sha256sum "${WORK}/asap7sc7p5t_RVT_SS.lib" | cut -d' ' -f1)  asap7sc7p5t_RVT_SS.lib"
} > "${OUT}/inputs.sha256"
{
  echo "openroad: $(openroad -version 2>&1 | sed -n '1s/[[:space:]]*$//p')"
  echo "pdk: The-OpenROAD-Project/asap7sc7p5t_28 @ f970bd3c3292b79ae4d022a3ec80533534614066 (rtl/synth/make-pdk-root.sh pin)"
  echo "liberty corner: RVT_SS, asap7sc7p5t_28_RVT_SS (0.63 V / 100 C), five normalised files merged into one library"
  echo "openroad_threads: ${OPENROAD_THREADS:-2}"
} > "${OUT}/tool-versions.txt"
python3 -I - "${OUT}" "${REC_IN}" "${RC}" "${START}" "${END}" "${PERIOD}" \
  "${OPENROAD_THREADS:-2}" "${SPEF_RECORD}" "${HERE}" <<'PY'
import gzip, hashlib, json, os, re, sys

# `python3 -I` keeps the flow directory off sys.path, and a heredoc has no
# __file__ to take it from: the script passes it.
sys.path.insert(0, sys.argv[9])
from record_common import parse_gnu_time, sha256

out, rec_in, rc, start, end, period, threads, spef_rec = sys.argv[1:9]
tv = open(os.path.join(out, "time-v.txt")).read()
secs, peak = parse_gnu_time(tv)
hashes = {}
for line in open(os.path.join(out, "inputs.sha256")):
    parts = line.rstrip("\n").split(maxsplit=1)
    if len(parts) == 2 and len(parts[0]) == 64:
        hashes[parts[1]] = parts[0]
# Annotation coverage: what OpenSTA left unannotated after read_spef, and what
# the SDF holds, with the entries that touch a memory bank counted apart.
log = open(os.path.join(out, "openroad.log")).read()
def drivers(kind):
    m = re.search(rf"Found (\d+) {kind} drivers", log)
    return int(m.group(1)) if m else None
bank_decl = re.compile(r"^ *npu_sram_bank \\(\S+)")
with open(os.path.join(rec_in, "npu_top_postroute.v")) as netlist:
    banks = [match[1] for line in netlist if (match := bank_decl.match(line))]
total = nonzero = bank = bank_zero = bank_clk = 0
# The one decompression of the SDF: hash the exact bytes while counting. A
# damaged archive raises here, before its digests or run.json are written.
archive = os.path.join(out, "npu_top_RVT_SS.sdf.gz")
stream = hashlib.sha256()
with gzip.open(archive, "rb") as f:
    for raw in f:
        stream.update(raw)
        if b"(INTERCONNECT " not in raw:
            continue
        line = raw.decode()
        zero = not any(float(v) for v in re.findall(r"-?\d+\.\d+", line.split(None, 3)[3]))
        total += 1
        nonzero += not zero
        pins = line.replace("\\", "").split()[1:3]
        hit = [p for p in pins if p.rsplit(".", 1)[0] in banks]
        if hit:
            bank += 1
            bank_zero += zero
            bank_clk += any(p.endswith(".clk") for p in hit)
sha256_stream, sha256_gz = stream.hexdigest(), sha256(archive)
with open(os.path.join(out, "inputs.sha256"), "a") as f:
    f.write(f"sha256 (gunzipped stream)  {sha256_stream}  npu_top_RVT_SS.sdf\n"
            f"{sha256_gz}  npu_top_RVT_SS.sdf.gz\n")
annotation = {
    "unannotated_drivers": drivers("unannotated"),
    "partially_annotated_drivers": drivers("partially unannotated"),
    "interconnect_entries": total,
    "interconnect_nonzero": nonzero,
    "bank_instances": len(banks),
    "bank_interconnect_entries": bank,
    "bank_interconnect_zero": bank_zero,
    "bank_clock_interconnect_entries": bank_clk,
    "bank_iopath_entries": 0,
}
meta = {
    "schema": "sta-postroute-record/1",
    "record_id": os.path.basename(out),
    "route_record": rec_in,
    "outcome": "finished" if rc == "0" else "did_not_finish",
    "openroad_exit_code": int(rc),
    "openroad_threads": int(threads),
    "wall_seconds": secs,
    "peak_rss_kib": peak,
    "peak_rss_note": "GNU time's maximum RSS of the host-side process it ran; with the Docker `openroad` wrapper that is the wrapper only, and the containerized engine's peak is unmeasured",
    "started_utc": start,
    "ended_utc": end,
    "route_record_sha256": {k: v for k, v in hashes.items() if os.path.dirname(k) == rec_in},
    "sdf": {
        "file": "npu_top_RVT_SS.sdf.gz",
        "sha256_gz": sha256_gz,
        "sha256_stream": sha256_stream,
    },
    "inputs": {
        "clock_period_ns": float(period),
        "liberty_corner": "RVT_SS",
        "parasitics": "OpenRCX SPEF of the routed DEF (read_spef)",
        "spef": {"record": spef_rec, "sha256_gz": hashes[spef_rec + "/npu_top.spef.gz"]},
        "macro_liberty": None,
    },
    "annotation": annotation,
    "basis": "predicted",
}
json.dump(meta, open(os.path.join(out, "run.json"), "w"), indent=2, sort_keys=True)
print(f"postroute-sdf.sh: record {out} (openroad exit {rc}, {secs}s, {peak} KiB)")
PY
