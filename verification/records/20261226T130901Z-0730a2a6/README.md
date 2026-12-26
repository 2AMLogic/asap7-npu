# 2026-12-26 `klt functional-verification` record, `ARRAY_N = 8`

Append-only record (the `verification/records/` ledger's naming and rules
apply). A tool result: cocotb + Icarus simulation, labelled `simulated`.

**Outcome: `status: "pass"`, 11 of 11 tests passed, 0 failed, 0 skipped.**
`fv.json` is `klt functional-verification`'s own report (verbatim), with a
named result for every test:

| # | Test | Result | Sim time (ns) |
|---|---|---|---|
| 1 | `test_workload_mm_smoke` | passed | 6895 |
| 2 | `test_workload_mm_fc` | passed | 960705 |
| 3 | `test_workload_conv_3x3_a` | passed | 1061825 |
| 4 | `test_workload_conv_3x3_edge` | passed | 347435 |
| 5 | `test_requant_edges` | passed | 34525 |
| 6 | `test_k_extremes` | passed | 149285 |
| 7 | `test_back_to_back` | passed | 4805 |
| 8 | `test_reset_mid_run` | passed | 12555 |
| 9 | `test_errors_write_nothing` | passed | 177185 |
| 10 | `test_constrained_random` | passed | 58045 |
| 11 | `test_bank_window_does_not_alias_bias` | passed | 825 |

## What ran

The same RTL, the same simulation bank view and the same complete suite the
`verification` workflow runs (`NPU_RTL_DIR=rtl/common`,
`NPU_PDK_DIR=rtl/pdk/asap7-sim`, `test_bitexact`, `ARRAY_N=8`): the seven
stamped PDK-independent files, the simulation-only behavioural bank view of
decision 0006 (`rtl/pdk/asap7-sim/npu_sram_bank.v`), and the 11-test module.
`fv.json` names each source with its sha256 (`environment.sources[]`); the
seven stamped files carry the hashes item 1's inventory attests.

`klt` drove cocotb's `Runner` itself (`engine: "icarus"`) and derived every
count from cocotb's `results.xml` (`results_icarus.xml` here, the sha256 of
which the report records). `klt` 0.10.12 (`90e4f507`), cocotb 2.1.0, Icarus
Verilog 13.0 (stable) (`v13_0`), seed 1041897654: the seed of the runner
baseline `20261225T150604Z-11151c2a`, pinned so the random test replays.
With it the workload results the bench hands back (`npu_results.json`) are
identical to that baseline's (`record.json`: `baseline_same_results`).

The CI workflow pins cocotb 2.0.1; `klt` 0.10.12's own extra pins 2.1.0.
Same RTL, same bench, same simulator; a different harness version is the one
difference from the workflow's run.

## Reproduce

From a clean checkout, with Icarus 13.0 on `PATH`:

```
uvx --from "klayout-tools[functional-verification] @ git+https://github.com/2AMLogic/klayout-tools@90e4f507240470a13a6659009ea7a649153c6a65" \
  klt functional-verification verification/records/20261226T130901Z-0730a2a6/fv-request.json \
  --base-dir . --format json > fv.json
```

`--base-dir .` resolves the request's relative paths against the repository
root, the way the archived copy was run; the committed request stays
byte-identical to the one that produced `fv.json`. Check the record instead
of re-running it (needs no simulator):

```
klt functional-verification verification/records/20261226T130901Z-0730a2a6/fv-request.json \
  --base-dir . --check verification/records/20261226T130901Z-0730a2a6/fv.json
```

`record.json` carries the tool versions, the seed, the test names, the
report's and the request's sha256, the RTL digest
(`provenance.input.content_hash`, the value `manifests/asap7-npu.json` pins
for T1 item 5), and the comparison with the runner baseline.
`test_icarus.log.txt` is the cocotb console transcript the report's
`environment.test_log` names (kept with a `.txt` suffix so it is not caught
by the `*.log` ignore).

This record is the functional half of T1 item 5 (issue #81). It is not item
9's attestation and not item 7's: the run is zero-delay RTL, `environment.sdf`
is `null`.
