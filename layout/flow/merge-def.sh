#!/usr/bin/env bash
#
# layout/flow/merge-def.sh DEF_RECORD DEF_GZ_SHA256 -- a committed routed DEF -> GDS,
# with no OpenROAD stage (`klt place-and-route <request> --from-def <DEF>`).
#
#   layout/flow/merge-def.sh layout/records/2026-12-08-asap7-n8 \
#       5a60d5592403033baf2d89e0c2d4016d4da9f36efb5beb88f7029c9400e9cb87
#
# DEF_RECORD is a finished route record directory under layout/records/ holding
# npu_top.def.gz, npu_top_postroute.v, request.json and run.json. DEF_GZ_SHA256
# is the sha256 of the COMMITTED, COMPRESSED file npu_top.def.gz, not of the
# unpacked DEF (run.json records both; klt's report `from_def.def_content_hash`
# is the unpacked one). Before klt runs, the DEF and post-route netlist must
# both match the route's run.json artifact_sha256. The replay records those
# verified hashes and the source request's sha256.
#
# Writes an append-only record layout/records/<RECORD_DATE>-from-def-asap7-n<N>/
# and refuses an existing one, a missing DEF, or a DEF whose sha256 differs. A
# run that does not finish is recorded too. With KLT_STACK_INTERVAL_S set to a
# positive number of seconds, klt's Python stacks are sampled at that interval
# (stack-sampler/sitecustomize.py). The sampler is off by default: its watchdog
# dumps without taking the interpreter lock, and two replays whose main thread
# was churning through the index-based repairs died with SIGSEGV while a dump
# was being written (records/2026-12-29-from-def-asap7-n8 and
# records/2026-12-29-repro-from-def-asap7-n8). run.json says whether it ran.
#
# The staged request sets output_dbu_um to the ASAP7 FinFET deck's 0.00025 um.
# VIA_PAD_MAX_PLACEMENTS (a positive integer) optionally raises
# the cap on placements in klt's ASAP7 via_pad_trim (klayout-tools#11779).
# The n8 block has 782,073 top-level placements against a default of 100,000.
# The record retains the effective request.json. In run.json, request_overrides
# lists the changed fields and source_request_sha256 binds the source bytes.
#
# Everything is a tool result against a predictive model (ASAP7); nothing here
# is fabricated or measured on silicon.
#
# On the batch fleet, use batch-route.sh with these two as its arguments 3 and 4
# and the via bound, if any, as argument 5.
#
# Environment: PDK_ROOT, KLT_CACHE_DIR, KLT, RECORD_DATE and FLOW_TIMEOUT_S
# (default 6600) as in run.sh; KLT_STACK_INTERVAL_S (default 0, no sampler; a
# positive number of seconds arms it); VIA_PAD_MAX_PLACEMENTS (default unset:
# keep the source request's via bound).
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "${HERE}/../.." && pwd)"
cd "${REPO}"

usage() { echo "usage: [VIA_PAD_MAX_PLACEMENTS=N] merge-def.sh DEF_RECORD DEF_GZ_SHA256 (sha256 of the committed npu_top.def.gz)" >&2; exit 2; }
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
[[ -f "${DEF_REC}/npu_top_postroute.v" ]] || refuse "no post-route netlist beside the DEF: ${DEF_REC}"
if [[ -n "${VIA_PAD_MAX_PLACEMENTS:-}" ]]; then
  [[ "${VIA_PAD_MAX_PLACEMENTS}" =~ ^[1-9][0-9]*$ ]] \
    || refuse "VIA_PAD_MAX_PLACEMENTS must be a positive integer: ${VIA_PAD_MAX_PLACEMENTS}"
fi
ROUTE_INFO="$(python3 -I - "${HERE}" "${DEF_REC}" "${WANT_SHA}" <<'PY'
import sys

sys.path.insert(0, sys.argv[1])
from record_common import verify_route_artifacts

record, want_sha = sys.argv[2:]
try:
    route = verify_route_artifacts(record, ("npu_top.def.gz", "npu_top_postroute.v"),
                                   supplied={"npu_top.def.gz": want_sha})
except ValueError as error:
    sys.exit(f"merge-def.sh: {error}")
