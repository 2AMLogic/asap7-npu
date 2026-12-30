#!/usr/bin/env bash
#
# layout/flow/run.sh [SYNTH_RECORD] -- item 1's gate-level netlist -> routed GDS.
#
#   layout/flow/run.sh                                   # the n8 synthesis record
#   RECORD_DATE=2026-11-02 layout/flow/run.sh rtl/synth/records/<date>-asap7-n16
#
# SYNTH_RECORD is a directory under rtl/synth/records/ named <date>-asap7-n<N>;
# the array size N, the netlist area and the macro instances come from it, so
# the flow takes the size from the netlist it is given. One job: `klt
# place-and-route` runs OpenROAD (through the host's container wrapper, capped at
# OPENROAD_THREADS, default 2, by layout/flow/bin/openroad). Writes an
# append-only record layout/records/<RECORD_DATE>-asap7-n<N>/ (default date:
# today, UTC); refuses an existing one. A run that does not finish is recorded
# too, with its elapsed time and last peak memory.
#
# Everything is a tool result against a predictive model (ASAP7); nothing here
# is fabricated or measured on silicon, and timing is "predicted".
#
# Environment:
#   PDK_ROOT         throwaway ASAP7 root (built by make-pdk-root.sh if missing)
#                    default: ${TMPDIR:-/tmp}/asap7-npu-pdkroot
#   KLT_CACHE_DIR    where klt writes the merged Liberty; it must be under a path
#                    the openroad wrapper mounts ($PWD, $PDK_ROOT, $TMPDIR)
#                    default: ${TMPDIR:-/tmp}/asap7-npu-klt-cache
#   KLT              klt command (default: klt)
#   RECORD_DATE      record date label (default: today, UTC)
#   FLOW_TIMEOUT_S   stop the run after this many seconds (default 7200)
#   OPENROAD_THREADS thread cap applied by bin/openroad (default 2, the
#                    shared-worker cap; batch-route.sh raises it to the
#                    instance's core count)
#   VIA_IN_PIN       BOTTOM:TOP routing layers (e.g. M1:M2): adds the request's
#                    route_pin_access via-in-pin range (default: unset, no key)
#   VIA_PAD_MAX_PLACEMENTS
#                    positive integer: adds via_pad_max_placements to the
#                    request (default: unset, klt's own bound)
#   REPAIR_CORNER    RVT_SS, RVT_TT or RVT_FF: the Liberty corner timing repair
#                    targets (default: unset, RVT_TT)
#   SETUP_MARGIN_NS, HOLD_MARGIN_NS
#                    repair_timing slack margins in ns (default: unset, none)
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "${HERE}/../.." && pwd)"
cd "${REPO}"
# The setup both runners share: die, the synthesis record (REC_IN, N),
# RECORD_DATE, the environment defaults and the klt command.
. "${HERE}/runner-setup.sh"

OUT="layout/records/${DATE}-asap7-n${N}"
refuse_existing_record
WORK="${HERE}/work"
rm -rf "${WORK}"
mkdir -p "${WORK}/gen-libs"

# 1. PDK root with the physical views (idempotent), then the SS/FF corner groups
#    the request's post-route sweep names (deterministic re-extraction)
warm_pdk_root
"${HERE}/sta-add-corners.sh" "${PDK_ROOT}"

# 2. macro LEF and Liberty views: regenerate and require them to match the
#    committed ones (the request names the committed files; these copies
#    stay in the scratch directory)
check_macro_views "${WORK}/npu_sram_bank.lef" "${WORK}/gen-libs"

# 3. netlist OpenROAD reads, and the request
"${HERE}/prep-netlist.sh" "${REPO}/${REC_IN}/npu_top_synth.v" "${PDK_ROOT}" "${WORK}"
REQUEST_OPTS=()
if [[ -n "${VIA_IN_PIN:-}" ]]; then REQUEST_OPTS+=(--via-in-pin "${VIA_IN_PIN}"); fi
if [[ -n "${VIA_PAD_MAX_PLACEMENTS:-}" ]]; then REQUEST_OPTS+=(--via-pad-max-placements "${VIA_PAD_MAX_PLACEMENTS}"); fi
if [[ -n "${REPAIR_CORNER:-}" ]]; then REQUEST_OPTS+=(--repair-corner "${REPAIR_CORNER}"); fi
if [[ -n "${SETUP_MARGIN_NS:-}" ]]; then REQUEST_OPTS+=(--setup-margin-ns "${SETUP_MARGIN_NS}"); fi
if [[ -n "${HOLD_MARGIN_NS:-}" ]]; then REQUEST_OPTS+=(--hold-margin-ns "${HOLD_MARGIN_NS}"); fi
python3 -I "${HERE}/make-request.py" "${REC_IN}" layout/macros/npu_sram_bank.lef "${WORK}/renames.json" "${WORK}/request.json" \
  "${REQUEST_OPTS[@]}"

