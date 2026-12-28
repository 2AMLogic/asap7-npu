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
# Runners call refuse_existing_record after naming OUT and warm_pdk_root
# before using the PDK. The route and STA runners call check_macro_views
# with their scratch destinations. Route, merge and pre-route STA call
# klt_version when writing their records.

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

# The macro LEF and its three placeholder Liberty views are generated
# (gen-macro-lef.py, gen-macro-lib.py) and committed under layout/macros. A
# runner that hands a tool those views first regenerates them into the scratch
# destinations it passes -- the LEF written to LEF, the Liberty views to the
# existing directory LIB_DIR -- and requires each to match the committed
# bytes, so a view no generator produces stops the runner before any tool
# runs instead of pinning it in a record. The route's request then names the
# committed files; each STA runner copies the validated Liberty views into
# sta-inputs/ beside the LEF, where its request reads all four. Refuses in
# the order LEF, SS, TT, FF: exit 1 with the runner's own diagnostic.
check_macro_views() {
  local lef="${1}" lib_dir="${2}" c
  python3 -I "${HERE}/gen-macro-lef.py" >"${lef}"
  cmp -s "${lef}" layout/macros/npu_sram_bank.lef \
    || die "layout/macros/npu_sram_bank.lef differs from gen-macro-lef.py output: regenerate and commit it" 1
  python3 -I "${HERE}/gen-macro-lib.py" "${lib_dir}" >/dev/null
  for c in ss tt ff; do
    cmp -s "${lib_dir}/npu_sram_bank_${c}.lib" "layout/macros/npu_sram_bank_${c}.lib" \
      || die "layout/macros/npu_sram_bank_${c}.lib differs from gen-macro-lib.py output: regenerate and commit it" 1
  done
}

# Probe after stopping the memory sampler and before creating OUT. Both
# record outputs use the captured stdout, including any partial output on
# failure. Report the probe's status on stderr and keep the stage's status.
klt_version() {
  local limit="${FLOW_TIMEOUT_S:-60}"
  if (( limit > 60 )); then limit=60; fi
  KLT_VERSION="$(timeout --kill-after=5 "${limit}" "${KLT[@]}" --version)" \
    || echo "${SELF}: klt --version exited $?" >&2
}
