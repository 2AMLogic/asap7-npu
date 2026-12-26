# 2026-12-26 post-route SS SDF, `ARRAY_N = 8`: finished

Append-only record. A tool result against a predictive model, not a measurement.

**Outcome: `finished`.** One `openroad` run of `layout/flow/postroute-sdf.sh`
(26.5 s wall, 30.9 MiB peak, 2 threads) wrote `npu_top_RVT_SS.sdf.gz`: the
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
`TIMINGCHECK` sections, no entry for a `npu_sram_bank` instance.

Two properties of the route's own parasitic model carry into it, unchanged
and disclosed:

- **Every `INTERCONNECT` delay is zero.** The route request's
  `library.wire_rc` is `0.0242` / `0.00016579` with the field named
  `_pf_per_um`, but OpenSTA reads `set_wire_rc` in the first Liberty's units
  and this Liberty's is the fF: `0.00016579 fF/um` is a thousandth of a
  plausible wire capacitance, so the estimate carries wire resistance and
  no wire capacitance, and no net has a delay. The cell delays are real SS
  arcs loaded by the routed fanout's pin capacitance. The same reading
  applied to the route stage's own TT timing (`power_basis.parasitics:
  estimate_only` in its `report.json`). Filed as a repo issue against
  `layout/flow/make-request.py`.
- **No arc through a memory bank is timed.** The route gave the macros no
  Liberty (`macros[].lib: null`), and this run does the same, so the SDF
  holds no `IOPATH` for a macro and the banks simulate on the behavioural
  model's zero delay (decision 0006). In this netlist the banks' `clk` pins
  hang off the CTS trunk (`clknet_1_0_0_clk`, `clknet_1_1_0_clk`, about
  0.06–0.09 ns) while the leaf flops clock at 0.238–0.2705 ns
  (`npu_top_ss.rpt`); STA never saw that skew because the macro has no
  clock pin timing. That skew is the probable reason the annotated suite
  returns wrong bank data (the verification record).

## Predicted timing at SS (a tool result, `npu_top_ss.rpt`)

At the 2.0 ns flow input, global-route estimate, propagated clock: worst
setup slack **−0.63 ns**, TNS −23.49 ns; worst hold slack **−0.03 ns**,
TNS −0.63 ns; clock skew 0.03 ns. The critical path is about 2.6 ns at SS.
The bit-exact bench clocks at 10 ns, so no setup path is near its limit
there; the failure it sees is not a period problem. This is not an item 5
citation (#81 owns corner verification) and the predicted clock in
`spec/npu.md` is unchanged and not claimed at any size.

## Reproduce

```
layout/flow/postroute-sdf.sh            # writes a new dated record; PDK_ROOT as in layout/README.md
```

The script builds the throwaway PDK root if it is missing, removes the DEF's
net routing (`flow/strip-routed.py`), runs `flow/postroute-sdf.tcl` and
copies the stream in gzip-compressed. Two runs differ in the SDF's `(DATE)`
line only.

## Files

`npu_top_RVT_SS.sdf.gz`, `npu_top_ss.rpt` (the timing report), `openroad.log`
(without the Liberty reader's repeated `STA-1212` warnings), `time-v.txt`,
`inputs.sha256`, `tool-versions.txt`, `run.json`.
