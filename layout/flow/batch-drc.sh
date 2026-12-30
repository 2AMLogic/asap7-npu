#!/usr/bin/env bash
#
# layout/flow/batch-drc.sh RECORD_DATE [TIMEOUT_S [GDS GDS_SHA256]] -- one flat
# `klt drc` of a committed stream with the deck decision 0003 adopts, as a
# `repo-script` batch-fleet job, writing one tool-scaling record
# (spec/tool-scaling-record.md). ASAP7 is a predictive PDK. Submit with:
#
#   <2am>/infra/aws/repo-script-submit.py --source-dir . --script layout/flow/batch-drc.sh \
#       --shard "<RECORD_DATE> <TIMEOUT_S>" --output layout/tool-scaling \
#       --issue <N> --capacity on-demand \
#       --requirements layout/flow/batch-drc-requirements.txt --wait-for-capacity 600
#
# The klt that writes the report is the pin in batch-drc-requirements.txt (the
# signoff workflow's). The deck is not that klt's packaged one: it is the file
# at DECK_COMMIT below, fetched into .drc-deck/ (not committed) and refused
# unless its sha256 is the adopted one. To re-check the report, fetch the same
# file and run `klt drc --check <report> --deck-file <asap7.drc>`.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."

DATE="${1:?usage: batch-drc.sh RECORD_DATE [TIMEOUT_S [GDS GDS_SHA256]]}"
TIMEOUT_S="${2:-6000}"
GDS="${3:-layout/records/2026-12-29-nosampler-from-def-asap7-n8/npu_top.gds.gz}"
GDS_SHA256="${4:-2490914d0f9c3ac9bca346a3a038b1d33660193ea7e6e3e1844d8e526f852a14}"
DECK_COMMIT=7ee09483b74867a47a05eb353015c2cf5ca33ef3
DECK_SHA256=08dba3ee047a3ec68b3cd761f982809c62a0d128b8d34ef4e76a28f61221aa6a
OUT=layout/tool-scaling
STEM="${DATE}-drc-8x8-flat-1"

[[ ! -e "${OUT}/${STEM}.json" ]] || { echo "batch-drc: ${OUT}/${STEM}.json exists; records are append-only" >&2; exit 2; }
echo "${GDS_SHA256}  ${GDS}" | sha256sum -c -

SCRATCH="$(mktemp -d)"
git clone --quiet --filter=blob:none --no-checkout https://github.com/2AMLogic/klayout-tools "${SCRATCH}/klt"
mkdir -p .drc-deck "${OUT}"
git -C "${SCRATCH}/klt" show "${DECK_COMMIT}:src/klayout_tools/decks/asap7.drc" > .drc-deck/asap7.drc
echo "${DECK_SHA256}  .drc-deck/asap7.drc" | sha256sum -c -

CMD=(klt drc "${GDS}" --engine klayout --deck-file .drc-deck/asap7.drc
     --timeout-s "${TIMEOUT_S}" --expect-rule-categories 263 --max-violations 1000
     --portable-paths --format json -o "${OUT}/${STEM}.report.json")
KLT_VERSION="$(klt --version)"
KLAYOUT_VERSION="$(klayout -v)"
LOAD_BEFORE="$(cut -d' ' -f1-3 /proc/loadavg)"
rc=0
/usr/bin/time -v -o "${OUT}/${STEM}.time-v.txt" "${CMD[@]}" > "${OUT}/${STEM}.stdout.txt" 2> "${OUT}/${STEM}.stderr.txt" || rc=$?
LOAD_AFTER="$(cut -d' ' -f1-3 /proc/loadavg)"
echo "batch-drc: klt drc exited ${rc}"

# Layout size facts; a failure here must not lose the DRC run's record.
klt stats "${GDS}" --format json > "${SCRATCH}/stats.json" || true
klt cells "${GDS}" --format json > "${SCRATCH}/cells.json" || true

python3 -I layout/flow/write-drc-record.py \
  --out "${OUT}" --stem "${STEM}" --rc "${rc}" --timeout-s "${TIMEOUT_S}" \
  --gds "${GDS}" --gds-sha256 "${GDS_SHA256}" --deck-sha256 "${DECK_SHA256}" \
  --stats "${SCRATCH}/stats.json" --cells "${SCRATCH}/cells.json" \
  --klt-version "${KLT_VERSION}" --klayout-version "${KLAYOUT_VERSION}" \
  --load "load average before ${LOAD_BEFORE}, after ${LOAD_AFTER}" \
  --command "/usr/bin/time -v ${CMD[*]}"
rm -rf "${SCRATCH}"