# 4. place and route, timed from outside the tool
LOAD_BEFORE="$(cut -d' ' -f1-3 /proc/loadavg)"
START="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
CMD=("${KLT[@]}" place-and-route "${WORK}/request.json" --pdk asap7 --pdk-root "${PDK_ROOT}" --format json)
# The openroad wrapper runs a container that outlives a killed client; after a
# timeout stop the ones that mount this checkout so no process outlives the run.
stop_containers() {
  local c
  for c in $(docker ps -q 2>/dev/null); do
    if docker inspect -f '{{range .Mounts}}{{.Source}} {{end}}' "${c}" 2>/dev/null | grep -q "${REPO}"; then
      docker kill "${c}" >/dev/null 2>&1 || true
    fi
  done
}
trap stop_containers INT TERM
# /usr/bin/time -v misses the peak memory of a process the timeout kills (it is
# never reaped), so sample the tree's VmHWM beside it; see sample-peak-rss.py.
python3 -I "${HERE}/sample-peak-rss.py" $$ "${WORK}/peak-rss.txt" 2 & SAMPLER=$!
RC=0
/usr/bin/time -v -o "${WORK}/time-v.txt" timeout --kill-after=60 "${FLOW_TIMEOUT_S:-7200}" \
  "${CMD[@]}" >"${WORK}/report.json" 2>"${WORK}/klt.stderr" || RC=$?
[[ "${RC}" -eq 0 ]] || stop_containers
kill "${SAMPLER}" 2>/dev/null || true
wait "${SAMPLER}" 2>/dev/null || true
END="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
LOAD_AFTER="$(cut -d' ' -f1-3 /proc/loadavg)"

# 5. record
# klt's version, probed once for run.json and tool-versions.txt, before
# anything is written: a probe that outlives the job leaves no half record.
klt_version
mkdir -p "${OUT}"
cp "${WORK}/request.json" "${WORK}/renames.json" "${WORK}/tie.ys" "${OUT}/"
# /usr/bin/time writes time-v.txt only if it ran to completion itself; if it
# was killed outright the file is absent, and under `set -e` a cp that names
# it would abort the run here -- losing the did-not-finish record this step
# exists to write, and leaving ${OUT} half-written -- which the append-only
# guard above then refuses to overwrite on a retry at the same RECORD_DATE.
if [[ -f "${WORK}/time-v.txt" ]]; then cp "${WORK}/time-v.txt" "${OUT}/"; fi
if [[ -f "${WORK}/peak-rss.txt" ]]; then cp "${WORK}/peak-rss.txt" "${OUT}/"; fi
cp "${WORK}/npu_top_pnr.v" "${OUT}/npu_top_pnr_in.v"
cp "${WORK}/klt.stderr" "${OUT}/klt.stderr.txt"
# klt keeps the OpenROAD transcripts, written live, and one commit/metrics pair
# per finished stage beside the request. They are the only evidence of which
# stage and step a run that did not finish was in, so both outcomes keep them.
PNR="${WORK}/.klt/place-and-route"
if [[ -d "${PNR}/openroad-logs" ]]; then cp -r "${PNR}/openroad-logs" "${OUT}/"; fi
for f in "${PNR}"/*.commit.json "${PNR}"/*_metrics.json; do
  if [[ -f "${f}" ]]; then mkdir -p "${OUT}/stages"; cp "${f}" "${OUT}/stages/"; fi
done
# A batch-fleet job carries its image's identity (tool pins, pin digest).
if [[ -f /etc/eda-batch-image.json ]]; then cp /etc/eda-batch-image.json "${OUT}/batch-image.json"; fi
python3 -I "${HERE}/write-record.py" "${WORK}/report.json" "${OUT}" "${RC}" "${START}" "${END}" \
  "${LOAD_BEFORE}" "${LOAD_AFTER}" "${REC_IN}" "${KLT_VERSION}" "${OPENROAD_THREADS}"
( cd "${OUT}" && sha256sum request.json npu_top_pnr_in.v renames.json ../../macros/npu_sram_bank.lef \
    ../../macros/npu_sram_bank_{ss,tt,ff}.lib \
    "../../../${REC_IN}/npu_top_synth.v" >inputs.sha256 )
{
  echo "klt: ${KLT_VERSION}"
  echo "openroad: $(openroad -version 2>&1 | head -1)"
  echo "yosys: $(yosys -V 2>&1 | head -1)"
  for f in "${PDK_ROOT}"/asap7/asap7sc7p5t_28/lib/*.lib; do
    echo "pdk-liberty: $(sha256sum "${f}" | cut -d' ' -f1)  $(basename "${f}")"
  done
  for f in "${PDK_ROOT}"/asap7/asap7sc7p5t_28/views/*; do echo "pdk-view: $(sha256sum "${f}" | cut -d' ' -f1)  $(basename "${f}")"; done
  echo "pdk-map: $(sha256sum "${PDK_ROOT}/asap7/klayout/tech/asap7.map" | cut -d' ' -f1)  asap7.map"
} >"${OUT}/tool-versions.txt"
echo "run.sh: record ${OUT} (klt exit ${RC})" >&2
exit "${RC}"
