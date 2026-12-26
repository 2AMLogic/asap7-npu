# Corrected SS SDF for the December 8 route

OpenROAD finished the 8 × 8 export in 19.82 s with 1,107,140 KiB peak RSS
(native process, two threads). The [run](run.json) and [input hashes](inputs.sha256)
identify the routed DEF, netlist, request, LEFs, five RVT_SS libraries and
export scripts. These are predicted delays for ASAP7 at 0.63 V and 100 °C.

## Wire units and comparison

The [first export](../2026-12-26-sta-postroute-n8/) passed
`0.00016579` pF/µm to `set_wire_rc` with fF command units. The corrected
script (commit `29f8b1f`) selects pF for both signal and clock
RC, so the input represents 0.16579 fF/µm. Resistance stays at 0.0242 kΩ/µm.
The request, DEF, netlist and library hashes match the first export.
The route already used pF, as described in [#145](https://github.com/2AMLogic/asap7-npu/issues/145).

The first export used OpenROAD 26Q3-1510. This run used 26Q4-4893-gc5dfe53e3a.
To isolate the unit change, two additional runs on 26Q4-4893 used the same
unrouted DEF and merged SS Liberty. Both printed `report_units` and
`report_net` for `clk` and `clknet_1_0_0_clk` before `write_sdf`. Only the
capacitance argument of `set_cmd_units` differed. The logs confirmed 1 fF
and 1 pF respectively. Both SDFs matched this record byte for byte after
removing the `(DATE ...)` line. The normalized SHA-256 is
`997a6f1be0caf978af47e2b96c4d7feaa3bcea9286eb9fd03c3975ab444b2040`.
This comparison leaves the cause of the difference from 26Q3 unresolved.

## Predicted timing

The 1 ps SDF contains 352,421 `IOPATH` entries, 4,585 `TIMINGCHECK`
sections and 184,548 `INTERCONNECT` entries. Of the latter, 848 have a
nonzero delay, with a maximum of 0.001 ps. The four banks have no Liberty
view, so none has an internal `IOPATH`. Separately, 876 zero-delay
`INTERCONNECT` entries touch the bank instances, including all four clock
pins. OpenROAD estimates parasitics from global routing
over the committed placement and clock tree. The [timing report](npu_top_ss.rpt)
shows worst setup slack −0.6270 ns and worst hold slack −0.0292 ns with
the propagated 2.0 ns clock and zero I/O delays. The [log](openroad.log)
records the tech LEF grid rounding warning. The memory paths remain untimed.

The [item 7 attempt](../../../verification/records/20261226T164919Z-503d327b/)
used this stream. klt refused conditional-only cell arcs before compilation.

## Superseded

This estimate is kept as a historical experiment. The
[routed-SPEF export](../2026-12-26-spef-sta-postroute-n8/) is the current one.

## Reproduce

Run `layout/flow/postroute-sdf.sh` as of commit `29f8b1f` from the repository root with GNU time
and OpenROAD on PATH and a fresh `RECORD_DATE`. The script builds the pinned
PDK root if needed. For the unit comparison, run the same export with
`-capacitance fF` in place of `-capacitance pF` on a scratch copy of the Tcl.
Compare the two streams with the date removed.

```sh
gzip -dc npu_top_RVT_SS.sdf.gz | sed '/^ *(DATE /d' | sha256sum
```
