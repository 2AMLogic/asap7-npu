#!/usr/bin/env bash
#
# One flat DRC run of a committed stream: one tracked in Git, or one held in
# the fleet artifact store and named by a record's committed manifest
# (layout_custody.py). ASAP7 is a predictive PDK.
# Submit from the repo root with:
#
#   <2am>/infra/aws/repo-script-submit.py --source-dir . --script layout/flow/batch-drc.sh \
#       --shard "<RECORD_DATE> <TIMEOUT_S>" --output layout/tool-scaling \
#       --issue <N> --capacity on-demand \
#       --requirements layout/flow/batch-drc-requirements.txt --wait-for-capacity 600
#
# Options come first in the shard arguments. --mode flat|hierarchical (default
# flat) selects the deck's execution_mode; hierarchical needs a deck that has
# one. --deck-spec FILE (default layout/flow/asap7-drc-deck.json) names another
# deck; a spec may name its klt pin in "requirements", and the job must then be
# submitted with that file as --requirements.
# Each run takes a fresh sequence. Use --seq N at the start of the shard
# arguments to assign distinct numbers to jobs submitted from separate clones.
# HUP, INT or TERM after the sequence is reserved still writes the record.
#
# A stored stream is absent from a clean checkout. It is fetched to the path it
# would have had in the tree with the job's `klt artifact get`, which needs the
# artifact broker (KLT_ARTIFACT_BROKER: a fleet worker or batch job), and is
# re-hashed against the manifest entry. A stream that is missing from the
# store, does not re-hash, is not a recorded 8x8 layout or is not the expected
# digest stops here, before a sequence is reserved or the engine runs.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
SEQ=
MODE=flat
DECK_SPEC=layout/flow/asap7-drc-deck.json
while [[ ${1:-} == --* ]]; do
    case $1 in
        --seq)
            SEQ="${2:?--seq requires a positive integer}"
            [[ ${SEQ} =~ ^[1-9][0-9]*$ ]] || { echo "invalid sequence: ${SEQ}" >&2; exit 2; } ;;
        --mode)
            MODE="${2:?--mode requires flat or hierarchical}"
            [[ ${MODE} == flat || ${MODE} == hierarchical ]] || { echo "invalid mode: ${MODE}" >&2; exit 2; } ;;
        --deck-spec)
            DECK_SPEC="${2:?--deck-spec requires a file}"
            [[ -f ${DECK_SPEC} ]] || { echo "batch-drc: no deck spec ${DECK_SPEC}" >&2; exit 2; } ;;
        *) echo "batch-drc: unknown option: $1" >&2; exit 2 ;;
    esac
    shift 2
