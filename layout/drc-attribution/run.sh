#!/usr/bin/env bash
#
# layout/drc-attribution/run.sh LIBRARY_GDS OUT_DIR
#
# Reproduces the logs of an attribution record from committed streams. These are
# layer-subset diagnostics, not full-deck DRC runs and not a DRC verdict. ASAP7
# is a predictive PDK and this block is never fabricated.
#
# LIBRARY_GDS is asap7sc7p5t_28_R_220121a.gds of The-OpenROAD-Project/
# asap7sc7p5t_28 at f970bd3c3292b79ae4d022a3ec80533534614066 (decision 0001).
# OUT_DIR must not exist. Needs the KLayout application on PATH, about 4 GiB of
# memory and a few minutes. Environment: KLAYOUT (default: klayout).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "${HERE}/../.." && pwd)"
LIB="$(realpath "${1:?usage: run.sh LIBRARY_GDS OUT_DIR}")"
OUT="${2:?usage: run.sh LIBRARY_GDS OUT_DIR}"
KLAYOUT="${KLAYOUT:-klayout}"
[[ ! -e ${OUT} ]] || { echo "refusing an existing ${OUT}" >&2; exit 2; }
mkdir -p "${OUT}"
OUT="$(realpath "${OUT}")"
SCRATCH="$(mktemp -d)"
trap 'rm -rf -- "${SCRATCH}"' EXIT

ATTESTED=layout/records/2026-12-29-nosampler-from-def-asap7-n8/npu_top.gds.gz
VIA_IN_PIN=layout/records/2026-12-29-via-in-pin-from-def-asap7-n8/npu_top.gds.gz
cd "${REPO}"
{
    "${KLAYOUT}" -v
    sha256sum "${ATTESTED}" "${VIA_IN_PIN}"
    echo "$(sha256sum "${LIB}" | cut -d' ' -f1)  asap7sc7p5t_28_R_220121a.gds"
    (cd "${HERE}" && sha256sum attribute.drc cells_only.py library_cells.py rescale.py track_offsets.py run.sh)
} >"${OUT}/inputs.txt"
gzip -dc "${ATTESTED}" >"${SCRATCH}/attested.gds"
gzip -dc "${VIA_IN_PIN}" >"${SCRATCH}/via-in-pin.gds"

kl() { "${KLAYOUT}" -b -r "${HERE}/$1" "${@:2}"; }
rules() { # LOG STREAM GROUP...
    local log="$1" stream="$2" group
    for group in "${@:3}"; do
        echo "== ${group}"
        kl attribute.drc -rd "input=${stream}" -rd "group=${group}"
    done >"${OUT}/${log}"
}
kl rescale.py -rd "input=${SCRATCH}/attested.gds" -rd "out=${SCRATCH}/fine.gds"
kl cells_only.py -rd "input=${SCRATCH}/attested.gds" -rd "out=${SCRATCH}/cells-only.gds"
rules rules-attested.txt "${SCRATCH}/attested.gds" gate sdt m1 m3 m4 m5 m6 m7
rules rules-attested-fine-grid.txt "${SCRATCH}/fine.gds" gate sdt m1 m3 m4 m5 m6 m7
rules rules-via-in-pin.txt "${SCRATCH}/via-in-pin.gds" gate sdt m1 m3 m4 m5 m6 m7
rules rules-cells-only.txt "${SCRATCH}/cells-only.gds" m1 m3
kl track_offsets.py -rd "input=${SCRATCH}/attested.gds" >"${OUT}/track-offsets.txt"
kl library_cells.py -rd "input=${SCRATCH}/attested.gds" -rd "library=${LIB}" >"${OUT}/library-cells.txt"
