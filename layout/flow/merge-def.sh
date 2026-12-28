#!/usr/bin/env bash
#
# layout/flow/merge-def.sh DEF_RECORD DEF_GZ_SHA256 -- a committed routed DEF -> GDS,
# with no OpenROAD stage (`klt place-and-route <request> --from-def <DEF>`).
#
#   layout/flow/merge-def.sh layout/records/2026-12-08-asap7-n8 \
#       5a60d5592403033baf2d89e0c2d4016d4da9f36efb5beb88f7029c9400e9cb87
#
# DEF_RECORD is a record directory under layout/records/ holding npu_top.def.gz,
# request.json and run.json. DEF_GZ_SHA256 is the sha256 of the COMMITTED,
# COMPRESSED file npu_top.def.gz, not of the unpacked DEF (run.json records
# both; klt's report `from_def.def_content_hash` is the unpacked one).
#
# Writes an append-only record layout/records/<RECORD_DATE>-from-def-asap7-n<N>/
# and refuses an existing one, a missing DEF, or a DEF whose sha256 differs. A
# run that does not finish is recorded too. While klt runs, its Python stacks are
# sampled every KLT_STACK_INTERVAL_S seconds (stack-sampler/sitecustomize.py).
#
# Everything is a tool result against a predictive model (ASAP7); nothing here
# is fabricated or measured on silicon.
#
# On the batch fleet, use batch-route.sh with these two as its arguments 3 and 4.
#
# Environment: PDK_ROOT, KLT_CACHE_DIR, KLT, RECORD_DATE and FLOW_TIMEOUT_S
# (default 6600) as in run.sh; KLT_STACK_INTERVAL_S (default 30).
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "${HERE}/../.." && pwd)"
cd "${REPO}"

usage() { echo "usage: merge-def.sh DEF_RECORD DEF_GZ_SHA256 (sha256 of the committed npu_top.def.gz)" >&2; exit 2; }
if [[ "${1:-}" == -h || "${1:-}" == --help ]]; then
  sed -n '3,/^set -euo/{/^set -euo/!p}' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
  exit 0
fi
[[ $# -eq 2 ]] || usage
DEF_REC="${1%/}"
WANT_SHA="$2"
DEF_GZ="${DEF_REC}/npu_top.def.gz"
refuse() { echo "merge-def.sh: $*" >&2; exit 2; }
[[ -f "${DEF_GZ}" ]] || refuse "no routed DEF: ${DEF_GZ}"
[[ -f "${DEF_REC}/request.json" && -f "${DEF_REC}/run.json" ]] || refuse "not a layout record: ${DEF_REC}"
GOT_SHA="$(sha256sum "${DEF_GZ}" | cut -d' ' -f1)"
[[ "${GOT_SHA}" == "${WANT_SHA}" ]] || refuse "sha256 of ${DEF_GZ} is ${GOT_SHA}, not ${WANT_SHA}"
SYNTH="$(python3 -I -c 'import json, sys; print(json.load(open(sys.argv[1]))["synth_record"])' "${DEF_REC}/run.json")"

# die, N, DATE, the environment defaults and the klt command, as run.sh has them.
. "${HERE}/runner-setup.sh" "${SYNTH}"

OUT="layout/records/${DATE}-from-def-asap7-n${N}"
refuse_existing_record
# Two levels under layout/, as the request's macro LEF path expects.
WORK="${HERE}/merge-work"
rm -rf "${WORK}"
mkdir -p "${WORK}"

warm_pdk_root
gzip -dc "${DEF_GZ}" >"${WORK}/npu_top.def"
cp "${DEF_REC}/request.json" "${WORK}/request.json"

TIMEOUT_S="${FLOW_TIMEOUT_S:-6600}"
export KLT_STACK_INTERVAL_S="${KLT_STACK_INTERVAL_S:-30}"
LOAD_BEFORE="$(cut -d' ' -f1-3 /proc/loadavg)"
START="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
python3 -I "${HERE}/sample-peak-rss.py" $$ "${WORK}/peak-rss.txt" 2 & SAMPLER=$!
RC=0
/usr/bin/time -v -o "${WORK}/time-v.txt" timeout --kill-after=60 "${TIMEOUT_S}" \
  env PYTHONPATH="${HERE}/stack-sampler${PYTHONPATH:+:${PYTHONPATH}}" PYTHONDONTWRITEBYTECODE=1 \
  KLT_STACK_SAMPLES="${WORK}/stack-samples.txt" \
  "${KLT[@]}" place-and-route "${WORK}/request.json" --from-def "${WORK}/npu_top.def" \
  --pdk asap7 --pdk-root "${PDK_ROOT}" --format json \
  >"${WORK}/report.json" 2>"${WORK}/klt.stderr" || RC=$?
kill "${SAMPLER}" 2>/dev/null || true
wait "${SAMPLER}" 2>/dev/null || true
END="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
LOAD_AFTER="$(cut -d' ' -f1-3 /proc/loadavg)"

# klt's version, probed once for run.json and tool-versions.txt, before
# anything is written: a probe that outlives the job leaves no half record.
klt_version
mkdir -p "${OUT}"
cp "${WORK}/request.json" "${OUT}/"
for f in time-v.txt peak-rss.txt; do
  if [[ -f "${WORK}/${f}" ]]; then cp "${WORK}/${f}" "${OUT}/"; fi
done
cp "${WORK}/klt.stderr" "${OUT}/klt.stderr.txt"
# A klt newer than the current pin writes per-pass progress; keep it if present.
while IFS= read -r f; do cp "${f}" "${OUT}/"; done < <(find "${WORK}" -name '*_post_route_progress.json')
if [[ -f /etc/eda-batch-image.json ]]; then cp /etc/eda-batch-image.json "${OUT}/batch-image.json"; fi
python3 -I "${HERE}/write-merge-record.py" "${WORK}" "${OUT}" "${RC}" "${START}" "${END}" \
  "${LOAD_BEFORE}" "${LOAD_AFTER}" "${DEF_REC}" "${GOT_SHA}" "${KLT_VERSION}" "${TIMEOUT_S}"
( cd "${OUT}" && sha256sum request.json ../../macros/npu_sram_bank.lef "../$(basename "${DEF_REC}")/npu_top.def.gz" >inputs.sha256 )
{
  echo "klt: ${KLT_VERSION}"
  for f in "${PDK_ROOT}"/asap7/asap7sc7p5t_28/views/*; do
    if [[ -f "${f}" ]]; then echo "pdk-view: $(sha256sum "${f}" | cut -d' ' -f1)  $(basename "${f}")"; fi
  done
  echo "pdk-map: $(sha256sum "${PDK_ROOT}/asap7/klayout/tech/asap7.map" | cut -d' ' -f1)  asap7.map"
} >"${OUT}/tool-versions.txt"
echo "merge-def.sh: record ${OUT} (klt exit ${RC})" >&2
exit "${RC}"
