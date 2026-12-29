# verification/postroute

The stamped bit-exact suite (`../tests/test_bitexact.py`, unmodified) run
against the **post-route gate-level netlist** with **SS SDF back-annotation**
through the pinned `klt functional-verification`: T1 item 7 (issue #82).

**Item 7 remains unmet.** All attempts used the December 8 post-route
netlist. The manifest has no item 7 citation.

- [klt 0.10.15, the current pin](../records/20261229T075234Z-74f6d3b2/). The
  request **passes klt's pre-build gate** for the first time: both fixes of
  v0.10.15 do what they claim against this design
  ([klayout-tools#11653](https://github.com/2AMLogic/klayout-tools/issues/11653)
  carries all 19,543 `COND`-only instances,
  [#11654](https://github.com/2AMLogic/klayout-tools/issues/11654) makes
  that pass take 24 s instead of 98 min). klt's own preparation reaches the
  gate in 1 min 15 s, then writes nothing for the next 25 min: the #2363
  physical-only pass classifies each of the retyped netlist's 19,631
  distinct cell names with one regex scan of every source text
  ([klayout-tools#11968](https://github.com/2AMLogic/klayout-tools/issues/11968)).
  Stopped by hand. Zero of 11 tests started.
- [Probe past that pass, klt 0.10.15 through a launcher](../records/20261229T082700Z-74f6d3b2/).
  Not evidence: the same pin run with only that one predicate indexed.
  The launch-to-shim interval was 179 s. `iverilog` built the annotated
  design in 73 s, `vvp` spent about 85 min in `$sdf_annotate`, and then
  **`test_workload_mm_smoke` passed bit-exactly**: the first bit-exact
  result on the routed netlist with SS SDF. The December 26 GEMM mismatch
  did not recur (cause still open). klt refused the report
  (exit 1) because 28 nonzero `INTERCONNECT` entries did not annotate in
  `vvp`: 24 onto internal bus bits
  ([klayout-tools#11977](https://github.com/2AMLogic/klayout-tools/issues/11977))
  and 4 from top-level input port bits with fanout
  ([klayout-tools#11990](https://github.com/2AMLogic/klayout-tools/issues/11990)).
  The 689 cycles took at most 3.5 min (at most 0.31 s per cycle on a loaded
  host); the other ten tests did not run. One of 11 passed.
- [klt 0.10.14](../records/20261228T033742Z-74f6d3b2/). The
  conditional-path wrapper of klayout-tools #11246 carries 15,232 of the
  19,543 `COND`-only XOR/XNOR instances; the other 4,311 are still refused
  because their SDF instance name is an escaped identifier with a single
  `/` ([klayout-tools#11653](https://github.com/2AMLogic/klayout-tools/issues/11653)).
  Zero of 11 tests started. klt's own preparation took 107 min 51 s to
  reach that refusal at the pin (98 min 42 s of it in one per-cell lookup,
  [klayout-tools#11654](https://github.com/2AMLogic/klayout-tools/issues/11654));
  the same pass with an indexed lookup takes 8 min 09 s and returns a
  byte-identical refusal.
- [Throughput probe on a folded SDF, klt 0.10.14](../records/20261228T041952Z-dfaf2bc9/).
  Not evidence: the 4,311 refused cells were given a per-member-max
  unconditional `IOPATH` so a simulator could start and the per-cycle cost
  could be measured. The fold cleared klt's gate, then klt's preparation
  stalled after the `COND` drop for 55 min with no artifact and was
  stopped. No simulator started; throughput is still unmeasured.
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
  second test. Icarus reported 24 interconnect errors. On December 26 the
  first test took about 21 min of total wall time for 689 cycles, or 1.8 s
  per cycle. The annotation share is unknown. The original exporter used
  fF for a pF input.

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
true`. Selecting only interconnect would discard all cell delays. In order:

1. **The request passes klt's pre-build gate** since klt 0.10.15
   (klayout-tools#11653): all 19,543 `COND`-only instances are carried.
2. **klt's preparation has to finish in bounded time.** It does not at the
   pin: after the gate (1 min 15 s) the #2363 physical-only pass classifies
   19,631 distinct cell names with one regex scan of every source text each,
   several hours here, with no artifact meanwhile
   ([klayout-tools#11968](https://github.com/2AMLogic/klayout-tools/issues/11968)).
   The December 29 probe's launcher used an indexed lookup. The timed
   steps after the gate, including that pass, took 61 of the 73 s to the shim.
3. **Every `INTERCONNECT` has to annotate, with its delay.** Two separate
   blockers fail in `vvp` 13 with `Could not insert/find intermodpath`, and
   klt's diagnostic gate refuses a report that carries either:
   - 24 nonzero entries onto internal bus bits
     ([klayout-tools#11977](https://github.com/2AMLogic/klayout-tools/issues/11977)).
     Renaming the bus does not help: a plain bus name fails too.
   - 4 nonzero entries from the `wb_sel_i` input port bits, each of which
     fans out to two pins
     ([klayout-tools#11990](https://github.com/2AMLogic/klayout-tools/issues/11990)).

   The fix has to preserve the delays before a result is cited. Refusing
   earlier, or dropping and counting the entries, is not enough.
4. **Icarus's own annotation and simulation throughput have to fit the
   budget.** On December 29, `vvp` spent about 85 min annotating the 49 MB
   SDF before the first clock. The smoke test then took at most 0.31 s per
   cycle. The [RTL suite](../records/20261226T130901Z-0730a2a6/fv.json)
   ran for roughly 2.8 x 10^5 cycles. If the full suite averaged 0.31 s
   per cycle on this host, simulation would take about a day plus one
   annotation. The suite needs a long-running lane and a per-cycle figure
   for a test that keeps the whole array busy.
5. **The GEMM mismatch has no established cause.** It did not recur for
   `mm-smoke` in the 08:27 record, which changed the SDF units, the wire
   delays and klt at once; a controlled comparison would be needed to
   attribute it. The other ten tests have not run on the netlist with these
   changes.
