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
# Nothing is placed, CTS'd or re-routed. The parasitics are OpenROAD's
# global-route estimate under the route request's own `library.wire_rc`, at
# the SS corner instead of the flow's TT: a predicted model against ASAP7,
# and "predicted" is how every number in the record is labelled. The memory
# banks get no Liberty (the route's own `macros[].lib: null`), so no arc
# through a macro is timed and the SDF carries none. The SDF is committed
# gzip-compressed (`npu_top_RVT_SS.sdf.gz`; the stream is over 60 MB raw);
# its sha256 is in run.json.
#
# Environment:
#   PDK_ROOT         throwaway ASAP7 root (layout/flow/make-pdk-root.sh plus
#                    sta-add-corners.sh build it if missing)
#                    default: ${TMPDIR:-/tmp}/asap7-npu-pdkroot
#   RECORD_DATE      record date label (default: today, UTC)
#   FLOW_TIMEOUT_S   stop the OpenROAD run after this many seconds (default 1800)
#   OPENROAD_THREADS thread cap applied by bin/openroad (default 2)
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "${HERE}/../.." && pwd)"
cd "${REPO}"

REC_IN="${1:-layout/records/2026-12-08-asap7-n8}"
DATE="${RECORD_DATE:-$(date -u +%F)}"
N="$(basename "${REC_IN}" | sed -nE 's/^.*-n([0-9]+)$/\1/p')"
[[ -n "${N}" ]] || { echo "postroute-sdf.sh: cannot parse the array size from ${REC_IN}" >&2; exit 2; }
OUT="layout/records/${DATE}-sta-postroute-n${N}"
if [[ -e "${OUT}" ]]; then
  echo "postroute-sdf.sh: ${OUT} exists; records are append-only, pass RECORD_DATE" >&2
  exit 1
fi

export PDK_ROOT="${PDK_ROOT:-${TMPDIR:-/tmp}/asap7-npu-pdkroot}"
if [[ ! -f "${PDK_ROOT}/asap7/klt-pdk.json" || ! -d "${PDK_ROOT}/asap7/asap7sc7p5t_28/views" ]] \
   || ! grep -q RVT_SS "${PDK_ROOT}/asap7/klt-pdk.json"; then
  "${HERE}/make-pdk-root.sh" "${PDK_ROOT}"
  "${HERE}/sta-add-corners.sh" "${PDK_ROOT}"
fi
VIEW="${PDK_ROOT}/asap7/asap7sc7p5t_28/views"
LIB="${PDK_ROOT}/asap7/asap7sc7p5t_28/lib"

mkdir -p "${HERE}/postroute-sdf-work"
WORK="$(mktemp -d "${HERE}/postroute-sdf-work/export.XXXXXXXX")"
echo "postroute-sdf.sh: work directory ${WORK}"

# 1. the routed DEF, its net routing removed (postroute-sdf.tcl says why)
gunzip -c "${REC_IN}/npu_top.def.gz" > "${WORK}/npu_top.def"
python3 -I "${HERE}/strip-routed.py" "${WORK}/npu_top.def" "${WORK}/npu_top_unrouted.def"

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

# 3. the route request's own constraint and wire-RC inputs, verbatim
read -r PERIOD WIRE_R WIRE_C < <(python3 -I - "${REC_IN}/request.json" <<'PY'
import json, sys
r = json.load(open(sys.argv[1]))
w = r["library"]["wire_rc"]
print(r["constraints"]["clock_period_ns"], w["resistance_ohm_per_um"], w["capacitance_pf_per_um"])
PY
)

