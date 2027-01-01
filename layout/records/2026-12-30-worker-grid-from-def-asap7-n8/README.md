# December 30 DEF replay on the ASAP7 FinFET grid

**Correction.** `geometry.json` and the placed polygon total below count
pieces: KLayout's deep region store split the complex polygons on layer 19/0.
[`geometry-corrected.json`](geometry-corrected.json) counts them as drawn:
2,191,183 on 19/0 in place of 2,473,892, and **24,271,766** in all in place of
24,554,475, the same in both streams and equal to klt stats'
`flattened_polygon_count`. Every other value is unchanged, including the empty
XOR on all 31 layer/datatype pairs.

The pinned batch runner ran on a shared dispatch worker at source commit
`72a1f1dc8cfe4be55a76c375e190a00640ca6e0c`. GNU time recorded 1,014.64 s
wall and 3,448,596 KiB peak RSS. The process-tree sampler observed the
higher peak of 3,452,744 KiB used in the record. The host and load are in
[run.json](run.json). These are worker resource figures. The fleet submitter
returned `aws not on PATH` before launch.

The only klt stage was `place-and-route --from-def` at batch pin
`6d58cf55ed89ca5180fa3491c66f56496bca5339`. The [report](report.json)
records `stage_reached: merge` and the source DEF content hash. No OpenROAD
routing stage ran. The runner verified the December 28 compressed DEF and
its sibling post-route Verilog against the [original route](../2026-12-28-rerun-asap7-n8/run.json),
staged the 0.00025 µm output grid and the 1,000,000 via-placement cap, and
kept the stack sampler off. The source request hash, the two overrides and
the matching netlist hash are in [run.json](run.json). [inputs.sha256](inputs.sha256)
binds the effective request, macro LEF, route DEF and netlist.

The finished stream contains 163,209,570 uncompressed bytes. Its committed
gzip SHA-256 is `5c59c0e75d3dedf0899ad599ff4d2596cb7f56cf417ddb672afa96b044ef3938`.
The report and GDS readback both give **0.00025 µm/DBU**. The layer map
resolved `exact` and `via_pad_trim` reported `trimmed`. Its tip check counted
8,904 violations, including 7,869 on via pads. The M4 repair left 44,777
targets. Issue #24 owns the deck-level DRC run.

## Readback

[Pin readback](pin-text.txt) checked all 94 distinct top-level pin names
against the DEF. M4 carries `clk`, M5 has 91 names and M6 carries `VDD`
and `VSS`.

| KLayout readback | December 29 | This replay |
|---|---:|---:|
| Top cell | npu_top | npu_top |
| Cells | 109 | 189 |
| Shapes across cell definitions | 932,495 | 939,821 |
| Instance records | 1,441,032 | 1,441,032 |

The [geometry comparison](geometry.json) found equal physical bounds and an
empty mask XOR on all 31 layer/datatype pairs. Across placed instances,
both streams have 24,554,475 polygons and 2,894,754 text occurrences. The
label strings, coordinates and multiplicities agree on every layer.

KLayout creates 80 additional cell variants during the grid refinement.
Label presentation heights also change. For example, the `INVx1_ASAP7_75t_R`
`VDD` text at (0.154, 0.187) µm changes from 0.025 to 0.00625 µm in height.
The [tool reproducer](https://github.com/2AMLogic/asap7-npu/issues/175#issuecomment-8205016997)
uses a single leaf at two orientations.

To repeat the checks from the repository root with KLayout Python 0.30.12:

```sh
old=layout/records/2026-12-29-nosampler-from-def-asap7-n8
new=layout/records/2026-12-30-worker-grid-from-def-asap7-n8
python -I layout/flow/tests/test-record-grid.py "$old" "$new"
python -I layout/flow/tests/test-record-pin-text.py "$new"
```

The [fleet submission command](https://github.com/2AMLogic/asap7-npu/issues/175#issuecomment-8204669729)
uses a separate record label for an independent replay.
