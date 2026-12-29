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
# The request is the source record's request.json. VIA_PAD_MAX_PLACEMENTS, when
# set (a positive integer), adds `via_pad_max_placements` to the staged copy:
# the bound klt's ASAP7 `via_pad_trim` pass stops at (klayout-tools#11779; the
# n8 block has 782,073 top-level via placements against a default of 100,000).
# The record's request.json is the staged one, run.json `request_overrides`
# says what was added, and `source_request_sha256` is the source record's.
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
# the source request as it is).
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
GOT_SHA="$(sha256sum "${DEF_GZ}" | cut -d' ' -f1)"
[[ "${GOT_SHA}" == "${WANT_SHA}" ]] || refuse "sha256 of ${DEF_GZ} is ${GOT_SHA}, not ${WANT_SHA}"
NETLIST_SHA="$(sha256sum "${DEF_REC}/npu_top_postroute.v" | cut -d' ' -f1)"
SYNTH="$(python3 -I - "${DEF_REC}" "${GOT_SHA}" "${NETLIST_SHA}" <<'PY'
import json
import sys
from pathlib import Path

record, def_sha, netlist_sha = sys.argv[1:]
route = json.loads((Path(record) / "run.json").read_text())
pins = route.get("artifact_sha256", {})
for name, digest in (("npu_top.def.gz", def_sha), ("npu_top_postroute.v", netlist_sha)):
    if pins.get(name) != digest:
        sys.exit(f"merge-def.sh: SHA-256 mismatch against {record}/run.json: {record}/{name}")
print(route["synth_record"])
PY
)" || exit 2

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
# The staged request is the source record's (the same bytes when no bound is
# given), plus the via bound when one is.
if [[ -z "${VIA_PAD_MAX_PLACEMENTS:-}" ]]; then
  cp "${DEF_REC}/request.json" "${WORK}/request.json"
  echo '{}' >"${WORK}/request-overrides.json"
else
  python3 -I - "${DEF_REC}/request.json" "${WORK}" "${VIA_PAD_MAX_PLACEMENTS}" <<'PY'
import json
import sys
from pathlib import Path

source, work, bound = sys.argv[1:]
request = json.loads(Path(source).read_text())
overrides = {"via_pad_max_placements": int(bound)}
request.update(overrides)
(Path(work) / "request.json").write_text(json.dumps(request, indent=2) + "\n")
(Path(work) / "request-overrides.json").write_text(json.dumps(overrides))
PY
fi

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
/usr/bin/time -v -o "${WORK}/time-v.txt" timeout --kill-after=60 "${TIMEOUT_S}" \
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
python3 -I "${HERE}/write-merge-record.py" "${WORK}" "${OUT}" "${RC}" "${START}" "${END}" \
  "${LOAD_BEFORE}" "${LOAD_AFTER}" "${DEF_REC}" "${GOT_SHA}" "${NETLIST_SHA}" "${KLT_VERSION}" "${TIMEOUT_S}"
(
  cd "${OUT}"
  sha256sum request.json ../../macros/npu_sram_bank.lef
  printf '%s  %s\n' "${GOT_SHA}" "../$(basename "${DEF_REC}")/npu_top.def.gz" \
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
