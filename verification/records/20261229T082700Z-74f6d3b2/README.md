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
because 28 nonzero `INTERCONNECT` entries did not annotate.** The shim
appeared 179 s after launch. `iverilog` took 73 s to build the design and
`vvp` spent about 85 min in `$sdf_annotate` before the first clock. The
689 clock cycles of the test then took at most 3.5 min. One of 11 tests
ran and passed.

## What this settles, and what it does not

- **The GEMM mismatch did not recur; its cause stays open.** The first
  bit-exact comparison (`mm-smoke vs expected_out.hex`, then `vs live
  golden`) passed: the output of the 8 x 8 x 64 GEMM on the routed,
  annotated netlist equals the committed vectors. In the
  [15:24 attempt](../20261226T152400Z-503d327b/) the same test returned
  -128 for 19. This run differs from that one in three ways at once: the
  SDF units (1 ns conversion instead of 1 ps on 1 ns models), the wire
  delays (routed instead of zero) and the klt version (with the
  conditional-path wrappers). It does not show which of these removed the
  mismatch; attributing it to the units, or ruling out a bank clock skew
  race, would need a controlled comparison. The other ten tests, including
  the random ones, have not run.
- **The conditional paths were built, not checked for timing.**
  `klt_sdf_cond_wrappers.v` holds 19,543 wrapper modules with four `if`
  `specify` paths each, 78,172 paths, with the SDF delays written into the
  Verilog as literals (`$sdf_annotate` does not set them). `iverilog` built
  the file and the smoke test computed the right output with it. That does
  not check that each condition selects its path or that the delays act as
  written.
- **Most `INTERCONNECT` entries raised no diagnostic**: 184,520 of the
  184,548 in the two annotate files (184,273 of 184,297 in
  `klt_sdf_safe.sdf`, 247 of 251 in `klt_sdf_deferred_bus_ports.sdf`).
  Raising none is not a check of the applied delay.
