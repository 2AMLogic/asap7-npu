# Flat LVS on the refined 8 × 8 stream

The layout is the December 28 DEF replayed on the 0.00025 µm grid. The
request reads it from the December 30 worker record. The item 2 record
`../../records/2027-01-01-finfet-grid-from-def-asap7-n8/` holds the same
bytes (sha256 `5c59c0e7…`). The gate-level Verilog reference is the post-route netlist from that same DEF
record. The input digests in `inputs.sha256` bind the two files, the request,
the standard-cell CDL and the bank declaration.

## Reference and comparison

The standard-cell pin order and transistor bodies come from
[`CDL/LVS/asap7sc7p5t_28_R.cdl` in the pinned cells library](https://github.com/The-OpenROAD-Project/asap7sc7p5t_28/blob/f970bd3c3292b79ae4d022a3ec80533534614066/CDL/LVS/asap7sc7p5t_28_R.cdl).
Stage that vendor file beside the request. The other CDL lists all 125 pins
from `layout/macros/npu_sram_bank.lef` in LEF order and has an empty device
body. The packaged FinFET deck does not support `layout.abstract_cells`.
Flattening discards the empty macro instances. Macro interiors and macro
pin connections remain unverified. FinFET pin-only comparison is tracked
in [klayout-tools#12082](https://github.com/2AMLogic/klayout-tools/issues/12082).

The request selects the KLayout engine and the packaged `asap7` deck. Both
layout and reference flattening are enabled. Stack normalization is enabled
for the library masters that draw parallel series stacks. Power connectivity
is enabled for `VDD` and `VSS`, with the assumed NMOS bulk tied to `VSS` and
PMOS bulk to `VDD` (decision 0003). Issue #25 owns the LVS verdict.

## Observed extraction

The [stderr transcript](stderr.txt) reaches `l2n_extract_netlist` at 192 s
and reports it through 593 s. The pinned FinFET extractor calls
[`check_dbu` before connectivity extraction](https://github.com/2AMLogic/klayout-tools/blob/1b91a1d15f443eec46f0f42506c2b3ff4dcd9fcf/src/klayout_tools/extract_finfet.py#L860-L878).
The last heartbeat reports `device_extraction` at 3,565 s overall.
The external timeout stopped the run at **3,600 s** with exit 124. klt
had written progress to stderr and had yet to emit its JSON report.
The comparison, warning list and power-connectivity verdict are unavailable.

The [process-tree sampler](peak-rss.txt) observed **4,566,704 KiB** peak RSS.
Sampling began at 01:08:29 UTC and read the live descendants' lifetime
high-water marks. [GNU time](time-v.txt) recorded the full wall time and
141,152 KiB for the processes it accounted for. The
[scaling record](../../tool-scaling/2026-12-30-lvs-8x8-flat-01.json) includes
the host load, stream hash and deck hash; its
[correction](../../tool-scaling/2026-12-30-lvs-8x8-flat-02.json) links the
upstream issue for the extraction limit,
[klayout-tools#12536](https://github.com/2AMLogic/klayout-tools/issues/12536).
A [second correction](../../tool-scaling/2026-12-30-lvs-8x8-flat-03.json) gives
the flattened polygon count and klt's pseudonymous host ID.
The [timeout finding on #25](https://github.com/2AMLogic/asap7-npu/issues/25#issuecomment-8206491263)
was written before it was filed.

## Repeat

Use klt `1b91a1d1` (0.10.15), the signoff workflow's pin when this ran. From the project
root, with GNU time on PATH, stage and check the reference, then run the case
in a scratch copy to retain this record.

```sh
case_dir=layout/lvs/2026-12-30-finfet-grid
curl -fL -o "$case_dir/asap7sc7p5t_28_R.cdl" \
  https://raw.githubusercontent.com/The-OpenROAD-Project/asap7sc7p5t_28/f970bd3c3292b79ae4d022a3ec80533534614066/CDL/LVS/asap7sc7p5t_28_R.cdl
(cd "$case_dir" && sha256sum -c inputs.sha256)
env time -v -o "$case_dir/time-v.txt" timeout -k 60 3600 \
  klt lvs "$case_dir/request.json" --format json -o "$case_dir/report.json.gz" \
  > "$case_dir/stdout.txt" 2> "$case_dir/stderr.txt"
```