done
DATE="${1:?usage: batch-drc.sh [--seq N] RECORD_DATE [TIMEOUT_S [GDS GDS_SHA256]]}"
[[ ${DATE} =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || { echo "expected YYYY-MM-DD" >&2; exit 2; }
TIMEOUT_S="${2:-6000}"
[[ ${TIMEOUT_S} =~ ^[1-9][0-9]*$ ]] || { echo "batch-drc: TIMEOUT_S must be whole seconds: ${TIMEOUT_S}" >&2; exit 2; }
GDS="${3:-}"
EXPECTED=("${@:4}")
# With no GDS named, run the stream attested for item 2 and hold it to that digest.
if [[ -z "${GDS}" ]]; then
    ATTESTED="$(python3 -I layout/flow/write-drc-record.py default-layout)"
    read -r GDS GDS_DIGEST <<<"${ATTESTED}"
    EXPECTED=("${GDS_DIGEST}")
fi
# An incomplete spec is refused here, before a sequence is reserved or a run spent.
DECK_FIELDS="$(python3 -I layout/flow/write-drc-record.py deck-spec "${DECK_SPEC}")"
read -r DECK_COMMIT DECK_SHA256 RULE_CATEGORIES REQUIREMENTS <<<"${DECK_FIELDS}"
OUT=layout/tool-scaling

source layout/flow/batch-klt.sh "${REQUIREMENTS}"
# Check even cached bytes against this record. A different 8x8 stream
# could pass the design check below. The reader fetches only a missing copy.
if [[ -f "$(dirname -- "${GDS}")/npu_top.gds.manifest.json" ]]; then
    KLT_ARTIFACT="${KLT}" python3 -I layout/flow/layout_custody.py fetch "${GDS}" >/dev/null
fi
# Verify the 8x8 design identity before reserving a sequence or running the engine.
GDS_SHA256="$(python3 -I layout/flow/write-drc-record.py verify-layout -- "${GDS}" "${EXPECTED[@]}")"
# Probe the same engine klt will run: it honors KLT_KLAYOUT_BINARY over PATH.
KLT_KLAYOUT_BINARY="${KLT_KLAYOUT_BINARY:-$(type -P klayout)}" || { echo "batch-drc: klayout is required" >&2; exit 2; }
export KLT_KLAYOUT_BINARY
KLAYOUT_VERSION="$("${KLT_KLAYOUT_BINARY}" -v)"
GNU_TIME="$(type -P time)" || { echo "batch-drc: GNU time is required" >&2; exit 2; }

SCRATCH="$(mktemp -d)"
# shellcheck disable=SC2317 # Invoked by the EXIT trap.
cleanup() {
    local artifacts="${SCRATCH}/deck-artifacts"
    # klt can leave its directory unsearchable. Restore access for removal
    # after the writer has collected whatever it could read.
    if [[ ! -L ${artifacts} && -d ${artifacts} && -O ${artifacts} ]]; then
        chmod u+rwx -- "${artifacts}"
    fi
    rm -rf -- "${SCRATCH}"
}
trap cleanup EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM
export TMPDIR="${SCRATCH}"
DECK="${SCRATCH}/asap7.drc"
curl --fail --silent --show-error --location \
    "https://raw.githubusercontent.com/2AMLogic/klayout-tools/${DECK_COMMIT}/src/klayout_tools/decks/asap7.drc" -o "${DECK}"
echo "${DECK_SHA256}  ${DECK}" | sha256sum -c -

mkdir -p "${OUT}"
# From the reservation on, a catchable signal is noted and the record is still
# written; exiting here would leave only sidecars.
INTERRUPTED=
trap 'INTERRUPTED=129' HUP
trap 'INTERRUPTED=130' INT
trap 'INTERRUPTED=143' TERM
# The stderr file reserves the entire stem atomically and survives an
# interruption. Skip legacy groups even if only one sidecar was recovered.
n="${SEQ:-1}"
while true; do
    STEM="${DATE}-drc-8x8-${MODE}-${n}"
    prefix="${OUT}/${STEM}"
    if ! compgen -G "${prefix}.*" >/dev/null; then
        if (set -C; : > "${prefix}.stderr.txt"); then break; fi
        [[ -e "${prefix}.stderr.txt" ]] || exit 2
    fi
    [[ -z "${SEQ}" ]] || { echo "batch-drc: ${prefix} is already in use" >&2; exit 2; }
    n=$((n + 1))
done

CMD=("${KLT}" drc "${GDS}" --engine klayout --deck-file "${DECK}"
     --timeout-s "${TIMEOUT_S}" --expect-rule-categories "${RULE_CATEGORIES}" --max-violations 1000
     --portable-paths --format json -o "${SCRATCH}/report.json")
# Flat is the deck's default, so a flat run's command names no mode.
if [[ ${MODE} != flat ]]; then
    CMD+=(--deck-var "execution_mode=${MODE}")
    # A run that times out writes no report. Keep the deck's own stdout, which
    # names the mode it ran, and have klayout write it unbuffered so a kill
    # does not take it.
    CMD+=(--keep-deck-artifacts "${SCRATCH}/deck-artifacts")
    export KLAYOUT_SYNC_REAL="${KLT_KLAYOUT_BINARY}"
    export KLT_KLAYOUT_BINARY="${PWD}/layout/flow/klayout-sync/klayout"
fi
# Builtin reads: a forwarded signal cannot kill them and trip `set -e`.
read -r load1 load5 load15 _ < /proc/loadavg
LOAD_BEFORE="${load1} ${load5} ${load15}"
# Keep raw output outside the batch output tree until the writer removes
# machine identifiers. The empty stderr reservation remains visible on loss.
TIMED_CMD=("${GNU_TIME}" -v -o "${SCRATCH}/time-v.txt" "${CMD[@]}")
# The batch harness signals this script and its immediate children only. The
# supervisor takes down everything below it, so nothing outlives the record.
SUPERVISE=(python3 -I layout/flow/supervise.py)
rc=0
if [[ -z "${INTERRUPTED}" ]]; then
    # A signal to the process group takes GNU time down with the run, before it
    # writes anything. Elapsed time and peak memory are also measured from here.
    python3 -I layout/flow/sample-peak-rss.py "$$" "${SCRATCH}/peak-rss.txt" 1 &
    SAMPLER=$!
    LC_ALL=C "${SUPERVISE[@]}" --elapsed "${SCRATCH}/elapsed.txt" -- "${TIMED_CMD[@]}" \
        > "${SCRATCH}/stdout.txt" 2> "${SCRATCH}/stderr.txt" || rc=$?
    kill "${SAMPLER}" 2>/dev/null || true
    wait "${SAMPLER}" 2>/dev/null || true
else
    rc="${INTERRUPTED}"  # signalled before launch: do not start the run
fi
read -r load1 load5 load15 _ < /proc/loadavg
LOAD_AFTER="${load1} ${load5} ${load15}"
echo "batch-drc: ${STEM}: klt drc exited ${rc}"

# Publish the run before the optional size queries: after a signal the harness
# collects the outputs within seconds. The writer ignores a forwarded signal,
# while this shell still notes it and skips what is left.
write_record() (
    trap '' HUP INT TERM
    exec python3 -I layout/flow/write-drc-record.py "$@"
)
write_record \
  --out "${OUT}" --stem "${STEM}" --rc "${rc}" --timeout-s "${TIMEOUT_S}" \
  --gds "${GDS}" --gds-sha256 "${GDS_SHA256}" --deck-sha256 "${DECK_SHA256}" \
  --mode "${MODE}" --deck-spec "${DECK_SPEC}" \
  --scratch "${SCRATCH}" --executables "${GNU_TIME}" "${KLT}" "${KLT_KLAYOUT_BINARY}" \
  --klt-version "${KLT_VERSION}" --klayout-version "${KLAYOUT_VERSION}" \
  --load "load average before ${LOAD_BEFORE}, after ${LOAD_AFTER}" \
  --command "${TIMED_CMD[@]}"

# Layout size facts, added to the published record. A failure or a signal here
# leaves them null and the DRC run's record intact.
for query in stats cells; do
    [[ -z "${INTERRUPTED}" ]] || break
    "${SUPERVISE[@]}" -- "${KLT}" "${query}" "${GDS}" --format json > "${SCRATCH}/${query}.json" || true
done
[[ -n "${INTERRUPTED}" ]] || write_record add-size "${prefix}" --scratch "${SCRATCH}"
exit "${INTERRUPTED:-0}"
