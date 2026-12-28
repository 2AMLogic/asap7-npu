# 2026-12-28 `klt functional-verification` record, post-route n8, SS SDF, klt 0.10.14

Append-only record (the `verification/records/` ledger's rules apply). A
tool result against a predictive timing model (ASAP7), labelled `predicted`
where it is a timing figure. Nothing here is a measurement.

**Outcome: refused before the build, exit 1. Zero of 11 tests started.**
Item 7 stays `unmet`. The probe was `TESTCASE=test_workload_mm_smoke`
(`testbench.testcase` in `request.json`); the refusal is per request, so the
suite would have stopped at the same place.

## What changed from the 0.10.12 attempts

The workflow pin moved to klt 0.10.14 (`06e558f0`), the first release with
the conditional-path wrapper of klayout-tools #11246 (PR #11469). The same
archived inputs as the [17:38 attempt](../20261226T173812Z-1c9ac69f/) (same
netlist, same SS export, same converted ns SDF, `2cabf6a0…`) now get this
far:

| | klt 0.10.12 (`90e4f507`) | klt 0.10.14 (`06e558f0`) |
|---|---|---|
| XOR/XNOR instances with only `COND` delays on `A`/`B` → `Y` | 19,543, all refused | 15,232 carried by a generated wrapper, 4,311 refused |
| twinless `iopath_cond_expression` entries | 39,086 | 8,622 |
| wrapper modules written (`klt_sdf_cond_wrappers.v`) | none | 15,232: 9,664 `XNOR2xp5`, 5,568 `XOR2xp5` |
| result | exit 1 before the build | exit 1 before the build |

The pin carries the formerly refused paths: each wrapper re-declares the
cell's ports around one unmodified inner instance of the PDK model and
holds one `if` module path per `COND` entry with that entry's delays
(`timeunit 1ns; timeprecision 1fs`, so a carried delay is the SDF's value).
`error.json` is klt's stderr envelope, verbatim.

## Why 4,311 instances are still refused

The post-route netlist spells every flattened leaf instance as an escaped
identifier. Two shapes:

- `\u_array/g_row[0].g_col[0].u_pe/_0849_ ` (`u_array\/g_row\[0\]\.…` in
  the SDF). The escaped `.` is a name Icarus cannot resolve, so the #2897
  rename pass makes it a plain identifier, and the #11246 wrapper then
  carries it. 15,232 XOR/XNOR instances.
- `\u_rq/_28870_ ` (`u_rq\/_28870_` in the SDF). Its only special character
  is an escaped `/`, which Icarus resolves under the file's `(DIVIDER .)`,
  so #2897 rightly leaves it alone. The #11246 pass requires a plain
  identifier (`_check_cell`) and refuses it:
  `its INSTANCE 'u_rq\\/_28870_' is not a plain identifier`.

`error.sdf.cond_wrapper_uncovered` lists all 4,311 by instance and reason:
`u_rq\/` 4,132, `u_ctrl\/` 149, `u_banks\/` 25, `u_host\/` 5 (3,019
`XNOR2xp5`, 1,288 `XOR2xp5`, 4 `XNOR2x2`). Every one has the same reason.
Because an uncovered arc would simulate at zero delay in a run reported as
annotated, klt refuses the whole request (#9513). Filed generically with a
synthetic reproduction as
[klayout-tools#11653](https://github.com/2AMLogic/klayout-tools/issues/11653);
the fix belongs in the tool, not in this SDF.

## Preparation time, measured separately from simulation

No simulator started, so **simulation throughput was not re-measured** and
the earlier 1.8 s per cycle figure ([15:24 attempt](../20261226T152400Z-503d327b/),
1 ps SDF on 1 ns models, all-zero wire delays) still stands unverified for a
correct-unit run. What was measured is klt's own SDF preparation, on a
shared 16-vCPU worker, one process per run:

| Stage | Pin, unmodified | Pin + indexed `_locate` |
|---|---|---|
| #2897 rename + header normalisation | 32 s | 28 s |
| `COND` cells found, per-cell plan + `_locate`, wrapper file written | 98 min 42 s | 2 min 15 s |
| retyped netlist copy + annotation SDF | 7 min 53 s | 5 min 20 s |
| total to the refusal | 6471 s (107 min 51 s) | 8 min 09 s |

The second column ran the same installed pin through
`locate-index-launcher.py`, which replaces one function's lookup with a
one-pass index (it falls back to klt's own `_locate` whenever the index
does not settle a cell, so the result is the same refusal; the two runs'
`error.json`: byte-identical). The gap is
klt#11654: `_locate` rescans the whole 17 MB scope once per cell (~0.4 s ×
15,232), and `_rewrite_source` splices the full netlist text once per edit.
A one-pass index of the same positions takes 0.8 s. That run's timing is a
measurement aid, not the pin's report; the unmodified pin's run is the
record this directory is named for.

## Digests (verified by `run.sh`/`materialize.py` before klt ran)

| Input | SHA-256 |
|---|---|
| post-route netlist `layout/records/2026-12-08-asap7-n8/npu_top_postroute.v` | `a7ed2b69b8acb5197361731cad4d5522187c1921c87dc43aa925f943a2711d5e` |
| archived export `npu_top_RVT_SS.sdf.gz` (`layout/records/2026-12-26-spef-sta-postroute-n8/`) | `a40ea5edabc6cd77215d706479768c3feec9ad1836f009b8fd60d6e9ceea9eb4` |
| decompressed 1 ps export | `def5513c8fb2b10ed6644419ee64d08381ad4e606ab9e12c66426ee88d2de871` |
| converted 1 ns simulation copy (`simulation.ns.sdf`) | `2cabf6a0a5b2fa72a060ea964d97ef8dd6c3aed7b85016748420a159424887fd` |

Each matches the export record's `run.json` or the previous attempt's
record. The simulation copy is the export with `TIMESCALE 1ps` → `1ns` and
every delay and timing-check limit divided by 1,000, unrounded
(`verification/postroute/materialize.py`).

## Corners, memory and annotation coverage (disclosed, unchanged)

- **Library corner** `RVT_SS` (`asap7sc7p5t_28_RVT_SS`, 0.63 V / 100 °C);
  **SDF triplet member** `max` (`options.sdf.corner`, `iverilog -T max`).
  Recorded separately; all three members come from the same SS library.
- **Memory treatment**: the four `npu_sram_bank` instances simulate on
  `rtl/pdk/asap7-sim/npu_sram_bank.v` (decision 0006): synchronous, read
  data one clock after the address, zero delay, no `specify` block. The
  SDF has no `IOPATH` for a bank (no Liberty view in the December 8 route)
  and 876 `INTERCONNECT` entries on bank pins, all nonzero in this export,
  including the four clock pins.
- **Extraction coverage**: the archived `read_spef` left 864 drivers
  unannotated and no driver partially annotated
  (`layout/records/2026-12-26-spef-sta-postroute-n8/run.json`,
  `annotation`). That is the STA extraction's coverage, not a simulator's;
  no simulator ran here to add to it.
- **Dropped constructs in simulation**: none to report; no simulator ran.
  klt's own pre-build accounting is in `error.json`
  (`iopath_cond_expression` 8,622 and `iopath_cond_unsupported` 8,622,
  both the 4,311 refused instances' two arcs).

## Reproduce

```
uvx --from "klayout-tools[functional-verification] @ git+https://github.com/2AMLogic/klayout-tools@06e558f074904665748c3c4c62f544a0a5dba083" \
  klt --version
TESTCASE=test_workload_mm_smoke SDF_RECORD=layout/records/2026-12-26-spef-sta-postroute-n8 \
  verification/postroute/run.sh
```

`run.sh` reads the pin from `.github/workflows/signoff.yml` and checks the
netlist, archive and decompressed stream against the export record before
invoking klt. Expect exit 1 and stderr equal to `error.json`. Budget
6471 s (107 min 51 s) for the preparation at this pin (klt#11654). `request.json` here
is the submitted request with paths relative to this directory; its SDF
is regenerated by the run and checked against the digest above.