- **28 nonzero `INTERCONNECT` entries do not annotate** and klt's
  diagnostic gate refuses the report for them ([below](#what-vvp-said)).
  They are two separate blockers: 24 onto internal bus bits and 4 from
  top-level input port bits with fanout. No run on this netlist can be
  cited, however its tests go, until a fix annotates them with their
  delays preserved.
- **Runtime on December 29.** After about 85 min of `vvp` annotation, the
  smoke test took at most 210 s for 689 cycles, an upper bound of 0.31 s
  per cycle on this shared host. The [RTL suite](../20261226T130901Z-0730a2a6/fv.json)
  ran for about 2.8 x 10^5 cycles at the 10 ns bench clock. If the full
  suite averaged 0.31 s per cycle here, simulation would take about a day
  plus one annotation. The cost per cycle of a longer, array-intensive
  test is still unknown.
- **Runtime on [December 26](../20261226T152400Z-503d327b/record.json).**
  The earlier 1.8 s per cycle came from about 21 min of total wall time
  for 689 cycles. The share spent on annotation in that run is unknown.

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
It was cross-checked against klt's predicate before use, on synthetic cases
and on 58 library cell names and 24 wrapper names matched by a regex over the
netlist, with 0 mismatches. That check missed 30 of the 88 library cell names
and every escaped-instance wrapper, and ignored its multi-text result in the
exit status. The corrected
[`check-cell-index.py`](../20261229T075234Z-74f6d3b2/check-cell-index.py) was
run after the probe on regenerated sources
([log](../20261229T075234Z-74f6d3b2/check-cell-index.log.txt)): 15,000 seeded
random multi-text cases, all 88 library cell names and a 24-name sample of
the 19,543 wrapper names from klt's parsed inventory, 0 mismatches. klt's
predicate took 51 s for the 88 and 11 s for the 24; the indexed one 1.1 s for
all 19,631 names.

## Stage timing (shared 16-vCPU worker at load 40 to 90, one process)

| Stage | Wall | Note |
|---|---|---|
| uvx resolve + materialise + klt start to snapshot | 11 s | 08:27:00 to 08:27:11 |
| #2897 rename + header normalisation | 36 s | |
| #11246 wrappers (19,543) + retyped netlist + `COND` drop | 59 s | gate passed at 08:28:46, 1 min 46 s after start |
| iopath syntax drops, alias-port drop, **physical-only pass (indexed)**, bus-port drops, shim | 61 s | timed steps within the 73 s from the gate to the shim |
| `iverilog` build | 73 s | 08:30:00 to 08:31:13; 384 `sorry`/`warning` lines, all from the SEQ model's own specify block |
| cocotb start to `vvp` running the test | 54 s | `vvp` launched 08:32:07 |
| `vvp` `$sdf_annotate` on `klt_sdf_safe.sdf` (49 MB, 1.08 M lines) | about 85 min | 08:32 to about 09:58; no progress output; the first diagnostic 40 min in |
| **simulation, 689 clock cycles (6895 ns)** | **at most 3.5 min** | test passed at 10:01:31 |
| klt diagnostic gate | exit 1 | `error.json` |
| total, `run.sh` start to exit | 5699 s (95 min) | |

The interval from `run.sh` at 08:27:00 to the shim at 08:29:59 was 179 s,
including launch and materialisation. The gate passed at 08:28:46. The
timed steps after it account for 61 of the remaining 73 s. The other 12 s
have no stage attribution. The build started one second after the shim.

## What `vvp` said, and what klt did with it

- **28 distinct `INTERCONNECT` entries refused**, all with nonzero delays.
  The transcript holds 28 `VPI error: Could not insert intermodpath!` and
  28 `SDF ERROR: ...: Could not find intermodpath!` messages, partly
  interleaved mid-line (the one for `wb_sel_i[2]` is split); klt's own
  diagnostic count is 51. `vvp` numbers the lines of the second annotate
  file on from the first (1,082,213 lines), so transcript line 1,082,434 is
  line 221 of that file.
  - **Internal bus bits, 24 entries** in `klt_sdf_safe.sdf`: both pins are
    instance pins wired to a bit-select of a bus (`\u_rq/_14471_ [2]`):
    20 onto a `D` pin, 3 onto an `A`, 1 onto a `C`
    ([`failing-interconnects.txt`](failing-interconnects.txt)). Of the
    12,240 entries with sinks wired to bits of escaped-divider nets, these
    24 raised diagnostics and 12,216 raised none. The
    [upstream reproduction](https://github.com/2AMLogic/klayout-tools/issues/11977)
    fails the same way with a plain bus name. This is the class of
    [klayout-tools#11372](https://github.com/2AMLogic/klayout-tools/issues/11372)
    (closed as fixed for zero delays), filed afresh as
    [klayout-tools#11977](https://github.com/2AMLogic/klayout-tools/issues/11977).
  - **Top-level input port fanout, 4 entries** in
    `klt_sdf_deferred_bus_ports.sdf`: `wb_sel_i[0]` to `[3]`, each bit
    feeding two pins; the entry to the `u_host` gate's `B` pin fails and the
    one to the hold buffer's `A` pin raises nothing. #11977 does not cover
    port bits; filed as
    [klayout-tools#11990](https://github.com/2AMLogic/klayout-tools/issues/11990).

  Dropping or merely counting these entries would discard routed delay, so
  neither is a fix.

  [`count-interconnect.py`](count-interconnect.py) counts entries by file.
  "None" means no diagnostic. The sink count includes 12,021 scalar pins
  and 219 vector bank-port bits. The script checks each element of a
  concatenation, so five address bits wired to scalar nets fall outside
  this count. For example, safe-file line 137460 ends at
  `u_banks\/g_bank_0_u_bank.r_addr[7]`, wired to `\u_banks/g_bank[0].r_addr [7]`.

  | entries | `klt_sdf_safe.sdf` | none | `klt_sdf_deferred_bus_ports.sdf` | none | both, none |
  |---|---|---|---|---|---|
  | all | 184,297 | 184,273 | 251 | 247 | 184,520 |
  | escaped divider at either end | 52,190 | 52,166 | 249 | 245 | 52,411 |
  | sink on a bit of an escaped-divider net | 12,240 | 12,216 | 0 | 0 | 12,216 |

- **klt's gate**: `error.json` is klt's stderr envelope with
  `SDF back-annotation ... did not fully apply: 51 diagnostic(s) in the
  icarus transcript`, and its own accounting: `iopath_cond_expression` 133,643 entries dropped (operator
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

The probe took about 3 min from launch to the shim, 73 s to build and
about 85 min in `vvp` annotation on a loaded shared host. Expect exit 1
and stderr equal to `error.json` modulo the path replacement. To repeat
the counts, pass the run's `.klt/functional-verification/` directory to
`python3 -I count-interconnect.py`.
