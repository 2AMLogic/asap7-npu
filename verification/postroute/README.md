# verification/postroute

The stamped bit-exact suite (`../tests/test_bitexact.py`, unmodified) run
against the **post-route gate-level netlist** with **SS SDF back-annotation**
through the pinned `klt functional-verification`: T1 item 7 (issue #82).

**Item 7 remains unmet.** All three attempts used the December 8 post-route
netlist. The manifest has no item 7 citation.

- [Routed-SPEF export, klt 0.10.12](../records/20261226T171739Z-503d327b/). The same
  refusal as the next entry: six conditional-only arcs, no tests started.
- [Corrected-unit estimate, klt 0.10.12](../records/20261226T164919Z-503d327b/).
  The workflow pin refused the full request before compilation. Six cell arcs
  (A and B to Y on three XOR/XNOR cell types) have only conditional delays.
  Icarus cannot apply them, so klt rejects the request under
  [klayout-tools#9513](https://github.com/2AMLogic/klayout-tools/issues/9513).
  The [error](../records/20261226T164919Z-503d327b/error.json) identifies
  the arcs and counts both classes of conditional entries. No tests started.
- [Original export, klt ce6583fe](../records/20261226T152400Z-503d327b/).
  The first bit-exact comparison failed and the run stopped during the
  second test. Icarus reported 24 interconnect errors and ran at about
  1.8 s per clock cycle. The original exporter used fF for a pF input.
  Those observations apply to that attempt alone.

| Path | Role |
|---|---|
| `functional-verification-request.json` | The request: the December 8 post-route netlist, the decision-0006 bank model, the five ASAP7 RVT Verilog models, the stamped `test_bitexact`, `options.sdf` at corner `max`. |
| `run.sh` | Verifies the netlist, compressed SDF and decompressed stream against the layout record, then runs the request with the SDF in `work/`. |
| `cells/` | The PDK's own Verilog cell models (`asap7sc7p5t_28` @ `f970bd3`, `Verilog/*_RVT_TT_201020/220101.v`), BSD-3, pinned by `cells/cells.sha256`. The TT tag is the file name: the models' specify paths are zero-delay placeholders the SDF overrides. |

## The two corners, recorded separately

- **Library corner**: `RVT_SS`, 0.63 V / 100 °C (`spec/npu.md`). It fixes
  the cell delays in the SDF
  ([routed-SPEF export](../../layout/records/2026-12-26-spef-sta-postroute-n8/),
  written by `layout/flow/postroute-sdf.sh`).
- **SDF triplet member**: `options.sdf.corner: "max"`, the slowest member of
  each `min:typ:max` triplet of that SS library (`iverilog -T max`). All
  three members use the same SS library.

## Memory treatment

The four `npu_sram_bank` instances simulate on
`rtl/pdk/asap7-sim/npu_sram_bank.v` (decision 0006): synchronous, read data
one clock after the address, zero delay, no `specify` block. Two separate
facts about the SDF:

- **No internal arcs.** The banks have no Liberty view, so there is no
  `IOPATH` for a bank and no path through one is timed.
- **Bank pins are annotated.** Every export has 876 `INTERCONNECT` entries
  touching the four bank instances, including all four clock pins. All are
  zero delay in the two estimated exports and nonzero in the routed-SPEF one.

The first attempt's record describes a possible clock skew race, not
confirmed by a waveform. No simulation has run with the routed-SPEF delays.

## Run it

```
verification/postroute/run.sh                     # the suite; KLT defaults to the signoff pin via uvx
TESTCASE=test_workload_mm_smoke verification/postroute/run.sh   # one test, a probe
```

Environment: `KLT` (the command; default is the pin recorded in
`.github/workflows/signoff.yml` with klt's `functional-verification` extra),
`SDF_RECORD`, `NPU_SEED` (default `1041897654`, the RTL record's seed, so the
same random vectors are drawn), `ARRAY_N` (default 8). `run.sh` needs
`iverilog` 13 on `PATH`. Each run keeps its SDF, request and klt output in
its own `work/run.*/`. The netlist has no `ARRAY_N` parameter, so the
request carries no `parameters` (klt refuses them with `options.sdf`) and
the stamped bench takes the size from the environment instead.

A run worth keeping is copied by hand into a new `../records/` directory
with a `record.json`; the transcripts carry absolute paths that klt has no
option to make portable, so the record names the replacements.

## What would make item 7 pass

The full suite needs a simulator path that preserves the conditional
`IOPATH` delays and finishes all 11 tests with `environment.sdf.annotated:
true`. Selecting only interconnect would discard all cell delays. The original
[interconnect diagnostics](https://github.com/2AMLogic/klayout-tools/issues/11372)
and the suspected bank clock race also need checking in a completed run.
