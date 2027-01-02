#!/usr/bin/env bash
#
# layout/drc-attribution/run-stream.sh STREAM OUT_DIR [LOG_SUFFIX]
#
# The per-rule diagnostics of run.sh on one committed stream, plus the M4-M7
# W.3 breakdown, for a record that explains a flat DRC run of that stream.
# These are layer-subset diagnostics, not full-deck DRC runs and not a DRC
# verdict. ASAP7 is a predictive PDK and this block is never fabricated.
#
# STREAM is a committed npu_top.gds.gz under layout/records/, or the
# npu_top.gds a record holds in the artifact store: that one is fetched to its
# path with `klt artifact get` when absent and re-hashed against the record's
# manifest entry (layout/flow/layout_custody.py; the fetch needs the artifact
# broker, so a fleet worker). Logs are written
# to OUT_DIR as <name><LOG_SUFFIX>.txt and never overwritten, so two streams
# can share one record directory under different suffixes. Needs the KLayout
# application on PATH, about 4 GiB of memory and a few minutes. Environment:
# KLAYOUT (default: klayout).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "${HERE}/../.." && pwd)"
STREAM="${1:?usage: run-stream.sh STREAM OUT_DIR [LOG_SUFFIX]}"
OUT="${2:?usage: run-stream.sh STREAM OUT_DIR [LOG_SUFFIX]}"
SUFFIX="${3:-}"
KLAYOUT="${KLAYOUT:-klayout}"
cd "${REPO}"
if [[ -f "$(dirname -- "${STREAM}")/npu_top.gds.manifest.json" ]]; then
    python3 -I layout/flow/layout_custody.py fetch "${STREAM}" >/dev/null || exit 2
fi
[[ -f ${STREAM} ]] || { echo "no stream ${STREAM}" >&2; exit 2; }
mkdir -p "${OUT}"
OUT="$(realpath "${OUT}")"
LOGS=(inputs rules track-offsets m4-residues width-multiples)
for log in "${LOGS[@]}"; do
    [[ ! -e "${OUT}/${log}${SUFFIX}.txt" ]] || { echo "refusing an existing ${OUT}/${log}${SUFFIX}.txt" >&2; exit 2; }
done
SCRATCH="$(mktemp -d)"
trap 'rm -rf -- "${SCRATCH}"' EXIT

{
    "${KLAYOUT}" -v
    sha256sum "${STREAM}"
    (cd "${HERE}" && sha256sum attribute.drc m4_residues.py track_offsets.py width_multiples.drc run-stream.sh)
} >"${OUT}/inputs${SUFFIX}.txt"
if [[ ${STREAM} == *.gz ]]; then
    gzip -dc "${STREAM}" >"${SCRATCH}/stream.gds"
else
    cp -- "${STREAM}" "${SCRATCH}/stream.gds"
fi

kl() { "${KLAYOUT}" -b -r "${HERE}/$1" -rd "input=${SCRATCH}/stream.gds" "${@:2}"; }
for group in gate sdt m1 m3 m4 m5 m6 m7; do
    echo "== ${group}"
    kl attribute.drc -rd "group=${group}"
done >"${OUT}/rules${SUFFIX}.txt"
kl track_offsets.py >"${OUT}/track-offsets${SUFFIX}.txt"
kl m4_residues.py >"${OUT}/m4-residues${SUFFIX}.txt"
kl width_multiples.drc >"${OUT}/width-multiples${SUFFIX}.txt"
