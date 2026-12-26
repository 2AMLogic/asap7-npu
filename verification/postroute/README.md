# verification/postroute

The stamped bit-exact suite (`../tests/test_bitexact.py`, unmodified) run
against the **post-route gate-level netlist** with **SS SDF back-annotation**
through the pinned `klt functional-verification`: T1 item 7 (issue #82).

**Item 7 remains unmet.** All four attempts used the December 8 post-route
netlist. The manifest has no item 7 citation.

- [Routed-SPEF replay with ns units, klt 0.10.12](../records/20261226T173812Z-1c9ac69f/).
  The converted simulation SDF produced the same six-arc refusal as the
  archived ps input. Zero of 11 tests started.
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
| `functional-verification-request.json` | Request template for the bank model, five ASAP7 RVT Verilog models, stamped `test_bitexact` and SDF corner `max`. The materializer adds the netlist from the selected layout record and the simulation SDF. |
| `run.sh` | Verifies the selected netlist, archive and decompressed stream, then runs klt with a private 1 ns SDF. |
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

The first attempt used a 10 ns bench clock and a 1 ps SDF with 1 ns cell
models. Icarus can apply those cell delays 1,000 times too large. Both a
timing failure and a bank-clock race remain possible causes of the GEMM
mismatch. The full routed design has yet to start simulation.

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

Each run directory contains the verified `export.sdf` in ps, its
`simulation.ns.sdf` copy in the models’ ns unit, a `simulation.ns.sdf.sha256`
checksum and the `request.json` passed to klt. The conversion divides every
wire delay, cell delay and timing-check limit by 1,000, including signed
values and conditional arcs. The routed clock buffer’s predicted max rising
delay is 46.086 ps. The shipped model simulates it as 50 ps at 10 ps
precision (`python3 -I layout/flow/tests/test-sdf-cell.py`).

## Replay the archived 1 ps routed request

In the [17:17 attempt](../records/20261226T171739Z-503d327b/), the archived
`request.json` and its SHA-256 identify the template. The historical runner
expanded its source, testbench and SDF paths in a private work directory
before invoking klt. The following commands replay that request from a
checkout containing PR #144.

```sh
git worktree add --detach ../asap7-npu-replay e8db08d85000e77b55548489754a1cb66a1a6222
cd ../asap7-npu-replay
cmp verification/records/20261226T171739Z-503d327b/request.json \
    verification/postroute/functional-verification-request.json
SDF_RECORD=layout/records/2026-12-26-spef-sta-postroute-n8 verification/postroute/run.sh
```

With the workflow pin the expected exit is 1. The diagnostic is recorded in
[error.json](../records/20261226T171739Z-503d327b/error.json). Running the
current `run.sh` on the same record selects the 1 ns simulation copy.

## What would make item 7 pass

The full suite needs a simulator path that preserves the conditional
`IOPATH` delays and finishes all 11 tests with `environment.sdf.annotated:
true`. Selecting only interconnect would discard all cell delays. The original
[interconnect diagnostics](https://github.com/2AMLogic/klayout-tools/issues/11372)
and the suspected bank clock race also need checking in a completed run.
