#!/usr/bin/env bash
#
# layout/flow/sta-postroute.sh [SYNTH_RECORD] -- post-route multi-corner `klt
# sta` on a committed routed n<N> DEF (issue #81), with the SPEF derived on the
# way. One record under layout/records/:
#
#   layout/flow/sta-postroute.sh                    # 2.0 ns (the fallback), SPEF-annotated
#   PERIOD_NS=1.0 layout/flow/sta-postroute.sh      # the 1.0 ns target
#   STA_SPEF=none layout/flow/sta-postroute.sh      # no SPEF: LEF/DEF parasitics only
#   STA_SPEF=layout/records/<extraction-record> layout/flow/sta-postroute.sh
#       # reuse the verified first OpenRCX pass for another timing period
#
# The SPEF comes from OpenROAD's own extractor (OpenRCX), run by
# sta-postroute-rcx.tcl on the committed routed DEF and the LEF views alone
# (no GDS and no DEF-to-GDS merge, so it does not need a layer-mapped stream):
# the DEF is decompressed from DEF_RECORD and its gzip verified against the
# record's run.json. Docker supplies the pinned ORFS rules file. The OpenROAD
# executable on PATH runs extraction twice; STA requires matching SPEFs
# (byte for byte apart from OpenROAD's *DATE line). A run that does not finish
# inside FLOW_TIMEOUT_S is recorded too. A failed or cancelled stage removes the
# containers it started before the scratch directory goes; if that cannot be
# confirmed, the scratch directory is kept and run.json says so.
#
# Environment (besides runner-setup.sh's): PERIOD_NS (clock period, default
# 2.0), STA_SPEF (extracted | none | extraction record, default extracted), DEF_RECORD (default
# layout/records/2026-12-08-asap7-n8), FLOW_TIMEOUT_S (per stage, default 3600).
# The routed record selects the synthesis record. If supplied, SYNTH_RECORD
# must name the same directory. Set RECORD_DATE to label a separate run.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "${HERE}/../.." && pwd)"
cd "${REPO}"

PERIOD_NS="${PERIOD_NS:-2.0}"
STA_SPEF="${STA_SPEF:-extracted}"
DEF_RECORD="${DEF_RECORD:-layout/records/2026-12-08-asap7-n8}"
if [[ ! -f "${DEF_RECORD}/npu_top.def.gz" || ! -f "${DEF_RECORD}/run.json" ]]; then
  echo "Not a routed DEF record: ${DEF_RECORD}" >&2
  exit 2
fi
DEF_RECORD="$(realpath --relative-to="${REPO}" -- "${DEF_RECORD}")"
SYNTH="$(python3 -I -c 'import json, sys; print(json.load(open(sys.argv[1]))["synth_record"])' "${DEF_RECORD}/run.json")"
[[ -n "${SYNTH}" ]] || { echo "Missing synth_record in ${DEF_RECORD}/run.json" >&2; exit 2; }
. "${HERE}/runner-setup.sh" "${SYNTH}"
[[ $# -le 1 && ( $# -eq 0 || "${1:-}" -ef "${REC_IN}" ) ]] \
  || die "expected the synthesis record named by ${DEF_RECORD}/run.json: ${REC_IN}"
[[ "${DATE}" != */* ]] || die "RECORD_DATE must be a single label"
SPEF_RECORD=""
case "${STA_SPEF}" in
  extracted) LABEL="sta-postroute" ;;
  none) LABEL="sta-postroute-nospef" ;;
  *) [[ -d "${STA_SPEF}/spef-derivation" ]] || die "STA_SPEF must be extracted, none or an extraction record: ${STA_SPEF}"
     SPEF_RECORD="$(realpath --relative-to="${REPO}" -- "${STA_SPEF}")"
     STA_SPEF=replay
     LABEL="sta-postroute" ;;
esac

# Reject an invalid stage limit while the record label is still free. Use the
# supervisor's integer parser, including its zero (no stage deadline) value.
export FLOW_TIMEOUT_S="${FLOW_TIMEOUT_S:-3600}"
python3 -I -c 'import sys; sys.exit(int(sys.argv[1]) < 0)' "${FLOW_TIMEOUT_S}" 2>/dev/null \
  || die "FLOW_TIMEOUT_S must be a nonnegative integer"

OUT="layout/records/${DATE}-${LABEL}-asap7-n${N}"
refuse_existing_record
mkdir -p "${HERE}/sta-postroute-work"
WORK="$(mktemp -d "${HERE}/sta-postroute-work/${LABEL}.XXXXXXXX")"
trap 'rm -rf -- "${WORK}"' EXIT
mkdir -p "${WORK}/sta-inputs" "${WORK}/gen-libs"

# mkdir reserves the label atomically. An input/setup refusal frees an empty
# reservation. Once evidence has been written the record is append-only.
mkdir -- "${OUT}" || die "could not reserve ${OUT}; use a fresh RECORD_DATE"
trap 'rmdir -- "${OUT}" 2>/dev/null || true; rm -rf -- "${WORK}"' EXIT

# 1. PDK root: TT Liberty + physical views, then the SS/FF corner groups
# Cache the base views. sta-add-corners.sh rewrites libraries and the PDK
# descriptor in place, so give each run its own writable copy.
mkdir -p "${PDK_ROOT}"
( flock -x 9; warm_pdk_root ) 9<"${PDK_ROOT}"
cp -RL --reflink=auto -- "${PDK_ROOT}" "${WORK}/pdk"
ln -s -- "$(realpath -m -- "${PDK_ROOT}.src")" "${WORK}/pdk.src"
export PDK_ROOT="${WORK}/pdk"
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

# Transfer scratch ownership and the runner PID to the stage supervisor.
exec python3 -I "${HERE}/sta-postroute.py" "${WORK}" "${OUT}" "${DEF_RECORD}" "${REC_IN}" \
  "${PERIOD_NS}" "${STA_SPEF}" "${SPEF_RECORD}" "${KLT[@]}"