print(route["synth_record"])
print(route["artifact_sha256"]["npu_top_postroute.v"])
PY
)" || exit 2
# The last line is the verified digest. Keep the synthesis path verbatim.
NETLIST_SHA="${ROUTE_INFO##*$'\n'}"
SYNTH="${ROUTE_INFO%$'\n'*}"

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
# Keep the original bytes when replaying a request with the same settings.
python3 -I - "${DEF_REC}/request.json" "${WORK}" "${VIA_PAD_MAX_PLACEMENTS:-}" <<'PY'
import json
import sys
from pathlib import Path

source, work, bound = sys.argv[1:]
original = Path(source).read_bytes()
request = json.loads(original)
settings = {"output_dbu_um": 0.00025}
if bound:
    settings["via_pad_max_placements"] = int(bound)
overrides = {k: v for k, v in settings.items() if request.get(k) != v}
request.update(overrides)
staged = (json.dumps(request, indent=2) + "\n").encode() if overrides else original
(Path(work) / "request.json").write_bytes(staged)
(Path(work) / "request-overrides.json").write_text(json.dumps(overrides))
PY

TIMEOUT_S="${FLOW_TIMEOUT_S:-6600}"
export KLT_STACK_INTERVAL_S="${KLT_STACK_INTERVAL_S:-0}"
[[ "${KLT_STACK_INTERVAL_S}" =~ ^[0-9]+([.][0-9]+)?$ ]] || refuse "KLT_STACK_INTERVAL_S must be a number of seconds: ${KLT_STACK_INTERVAL_S}"
# The stack sampler's environment for the klt command; empty with an interval of 0.
if [[ "${KLT_STACK_INTERVAL_S}" == 0 ]]; then
  STACK_SAMPLER_ENV=()
else
  STACK_SAMPLER_ENV=(env "PYTHONPATH=${HERE}/stack-sampler${PYTHONPATH:+:${PYTHONPATH}}" "KLT_STACK_SAMPLES=${WORK}/stack-samples.txt")
fi
LOAD_BEFORE="$(cut -d' ' -f1-3 /proc/loadavg)"
START="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
python3 -I "${HERE}/sample-peak-rss.py" $$ "${WORK}/peak-rss.txt" 2 & SAMPLER=$!
RC=0
env time -v -o "${WORK}/time-v.txt" timeout --kill-after=60 "${TIMEOUT_S}" \
  "${STACK_SAMPLER_ENV[@]}" env PYTHONDONTWRITEBYTECODE=1 \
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
# A GDS over the Git limit is held in the fleet artifact store instead
# (layout_custody.py); the artifact verbs use KLT_ARTIFACT, by default this klt.
KLT_ARTIFACT="${KLT_ARTIFACT:-${KLT[*]}}" \
python3 -I "${HERE}/write-merge-record.py" "${WORK}" "${OUT}" "${RC}" "${START}" "${END}" \
  "${LOAD_BEFORE}" "${LOAD_AFTER}" "${DEF_REC}" "${WANT_SHA}" "${NETLIST_SHA}" "${KLT_VERSION}" "${TIMEOUT_S}"
(
  cd "${OUT}"
  sha256sum request.json ../../macros/npu_sram_bank.lef
  printf '%s  %s\n' "${WANT_SHA}" "../$(basename "${DEF_REC}")/npu_top.def.gz" \
    "${NETLIST_SHA}" "../$(basename "${DEF_REC}")/npu_top_postroute.v"
) >"${OUT}/inputs.sha256"
{
  echo "klt: ${KLT_VERSION}"
  for f in "${PDK_ROOT}"/asap7/asap7sc7p5t_28/views/*; do
    if [[ -f "${f}" ]]; then echo "pdk-view: $(sha256sum "${f}" | cut -d' ' -f1)  $(basename "${f}")"; fi
  done
  echo "pdk-map: $(sha256sum "${PDK_ROOT}/asap7/klayout/tech/asap7.map" | cut -d' ' -f1)  asap7.map"
} >"${OUT}/tool-versions.txt"
echo "merge-def.sh: record ${OUT} (klt exit ${RC})" >&2
exit "${RC}"
