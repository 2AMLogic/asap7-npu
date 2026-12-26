#!/usr/bin/env bash
#
# layout/flow/sta-postroute.sh [SYNTH_RECORD] -- post-route multi-corner `klt
# sta` on a committed routed n<N> DEF (issue #81), with the SPEF derived on the
# way. One record under layout/records/:
#
#   layout/flow/sta-postroute.sh                    # 2.0 ns (the fallback), SPEF-annotated
#   PERIOD_NS=1.0 layout/flow/sta-postroute.sh      # the 1.0 ns target
#   STA_SPEF=none layout/flow/sta-postroute.sh      # no SPEF: LEF/DEF parasitics only
#
# The SPEF comes from OpenROAD's own extractor (OpenRCX), run by
# sta-postroute-rcx.tcl on the committed routed DEF and the LEF views alone
# (no GDS and no DEF-to-GDS merge, so it does not need a layer-mapped stream):
# the DEF is decompressed from DEF_RECORD and its gzip verified against the
# record's run.json, the rules file is taken out of the OpenROAD image the
# `openroad` on PATH runs (sha256-checked against the pin below), and the
# extraction runs twice so the record shows whether the SPEF reproduces
# (byte for byte apart from OpenROAD's *DATE line). A run that does not finish
# inside FLOW_TIMEOUT_S is recorded too.
#
# Environment (besides runner-setup.sh's): PERIOD_NS (clock period, default
# 2.0), STA_SPEF (extracted | none, default extracted), DEF_RECORD (default
# layout/records/2026-12-08-asap7-n8), FLOW_TIMEOUT_S (default 3600).
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "${HERE}/../.." && pwd)"
cd "${REPO}"
. "${HERE}/runner-setup.sh"

PERIOD_NS="${PERIOD_NS:-2.0}"
STA_SPEF="${STA_SPEF:-extracted}"
DEF_RECORD="${DEF_RECORD:-layout/records/2026-12-08-asap7-n8}"
[[ -f "${DEF_RECORD}/npu_top.def.gz" && -f "${DEF_RECORD}/run.json" ]] \
  || die "not a routed DEF record: ${DEF_RECORD}"
case "${STA_SPEF}" in
  extracted) LABEL="sta-postroute" ;;
  none) LABEL="sta-postroute-nospef" ;;
  *) die "STA_SPEF must be extracted or none: ${STA_SPEF}" ;;
esac

OUT="layout/records/${DATE}-${LABEL}-asap7-n${N}"
refuse_existing_record
WORK="${HERE}/sta-postroute-work/${LABEL}"
rm -rf "${WORK}"
mkdir -p "${WORK}/sta-inputs" "${WORK}/gen-libs" "${WORK}/spef-derivation"

# 1. PDK root: TT Liberty + physical views, then the SS/FF corner groups
warm_pdk_root
"${HERE}/sta-add-corners.sh" "${PDK_ROOT}"

# 2. macro views: regenerate LEF and the three Liberty views, and require them
#    to match the committed bytes
python3 -I "${HERE}/gen-macro-lef.py" >"${WORK}/sta-inputs/npu_sram_bank.lef"
cmp -s "${WORK}/sta-inputs/npu_sram_bank.lef" layout/macros/npu_sram_bank.lef \
  || die "layout/macros/npu_sram_bank.lef differs from gen-macro-lef.py output: regenerate and commit it" 1
python3 -I "${HERE}/gen-macro-lib.py" "${WORK}/gen-libs" >/dev/null
for c in ss tt ff; do
  cmp -s "${WORK}/gen-libs/npu_sram_bank_${c}.lib" "layout/macros/npu_sram_bank_${c}.lib" \
    || die "layout/macros/npu_sram_bank_${c}.lib differs from gen-macro-lib.py output: regenerate and commit it" 1
  cp "${WORK}/gen-libs/npu_sram_bank_${c}.lib" "${WORK}/sta-inputs/"
done

# 3. the routed DEF: decompress the committed stream and verify it against the
#    record's own sha256
DEF_GZ_SHA="$(python3 -I - "${DEF_RECORD}/run.json" <<'PY'
import json, sys
print(json.load(open(sys.argv[1]))["artifact_sha256"]["npu_top.def.gz"])
PY
)"
echo "${DEF_GZ_SHA}  ${DEF_RECORD}/npu_top.def.gz" | sha256sum -c - >/dev/null \
  || die "${DEF_RECORD}/npu_top.def.gz does not match its record's artifact_sha256" 1
gunzip -c "${DEF_RECORD}/npu_top.def.gz" >"${WORK}/sta-inputs/npu_top.def"

# 4. the request: the committed template at the requested period
python3 -I - "${HERE}/sta-postroute-request.json" "${PERIOD_NS}" "${STA_SPEF}" "${WORK}/sta-request.json" <<'PY'
import json, sys
tpl, period, spef, out = sys.argv[1:5]
req = json.load(open(tpl))
req["constraints"]["clock_period_ns"] = float(period)
if spef == "none":
    del req["spef"]
