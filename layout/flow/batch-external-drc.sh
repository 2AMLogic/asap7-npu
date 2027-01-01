#!/usr/bin/env bash
#
# One DRC run of the external chip_v1p1 release asset (issue #142), fetched and
# verified on the worker so the GDS never travels with the source. ASAP7 is a
# predictive PDK. Submit from the repo root with:
#
#   <2am>/infra/aws/repo-script-submit.py --source-dir . --issue 142 \
#       --script layout/flow/batch-external-drc.sh \
#       --shard "flat <TIMEOUT_S>" --shard "hierarchical <TIMEOUT_S>" \
#       --output job-out --capacity on-demand --max-launch-attempts 1 \
#       --requirements layout/flow/batch-drc-candidate-requirements.txt \
#       --wait-for-capacity 600
#
# job-out/ holds the raw sidecars; write-external-drc-record.py turns them into
# the committed record. Files are written in place as the run progresses, so a
# killed job still returns what it had observed.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
MODE="${1:?usage: batch-external-drc.sh flat|hierarchical TIMEOUT_S}"
TIMEOUT_S="${2:?usage: batch-external-drc.sh flat|hierarchical TIMEOUT_S}"
[[ ${MODE} == flat || ${MODE} == hierarchical ]] || { echo "invalid mode: ${MODE}" >&2; exit 2; }
[[ ${TIMEOUT_S} =~ ^[1-9][0-9]*$ ]] || { echo "invalid timeout: ${TIMEOUT_S}" >&2; exit 2; }

ASSET=chip_v1p1.gds.gz
ASSET_URL="https://github.com/AnonymousR2021/chip-design-by-conversation/releases/download/v1.1/${ASSET}"
ASSET_BYTES=573625959
ASSET_SHA256=53f1bbb4385c9197728969f490652bc0c32a24938599e36c002bf0178fece900
DECK_SPEC=layout/flow/asap7-drc-deck-candidate.json

OUT="${PWD}/job-out"
mkdir -p "${OUT}"
SCRATCH="$(mktemp -d)"
trap 'rm -rf -- "${SCRATCH}"' EXIT
export TMPDIR="${SCRATCH}"

# The step under way and its error text stay behind if a later step never runs.
step() { echo "$1" > "${OUT}/step.txt"; echo "batch-external-drc: $1"; }
exec 2> >(tee "${OUT}/job-stderr.txt" >&2)

step klt-bootstrap
DECK_FIELDS="$(python3 -I layout/flow/write-drc-record.py deck-spec "${DECK_SPEC}")"
read -r DECK_COMMIT DECK_SHA256 RULE_CATEGORIES REQUIREMENTS <<<"${DECK_FIELDS}"
source layout/flow/batch-klt.sh "${REQUIREMENTS}"
KLAYOUT="${KLT_KLAYOUT_BINARY:-$(type -P klayout)}"
GNU_TIME="$(type -P time)"
echo "${KLT_VERSION}" > "${OUT}/klt-version.txt"
"${KLAYOUT}" -v > "${OUT}/klayout-version.txt"
"$(dirname "${KLT}")/python" -I layout/flow/write-external-drc-record.py host > "${OUT}/host.json"

step fetch-asset
curl --fail --silent --show-error --location --retry 3 "${ASSET_URL}" -o "${SCRATCH}/${ASSET}"

step verify-asset
bytes="$(stat -c %s "${SCRATCH}/${ASSET}")"
digest="$(sha256sum "${SCRATCH}/${ASSET}" | cut -d' ' -f1)"
printf '{"bytes": %s, "sha256": "%s"}\n' "${bytes}" "${digest}" > "${OUT}/asset.json"
[[ ${bytes} == "${ASSET_BYTES}" && ${digest} == "${ASSET_SHA256}" ]] \
    || { echo "asset mismatch: ${bytes} bytes, sha256 ${digest}" >&2; exit 3; }

step fetch-deck
curl --fail --silent --show-error --location --retry 3 \
    "https://raw.githubusercontent.com/2AMLogic/klayout-tools/${DECK_COMMIT}/src/klayout_tools/decks/asap7.drc" \
    -o "${SCRATCH}/asap7.drc"
step verify-deck
echo "${DECK_SHA256}  ${SCRATCH}/asap7.drc" | sha256sum -c -
printf '{"sha256": "%s"}\n' "${DECK_SHA256}" > "${OUT}/deck.json"

step drc
export KLAYOUT_SYNC_REAL="${KLAYOUT}"
export KLT_KLAYOUT_BINARY="${PWD}/layout/flow/klayout-sync/klayout"
CMD=("${KLT}" drc "${SCRATCH}/${ASSET}" --backend local --engine klayout
     --deck-file "${SCRATCH}/asap7.drc" --expect-deck-hash "sha256:${DECK_SHA256}"
     --expect-rule-categories "${RULE_CATEGORIES}" --deck-var "execution_mode=${MODE}"
     --timeout-s "${TIMEOUT_S}" --max-violations 0 --omit-deck-output --portable-paths
     --keep-deck-artifacts "${SCRATCH}/deck-artifacts" --format json -o "${OUT}/report.json")
# The command as published: executable names and placeholders, no worker paths.
published=()
for arg in "${CMD[@]}"; do
    case ${arg} in
        "${KLT}") arg=klt ;;
        "${SCRATCH}/deck-artifacts") arg="<external-deck-artifacts>" ;;
        "${SCRATCH}/${ASSET}") arg="${ASSET}" ;;
        "${SCRATCH}/asap7.drc") arg=asap7.drc ;;
        "${OUT}/report.json") arg=report.json ;;
    esac
    published+=("${arg}")
done
python3 -I -c 'import shlex, sys; print(shlex.join(sys.argv[1:]))' "${published[@]}" > "${OUT}/command.txt"

# The deck's own stdout names the mode it ran. Mirror a bounded head of it.
save_deck_stdout() {
    local log="${SCRATCH}/deck-artifacts/deck-stdout.log"
    [[ ! -r ${log} ]] || head -c 16384 "${log}" > "${OUT}/deck-stdout.txt"
    log="${SCRATCH}/deck-artifacts/deck-stderr.log"
    [[ ! -r ${log} ]] || tail -c 16384 "${log}" > "${OUT}/deck-stderr.txt"
}
( while sleep 30; do save_deck_stdout 2>/dev/null || true; done ) &
MIRROR=$!
python3 -I layout/flow/sample-peak-rss.py "$$" "${OUT}/peak-rss.txt" 1 &
SAMPLER=$!
rc=0
LC_ALL=C python3 -I layout/flow/supervise.py --elapsed "${OUT}/elapsed.txt" -- \
    "${GNU_TIME}" -v -o "${OUT}/time-v.txt" "${CMD[@]}" \
    > "${OUT}/stdout.txt" 2> "${OUT}/stderr.txt" || rc=$?
echo "${rc}" > "${OUT}/exit-code.txt"
kill "${SAMPLER}" "${MIRROR}" 2>/dev/null || true
wait "${SAMPLER}" "${MIRROR}" 2>/dev/null || true
save_deck_stdout
# Kernel OOM kills, when the job user may read them.
{ dmesg 2>/dev/null || true; } | grep -i 'out of memory\|oom-kill' | tail -n 5 > "${OUT}/oom.txt" || true
step "done"
echo "batch-external-drc: ${MODE}: klt drc exited ${rc}"
