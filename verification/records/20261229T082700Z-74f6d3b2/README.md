# 2026-12-29 probe record: klt 0.10.15 past the physical-only pass, post-route n8, SS SDF

Append-only record (the `verification/records/` ledger's rules apply). A
tool result against a predictive timing model (ASAP7), labelled `predicted`
where it is a timing figure. Nothing here is a measurement.

**Not evidence for item 7.** This is the [pin's run](../20261229T075234Z-74f6d3b2/)
with one local change, made only to get a simulator started. The process is
not the pin's code, so nothing it reports is the pin's report, and the
manifest does not cite it. Item 7 stays `unmet`.

**Outcome: `test_workload_mm_smoke` passed bit-exactly on the routed
netlist with SS SDF back-annotation, and klt refused the report (exit 1)
because 27 `INTERCONNECT` entries did not annotate.** klt's preparation
took 3 min, `iverilog` 73 s, and `vvp` about 85 min in `$sdf_annotate`
before the first clock; the 689 clock cycles of the test then took at most
about 3.5 min. One of 11 tests ran and passed; the suite was not run.

## What this settles, and what it does not

- **The GEMM mismatch is not reproduced.** The first bit-exact comparison
  (`mm-smoke vs expected_out.hex`, then `vs live golden`) passed: the
  output of the 8 x 8 x 64 GEMM on the routed, annotated netlist equals the
  committed vectors. In the [15:24 attempt](../20261226T152400Z-503d327b/)
  the same test returned -128 for 19 under a 1 ps SDF on 1 ns models with
  zero wire delays. With the converted-unit SDF and routed wire delays the
  mismatch is gone, so it was the units, not a bank clock skew race, as far
  as this one test shows. The other ten tests, including the random ones,
  have not run.
- **Annotation of the conditional paths works.** 19,543 `if` module paths
  in the generated wrappers and 184,273 of 184,297 `INTERCONNECT` entries
  raised no diagnostic; the design ran and produced the right numbers.
- **27 `INTERCONNECT` entries do not annotate** and klt's diagnostic gate
  refuses the report for it ([below](#what-vvp-said)). Until that is fixed
  (in klt or by a route with plain net names) no run on this netlist can be
  cited, however its tests go.
- **Runtime, first figures for a correct-unit run**: about 85 min of
  `vvp` annotation once per run, then at most about 0.3 s per clock cycle
  for this test on a loaded shared host (689 cycles in at most 3.5 min).
  The suite is about 2.8 x 10^5 cycles at the bench's 10 ns clock, so a
  full run is on the order of a day here, not the "days" of the 1.8 s per
  cycle figure, which was this annotation cost divided by the cycles of
  one short test. The per-cycle cost of a test that keeps the whole array
  busy for longer is not yet measured.

## The one local change

[`cell-index-launcher.py`](cell-index-launcher.py) replaces
`_sdf_cell_model_is_physical_only` in the installed pin with a lookup in a
one-pass index of `module` headers and `endmodule` positions per source
text. The chunk a header maps to, the comment stripping, the
timing-capable test and `finditer`'s non-overlapping order are klt's own;
a cell name that is not a plain identifier falls through to klt's
predicate. It is the same idea as the 0.10.14 record's
`locate-index-launcher.py`, for the next quadratic pass
([klayout-tools#11968](https://github.com/2AMLogic/klayout-tools/issues/11968)).
It was cross-checked against klt's predicate before use
([`check-cell-index.py`](../20261229T075234Z-74f6d3b2/check-cell-index.py)):
15,000 random multi-text synthetic cases, 0 mismatches; on this run's
sources, every library cell name (58) and a 24-name sample of the wrappers,
0 mismatches. klt's predicate took 166 s for the 58 and 49 s for the 24;
the indexed one 2.0 s for all 15,290 names tried.

## Stage timing (shared 16-vCPU worker at load 40 to 90, one process)

| Stage | Wall | Note |
|---|---|---|
| uvx resolve + materialise + klt start to snapshot | 11 s | 08:27:00 to 08:27:11 |
| #2897 rename + header normalisation | 36 s | |
| #11246 wrappers (19,543) + retyped netlist + `COND` drop | 59 s | gate passed at 08:28:46, 1 min 46 s after start |
| iopath syntax drops, alias-port drop, **physical-only pass (indexed)**, bus-port drops, shim | 61 s | the pass that stalls the pin for hours: seconds indexed |
| `iverilog` build | 73 s | 08:30:00 to 08:31:13; 384 `sorry`/`warning` lines, all from the SEQ model's own specify block |
| cocotb start to `vvp` running the test | 54 s | `vvp` launched 08:32:07 |
| `vvp` `$sdf_annotate` on `klt_sdf_safe.sdf` (49 MB, 1.08 M lines) | about 85 min | 08:32 to about 09:58; no progress output; the first diagnostic 40 min in |
| **simulation, 689 clock cycles (6895 ns)** | **at most 3.5 min** | test passed at 10:01:31 |
| klt diagnostic gate | exit 1 | `error.json` |
| total, `run.sh` start to exit | 5699 s (95 min) | |

The pin's unmodified preparation, for comparison, wrote nothing for 25 min
after the gate and was stopped; the indexed predicate turns that into
seconds, so the whole of klt's preparation is 3 min 05 s here.

## What `vvp` said, and what klt did with it

- **27 `INTERCONNECT` entries refused**, 51 diagnostic lines: 25 `VPI
  error: Could not insert intermodpath!` and 26 `SDF ERROR: ...: Could not
  find intermodpath!`. Twenty-four of the entries are in
  `klt_sdf_safe.sdf`: nonzero, sink pin wired to a bit-select of an
  escaped-divider-named bus (`\u_rq/_14471_ [2]`), escaped-divider instance
  names on both ends: 17 onto a `D` pin, 3 onto an `A`, 1 onto a `C`
  ([`failing-interconnects.txt`](failing-interconnects.txt)). Three are in
  `klt_sdf_deferred_bus_ports.sdf`: from a bit-selected top-level input
  port (`wb_sel_i[0]`, `[1]`, `[3]`) to an escaped-divider sink. The other
  184,273 `INTERCONNECT` entries raised nothing, including 52,190 with an
  escaped-divider instance name and 12,021 ending on a bit-select of an
  escaped-divider net, so the shape is necessary but not sufficient; the
  further property was not isolated. This is the class of
  [klayout-tools#11372](https://github.com/2AMLogic/klayout-tools/issues/11372)
  (closed as fixed), filed afresh as
  [klayout-tools#11977](https://github.com/2AMLogic/klayout-tools/issues/11977).
- **klt's gate**: `error.json` is klt's stderr envelope with
  `SDF back-annotation ... did not fully apply: 51 diagnostic(s) in the
  icarus transcript` (the 51 lines above), and its
  own accounting: `iopath_cond_expression` 133,643 entries dropped (operator
  `COND` expressions Icarus cannot parse; each has an unconditional twin
  the #9513 gate checked for, which carries the arc) and `timingcheck`
  4,585 dropped (Icarus does not simulate `SETUP`/`HOLD`). Absolute host
  paths in it are replaced by `<checkout>`.
- **`SDF WARNING: ... TIMINGCHECK not supported`**: 4,585 lines, one per
  flop, the same count klt reports. Not an error.
- [`test_icarus.log.txt`](test_icarus.log.txt) is the transcript with the
  same path replacement; [`results_icarus.xml`](results_icarus.xml) and
  [`build_icarus.log`](build_icarus.log) likewise. No `npu_results.json`
  was written: the request sets no `NPU_RESULTS_FILE`, so the pass is the
  transcript's and the XML's (`failures="0"`, `sim_time_stop="6895.0"`).

## Digests, corners, memory (unchanged from the pin's run)

Same netlist, same archived export, same converted 1 ns SDF
(`2cabf6a0…`), same seed and `ARRAY_N`, same request document
(`request.json` here is byte-identical to the 0.10.14 record's, so the
record id is too). Library corner `RVT_SS` (0.63 V / 100 °C), SDF triplet
member `max`. The four banks simulate on the zero-delay behavioural model
(decision 0006); 876 `INTERCONNECT` entries touch bank pins, 864 drivers
were left unannotated by the STA extraction (`read_spef`). The full
disclosure is in the pin record's `record.json`, which this run shares.

## Reproduce

```
uv venv ./klt-venv
uv pip install --python ./klt-venv/bin/python \
  "klayout-tools[functional-verification] @ git+https://github.com/2AMLogic/klayout-tools@1b91a1d15f443eec46f0f42506c2b3ff4dcd9fcf"
KLT="./klt-venv/bin/python verification/records/20261229T082700Z-74f6d3b2/cell-index-launcher.py" \
  TESTCASE=test_workload_mm_smoke SDF_RECORD=layout/records/2026-12-26-spef-sta-postroute-n8 \
  verification/postroute/run.sh
```

Budget 3 min of preparation, 73 s of build and about 85 min of `vvp`
annotation on a loaded shared host before the first clock. Expect exit 1
and stderr equal to `error.json` modulo the path replacement.