json.dump(req, open(out, "w"), indent=2)
open(out, "a").write("\n")
PY

LOAD_BEFORE="$(cut -d' ' -f1-3 /proc/loadavg)"
START="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

# 5. the SPEF (twice: the record shows whether it reproduces)
if [[ "${STA_SPEF}" == "extracted" ]]; then
  # The thread-capping shim (bin/openroad) execs the Docker wrapper that is
  # next on PATH; that wrapper is the file that names the image.
  OPENROAD_BIN="$(PATH="${PATH#"${HERE}/bin:"}" command -v openroad)"
  IMAGE="openroad/orfs@sha256:bb7f31697fb8466ab61852fc796376cc16d9df38f762ccb733218b8a5e55824b"
  RULES_SHA="32a117e5e866d3de1406e8f18d65b6f1857781f156638941a4769e25ef5252cc"
  grep -q "^#!" "${OPENROAD_BIN}" 2>/dev/null && grep -q "docker run" "${OPENROAD_BIN}" && ! grep -q "${IMAGE}" "${OPENROAD_BIN}" \
    && die "the openroad wrapper on PATH does not run the pinned image ${IMAGE}" 1
  docker run --rm --platform linux/amd64 "${IMAGE}" \
    cat /OpenROAD-flow-scripts/flow/platforms/asap7/rcx_patterns.rules \
    >"${WORK}/spef-derivation/rcx_patterns.rules"
  echo "${RULES_SHA}  ${WORK}/spef-derivation/rcx_patterns.rules" | sha256sum -c - >/dev/null \
    || die "rcx_patterns.rules from ${IMAGE} is not the pinned file" 1
  export OPENROAD_RCX_TECH_LEF="${PDK_ROOT}/asap7/asap7sc7p5t_28/views/asap7_tech_1x.lef"
  export OPENROAD_RCX_CELL_LEF="${PDK_ROOT}/asap7/asap7sc7p5t_28/views/asap7sc7p5t_28_R.lef"
  export OPENROAD_RCX_MACRO_LEF="${WORK}/sta-inputs/npu_sram_bank.lef"
  export OPENROAD_RCX_DEF="${WORK}/sta-inputs/npu_top.def"
  export OPENROAD_RCX_RULES="${WORK}/spef-derivation/rcx_patterns.rules"
  for pass in 1 2; do
    export OPENROAD_RCX_SPEF="${WORK}/spef-derivation/npu_top-pass${pass}.spef"
    rm -f "${OPENROAD_RCX_SPEF}"
    RC=0
    /usr/bin/time -v -o "${WORK}/spef-derivation/time-v-${pass}.txt" \
      timeout --kill-after=60 "${FLOW_TIMEOUT_S:-3600}" \
      openroad -no_init -exit "${HERE}/sta-postroute-rcx.tcl" \
      >"${WORK}/spef-derivation/rcx-${pass}.log" 2>&1 || RC=$?
    [[ "${RC}" == 0 && -s "${OPENROAD_RCX_SPEF}" ]] \
      || die "OpenRCX pass ${pass} exited ${RC} (see ${WORK}/spef-derivation/rcx-${pass}.log)" "${RC}"
    unset OPENROAD_RCX_SPEF
  done
  {
    echo "rules: ${RULES_SHA}  rcx_patterns.rules (${IMAGE})"
    for pass in 1 2; do
      f="${WORK}/spef-derivation/npu_top-pass${pass}.spef"
      echo "pass ${pass}: $(sha256sum "${f}" | cut -d' ' -f1)  npu_top.spef"
      echo "pass ${pass} without *DATE: $(grep -v '^\*DATE' "${f}" | sha256sum | cut -d' ' -f1)"
    done
  } >"${WORK}/spef-derivation/determinism.txt"
  cp "${WORK}/spef-derivation/npu_top-pass1.spef" "${WORK}/sta-inputs/npu_top.spef"
fi

# 6. klt sta, timed from outside the tool
CMD=("${KLT[@]}" sta "${WORK}/sta-request.json" --pdk asap7 --pdk-root "${PDK_ROOT}" --format json)
RC=0
/usr/bin/time -v -o "${WORK}/time-v.txt" timeout --kill-after=60 "${FLOW_TIMEOUT_S:-3600}" \
  "${CMD[@]}" >"${WORK}/sta.json" 2>"${WORK}/klt.stderr" || RC=$?
END="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
LOAD_AFTER="$(cut -d' ' -f1-3 /proc/loadavg)"

# 7. record
mkdir -p "${OUT}"
cp "${WORK}/sta-request.json" "${OUT}/"
[[ -s "${WORK}/time-v.txt" ]] && cp "${WORK}/time-v.txt" "${OUT}/"
cp "${WORK}/klt.stderr" "${OUT}/klt.stderr.txt"
[[ -s "${WORK}/sta.json" ]] && cp "${WORK}/sta.json" "${OUT}/"
if [[ -d "${WORK}/.klt/sta/openroad-logs" ]]; then
  mkdir -p "${OUT}/openroad-logs"
  cp -r "${WORK}/.klt/sta/openroad-logs/." "${OUT}/openroad-logs/"
fi
if [[ "${STA_SPEF}" == "extracted" ]]; then
  mkdir -p "${OUT}/spef-derivation"
  cp "${WORK}/spef-derivation/rcx-1.log" "${WORK}/spef-derivation/rcx-2.log" \
     "${WORK}/spef-derivation/time-v-1.txt" "${WORK}/spef-derivation/time-v-2.txt" \
     "${WORK}/spef-derivation/determinism.txt" "${OUT}/spef-derivation/"
  gzip -9 -n -c "${WORK}/sta-inputs/npu_top.spef" >"${OUT}/npu_top.spef.gz"
fi
( cd "${OUT}" && sha256sum sta-request.json \
    "../../../layout/flow/sta-postroute-request.json" \
    "../../../layout/flow/sta-postroute-rcx.tcl" \
    "../../../layout/macros/npu_sram_bank.lef" \
    "../../../layout/macros/npu_sram_bank_ss.lib" \
    "../../../layout/macros/npu_sram_bank_tt.lib" \
    "../../../layout/macros/npu_sram_bank_ff.lib" \
    "../../../${DEF_RECORD}/npu_top.def.gz" \
    "../../../${REC_IN}/npu_top_synth.v" >inputs.sha256 )
{
  echo "klt: $("${KLT[@]}" --version)"
  echo "openroad: $(openroad -version 2>&1 | head -1)"
  echo "openroad-image: openroad/orfs@sha256:bb7f31697fb8466ab61852fc796376cc16d9df38f762ccb733218b8a5e55824b"
  echo "rcx-rules-sha256: 32a117e5e866d3de1406e8f18d65b6f1857781f156638941a4769e25ef5252cc"
  for f in "${PDK_ROOT}"/asap7/asap7sc7p5t_28/lib/*.lib; do
    echo "pdk-liberty: $(sha256sum "${f}" | cut -d' ' -f1)  $(basename "${f}")"
  done
  for f in "${PDK_ROOT}"/asap7/asap7sc7p5t_28/views/*.lef; do echo "pdk-lef: $(sha256sum "${f}" | cut -d' ' -f1)  $(basename "${f}")"; done
  echo "def-sha256-decompressed: $(sha256sum "${WORK}/sta-inputs/npu_top.def" | cut -d' ' -f1)  npu_top.def"
} >"${OUT}/tool-versions.txt"
python3 -I - "${OUT}" "${RC}" "${START}" "${END}" "${LOAD_BEFORE}" "${LOAD_AFTER}" \
  "${REC_IN}" "${KLT[*]}" "${OPENROAD_THREADS}" "${PERIOD_NS}" "${STA_SPEF}" "${DEF_RECORD}" "${FLOW_TIMEOUT_S:-3600}" <<'PY'
import json, os, re, sys

(out, rc, start, end, load_before, load_after, rec_in, klt, threads,
 period, spef, def_record, timeout_s) = sys.argv[1:14]
try:
    rep = json.load(open(os.path.join(out, "sta.json")))
except Exception:
    rep = {}
status = "finished" if rc == "0" and rep.get("status") == "ok" else "did_not_finish"
try:
    tv = open(os.path.join(out, "time-v.txt")).read()
except Exception:
    tv = ""


def tv_get(pattern):
    m = re.search(pattern, tv)
    return m.group(1) if m else None


wall = tv_get(r"Elapsed \(wall clock\) time \(h:mm:ss or m:ss\): (\S+)")
secs = None
if wall:
    secs = sum(float(v) * 60 ** i for i, v in enumerate(reversed(wall.split(":"))))
peak = tv_get(r"Maximum resident set size \(kbytes\): (\d+)")
json.dump({
    "schema": "sta-postroute-record/1",
    "record_id": os.path.basename(out),
    "def_record": def_record,
    "synth_record": rec_in,
    "clock_period_ns": float(period),
    "spef": spef,
    "outcome": status,
    "klt_exit_code": int(rc),
    "flow_timeout_s": int(timeout_s),
    "wall_seconds": secs,
    # /usr/bin/time sees the klt process tree on the host only; the OpenROAD
    # engine runs inside the openroad wrapper's container and is not in it.
    "host_peak_rss_kib": int(peak) if peak else None,
    "peak_rss_note": "host-side klt process tree only; the engine's own figure is in openroad-logs/",
    "started_utc": start,
    "ended_utc": end,
    "loadavg_before": load_before,
    "loadavg_after": load_after,
    "corners_requested": (rep.get("corners") and [c.get("corner") for c in rep["corners"]]) or None,
}, open(os.path.join(out, "run.json"), "w"), indent=2, sort_keys=True)
open(os.path.join(out, "run.json"), "a").write("\n")
print(f"outcome: {status}, wall {secs}s, host peak rss {peak or '?'} KiB")
PY
echo "sta-postroute.sh: record ${OUT} (klt exit ${RC})" >&2
exit "${RC}"
