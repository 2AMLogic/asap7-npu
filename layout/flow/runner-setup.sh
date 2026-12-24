#!/usr/bin/env bash
#
# layout/flow/runner-setup.sh -- the setup that run.sh and sta-preroute.sh,
# the two record-producing runners, share. Each used to carry its own copy,
# and the copies drifted (run.sh took a literal absolute KLT path, which the
# batch route passes; sta-preroute.sh word-split it). Source it from a
# runner, never run it: under `set -euo pipefail`, once HERE is set and the
# runner has `cd`ed to the repository root (the record paths are relative),
#
#   . "${HERE}/runner-setup.sh"
#
# Sourcing it names the runner (SELF, for die()'s messages), takes argument 1
# as the synthesis record (REC_IN, with the array size N parsed from its
# name), takes RECORD_DATE (DATE), applies the environment defaults both
# runners document in their headers (PDK_ROOT, KLT_CACHE_DIR,
# OPENROAD_THREADS, and bin/ first on PATH for the openroad shim) and parses
# KLT into an array: a word-split override, so it may carry arguments
# (`KLT="klt --trace"`), unless it is a literal absolute path to an existing
# file, which is one command and is not split.
#
# Two pieces need what only the runner knows, so they are functions the
# runner calls in its own order: refuse_existing_record once it has named
# its record directory (OUT) and before it touches anything else, and
# warm_pdk_root, its step 1.

SELF="$(basename "${BASH_SOURCE[1]}")"
die() { echo "${SELF}: $*" >&2; exit "${2:-2}"; }

REC_IN="${1:-rtl/synth/records/2026-10-27-asap7-n8}"
REC_IN="${REC_IN%/}"
[[ -f "${REC_IN}/npu_top_synth.v" && -f "${REC_IN}/envelope.json" ]] || die "not a synthesis record: ${REC_IN}"
[[ "$(basename "${REC_IN}")" =~ -asap7-n([0-9]+)$ ]] || die "record name must end in -asap7-n<N>: ${REC_IN}"
N="${BASH_REMATCH[1]}"
DATE="${RECORD_DATE:-$(date -u +%Y-%m-%d)}"

TMP="${TMPDIR:-/tmp}"
export PDK_ROOT="${PDK_ROOT:-${TMP}/asap7-npu-pdkroot}"
export KLT_CACHE_DIR="${KLT_CACHE_DIR:-${TMP}/asap7-npu-klt-cache}"
export OPENROAD_THREADS="${OPENROAD_THREADS:-2}"
export PATH="${HERE}/bin:${PATH}"
# Batch passes a literal executable path. Keep arguments in local overrides.
if [[ "${KLT:-}" == /* && -f "${KLT}" ]]; then
  KLT=("${KLT}")
else
  read -r -a KLT <<<"${KLT:-klt}"
fi

# Records are append-only: a runner refuses the record directory it would
# write if that already exists.
refuse_existing_record() {
  [[ ! -e "${OUT}" ]] || die "${OUT} exists; records are append-only: set RECORD_DATE to a new label"
}

# The PDK root with its physical views and layer map, built by
# make-pdk-root.sh unless it already has them (idempotent).
warm_pdk_root() {
  { grep -q '"views"' "${PDK_ROOT}/asap7/klt-pdk.json" 2>/dev/null \
      && [ -f "${PDK_ROOT}/asap7/klayout/tech/asap7.map" ]; } || "${HERE}/make-pdk-root.sh" "${PDK_ROOT}"
}
