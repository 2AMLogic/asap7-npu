# 2026-12-26 post-route SS SDF, `ARRAY_N = 8`: finished

Append-only record. A tool result against a predictive model, not a measurement.

**Correction.** This export used fF command units for a pF input. The
[new export](../2026-12-26-pf-sta-postroute-n8/) uses pF and documents a
controlled comparison. The original stream and report below describe the
historical verification attempt.

**Outcome: `finished`.** One `openroad` run of `layout/flow/postroute-sdf.sh`
(26.5 s wall, 2 threads; 30.9 MiB host-side RSS of the Docker wrapper,
the containerized engine's peak unmeasured) wrote `npu_top_RVT_SS.sdf.gz`: the
IEEE-1497 delay file of the December 8 route at the SS library corner, for
T1 item 7's SDF-annotated re-run of the bit-exact suite (issue #82). The
simulation record is `verification/records/20261226T152400Z-503d327b/`.

| | |
|---|---|
| Route | `layout/records/2026-12-08-asap7-n8`: DEF `5a60d559…e9cb87`, post-route netlist `a7ed2b69…711d5e`, request `85febea0…6ede` (`inputs.sha256`, `run.json`) |
| Library | `asap7sc7p5t_28` RVT **SS**, 0.63 V / 100 °C (`spec/npu.md`): the five normalised `RVT_SS` files merged into one library (`postroute-sdf.sh` step 2) |
| Constraint | the route request's own: 2.0 ns clock, 0 ns I/O delays |
| Wire RC | the route request's own `library.wire_rc`, verbatim |
| Parasitics | OpenROAD global-route estimate (`estimate_parasitics -global_routing`), propagated clock |
| Tools | OpenROAD `26Q3-1510-g6cb3f2b704` through the host's Docker wrapper (`tool-versions.txt`) |
| SDF | stream sha256 `d322d584…0f93` (62,852,186 bytes), `.gz` sha256 `ab388c04…6ae3` |

## What the SDF is

`write_sdf -divider . -include_typ`, the command and flags `klt
place-and-route`'s own `post_route_sdf` uses. Header: `(VOLTAGE 0.63::0.63)`,
`(TEMPERATURE 100.000::100.000)`, `(DIVIDER .)`, `(TIMESCALE 1ps)`. 352,421
`IOPATH` entries (largest 178.6 ps), 184,548 `INTERCONNECT` entries, 4,585
`TIMINGCHECK` sections.

- **Every `INTERCONNECT` delay is zero in this stream.** The exporter set
  `-capacitance fF` before passing the route's `0.00016579` pF/µm value,
  making the command input 1,000 times too small. klt sets pF in the route
  itself ([#145](https://github.com/2AMLogic/asap7-npu/issues/145)).
  The comparison on a later OpenROAD build found identical delays under
  both units, so the cause of the zeros in this run remains open.
- **No arc through a memory bank is timed.** The route gave the macros no
  Liberty (`macros[].lib: null`), and this run does the same, so the SDF
  holds no internal `IOPATH` for a bank and the banks simulate on the
  behavioural model's zero delay (decision 0006).
- **Bank pins are in the SDF.** 876 `INTERCONNECT` entries touch the four
  bank instances, all zero delay, including all four clock pins (the first at
  decompressed line 5038). In this netlist the banks' `clk` pins
  hang off the CTS trunk (`clknet_1_0_0_clk`, `clknet_1_1_0_clk`, about
  0.06–0.09 ns) while the leaf flops clock at 0.238–0.2705 ns
  (`npu_top_ss.rpt`); STA never saw that skew because the macro has no
  clock pin timing. A bank-clock race is one hypothesis for the GEMM mismatch.
  The run ended before a waveform could test it.

## Predicted timing at SS (a tool result, `npu_top_ss.rpt`)

At the 2.0 ns flow input, global-route estimate, propagated clock: worst
setup slack **−0.63 ns**, TNS −23.49 ns; worst hold slack **−0.03 ns**,
TNS −0.63 ns; clock skew 0.03 ns. The critical path is about 2.6 ns at SS.
The historical simulation passed this 1 ps SDF directly to Icarus with
1 ns cell models. Icarus can therefore apply cell delays 1,000 times too
large. Comparing the bench’s 10 ns period with the predicted 2.6 ns path
cannot exclude a timing failure. The cause of the GEMM mismatch remains
open. Issue #81 tracks item 5 corner verification.

## Reproduce

Use the exporter at `e72eda19859f1dd68791220a97f5ed04dc83f4fd` with OpenROAD
26Q3-1510 and a fresh `RECORD_DATE` for the historical attempt. The current
`layout/flow/postroute-sdf.sh` writes a new record with the corrected units.

The committed `openroad.log` and `time-v.txt` have host paths replaced by
`<checkout>`, `<work>` and `<PDK_ROOT>`.

## Files

`npu_top_RVT_SS.sdf.gz`, `npu_top_ss.rpt` (the timing report), `openroad.log`
(without the Liberty reader's repeated `STA-1212` warnings), `time-v.txt`,
`inputs.sha256`, `tool-versions.txt`, `run.json`.