# 4. OpenROAD, timed from outside the tool
export PATH="${HERE}/bin:${PATH}"
START="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
export OPENROAD_SDF_LEF_TECH="${VIEW}/asap7_tech_1x.lef" \
       OPENROAD_SDF_LEF_CELLS="${VIEW}/asap7sc7p5t_28_R.lef" \
       OPENROAD_SDF_LEF_MACRO="${REPO}/layout/macros/npu_sram_bank.lef" \
       OPENROAD_SDF_LIBERTY="${WORK}/asap7sc7p5t_RVT_SS.lib" \
       OPENROAD_SDF_DEF="${WORK}/npu_top_unrouted.def" \
       OPENROAD_SDF_OUT="${WORK}/npu_top_RVT_SS.sdf" \
       OPENROAD_SDF_RPT="${WORK}/npu_top_ss.rpt" \
       OPENROAD_POSTROUTE_PERIOD_NS="${PERIOD}" \
       OPENROAD_POSTROUTE_WIRE_R_OHM_PER_UM="${WIRE_R}" \
       OPENROAD_POSTROUTE_WIRE_C_PF_PER_UM="${WIRE_C}"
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
    layout/macros/npu_sram_bank.lef layout/flow/postroute-sdf.sh layout/flow/postroute-sdf.tcl layout/flow/strip-routed.py
  sha256sum "${VIEW}/asap7_tech_1x.lef" "${VIEW}/asap7sc7p5t_28_R.lef" "${LIB}"/*_RVT_SS_*.lib \
    | sed "s#  ${PDK_ROOT}/#  <PDK_ROOT>/#"
  echo "sha256 (merged, not committed)  $(sha256sum "${WORK}/asap7sc7p5t_RVT_SS.lib" | cut -d' ' -f1)  asap7sc7p5t_RVT_SS.lib"
  echo "sha256 (gunzipped stream)  $(gunzip -c "${OUT}/npu_top_RVT_SS.sdf.gz" | sha256sum | cut -d' ' -f1)  npu_top_RVT_SS.sdf"
  sha256sum "${OUT}/npu_top_RVT_SS.sdf.gz" | sed "s#  ${OUT}/#  #"
} > "${OUT}/inputs.sha256"
{
  echo "openroad: $(openroad -version 2>&1 | sed -n '1s/[[:space:]]*$//p')"
  echo "pdk: The-OpenROAD-Project/asap7sc7p5t_28 @ f970bd3c3292b79ae4d022a3ec80533534614066 (rtl/synth/make-pdk-root.sh pin)"
  echo "liberty corner: RVT_SS, asap7sc7p5t_28_RVT_SS (0.63 V / 100 C), five normalised files merged into one library"
  echo "openroad_threads: ${OPENROAD_THREADS:-2}"
} > "${OUT}/tool-versions.txt"
python3 -I - "${OUT}" "${REC_IN}" "${RC}" "${START}" "${END}" "${PERIOD}" "${WIRE_R}" "${WIRE_C}" \
  "${OPENROAD_THREADS:-2}" <<'PY'
import json, os, re, sys
out, rec_in, rc, start, end, period, wire_r, wire_c, threads = sys.argv[1:10]
tv = open(os.path.join(out, "time-v.txt")).read()
def tv_get(pattern):
    m = re.search(pattern, tv)
    return m.group(1) if m else None
wall = tv_get(r"Elapsed \(wall clock\) time \(h:mm:ss or m:ss\): (\S+)")
secs = sum(float(v) * 60 ** i for i, v in enumerate(reversed(wall.split(":")))) if wall else None
peak = tv_get(r"Maximum resident set size \(kbytes\): (\d+)")
hashes = {}
for line in open(os.path.join(out, "inputs.sha256")):
    parts = line.split()
    if len(parts) == 2 and len(parts[0]) == 64:
        hashes[parts[1]] = parts[0]
    elif parts[:3] == ["sha256", "(gunzipped", "stream)"]:
        hashes[parts[4]] = parts[3]
meta = {
    "schema": "sta-postroute-record/1",
    "record_id": os.path.basename(out),
    "route_record": rec_in,
    "outcome": "finished" if rc == "0" else "did_not_finish",
    "openroad_exit_code": int(rc),
    "openroad_threads": int(threads),
    "wall_seconds": secs,
    "peak_rss_kib": int(peak) if peak else None,
    "started_utc": start,
    "ended_utc": end,
    "route_record_sha256": {k: v for k, v in hashes.items() if k.startswith(rec_in)},
    "sdf": {
        "file": "npu_top_RVT_SS.sdf.gz",
        "sha256_gz": hashes["npu_top_RVT_SS.sdf.gz"],
        "sha256_stream": hashes.get("npu_top_RVT_SS.sdf"),
    },
    "inputs": {
        "clock_period_ns": float(period),
        "wire_rc": {"resistance_ohm_per_um": float(wire_r), "capacitance_pf_per_um": float(wire_c)},
        "wire_rc_command_units": {"resistance": "kohm/um", "capacitance": "pF/um"},
        "liberty_corner": "RVT_SS",
        "parasitics": "OpenROAD global-route estimate (flow/postroute-sdf.tcl)",
        "macro_liberty": None,
    },
    "basis": "predicted",
}
json.dump(meta, open(os.path.join(out, "run.json"), "w"), indent=2, sort_keys=True)
print(f"postroute-sdf.sh: record {out} (openroad exit {rc}, {secs}s, {peak} KiB)")
PY
