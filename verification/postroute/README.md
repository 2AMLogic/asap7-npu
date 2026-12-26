# verification/postroute

The stamped bit-exact suite (`../tests/test_bitexact.py`, unmodified) run
against the **post-route gate-level netlist** with **SS SDF back-annotation**
through the pinned `klt functional-verification`: T1 item 7 (issue #82).

**Status: not met.** The one run recorded
(`../records/20261226T152400Z-503d327b/`) did not finish: the first test
failed its bit-exact compare and the annotated simulation runs at about
1.8 s per clock cycle on Icarus 13, so the eleven tests do not complete on
this engine. No passing SDF-annotated report exists, and
`manifests/asap7-npu.json` cites nothing for item 7. The record says what
was run, what came back and the probable cause; nothing in it is waived.

| Path | Role |
|---|---|
| `functional-verification-request.json` | The request: the December 8 post-route netlist, the decision-0006 bank model, the five ASAP7 RVT Verilog models, the stamped `test_bitexact`, `options.sdf` at corner `max`. |
| `run.sh` | Materializes the SDF from its layout record into `work/` and runs the request. Not a results writer. |
| `cells/` | The PDK's own Verilog cell models (`asap7sc7p5t_28` @ `f970bd3`, `Verilog/*_RVT_TT_201020/220101.v`), BSD-3, pinned by `cells/cells.sha256`. The TT tag is the file name: the models' specify paths are zero-delay placeholders the SDF overrides. |

## The two corners, recorded separately

- **Library corner**: `RVT_SS`, 0.63 V / 100 °C (`spec/npu.md`). It fixes
  every delay value in the SDF
  (`layout/records/2026-12-26-sta-postroute-n8/`, written by
  `layout/flow/postroute-sdf.sh`).
- **SDF triplet member**: `options.sdf.corner: "max"`, the slowest member of
  each `min:typ:max` triplet of that SS library (`iverilog -T max`). It is
  not a second corner: min and typ are the same SS library's faster
  operating conditions.

## Memory treatment

The four `npu_sram_bank` instances simulate on
`rtl/pdk/asap7-sim/npu_sram_bank.v` (decision 0006): synchronous, read data
one clock after the address, zero delay, no `specify` block. The route timed
no macro arc and the SDF has no entry for a macro pin, so every path through
a bank is unannotated. See the record for the clock skew this exposes.

## Run it

```
verification/postroute/run.sh                     # the suite; KLT defaults to the signoff pin via uvx
TESTCASE=test_workload_mm_smoke verification/postroute/run.sh   # one test, a probe
```

Environment: `KLT` (the command; default is the pin recorded in
`.github/workflows/signoff.yml` with klt's `functional-verification` extra),
`SDF_RECORD`, `NPU_SEED` (default `1041897654`, the RTL record's seed, so the
same random vectors are drawn), `ARRAY_N` (default 8). `run.sh` needs
`iverilog` 13 on `PATH`. The netlist has no `ARRAY_N` parameter, so the
request carries no `parameters` (klt refuses them with `options.sdf`) and
the stamped bench takes the size from the environment instead.

A run worth keeping is copied by hand into a new `../records/` directory
with a `record.json`; the transcripts carry absolute paths that klt has no
option to make portable, so the record names the replacements.

## What would make item 7 pass

1. A simulator that finishes the suite with `IOPATH` annotation at this
   size. `options.sdf.entries: "interconnect"` is not that: every
   `INTERCONNECT` entry here is zero delay, so it would be a zero-delay run
   in substance. Verilator annotates SDF natively but klt rejects
   `engine: verilator` with `options.sdf` (documented; a feature request).
2. The bank clock skew resolved in the design or constraints (a Liberty view
   for the macro so CTS balances to it, or the banks clocked from the leaf
   network), then a new route, SDF and run.
3. The 24 zero-delay `INTERCONNECT` entries Icarus cannot insert although
   they carry no delay (2AMLogic/klayout-tools#11372): klt's diagnostic gate exits
   1 on them, so no response envelope is written for an otherwise annotated
   run.
