# 2026-12-29 `klt functional-verification` record, post-route n8, SS SDF, klt 0.10.15

Append-only record (the `verification/records/` ledger's rules apply). A
tool result against a predictive timing model (ASAP7), labelled `predicted`
where it is a timing figure. Nothing here is a measurement.

**Outcome: passed klt's pre-build gate, then stopped by hand after 26 min
37 s in klt's own preparation. Zero of 11 tests started.** Item 7 stays
`unmet`. The probe was `TESTCASE=test_workload_mm_smoke`
(`testbench.testcase` in `request.json`); the stall is per request, so the
suite would have stopped at the same place.

## What changed from the 0.10.14 attempt

The workflow pin moved to klt 0.10.15 (`1b91a1d1`), the first release with
klayout-tools #11653 (escaped-divider instance names carried by the
conditional-path wrapper, PR #11691) and #11654 (the wrapper pass's per-cell
lookup indexed, PR #11682). The same archived inputs as the
[0.10.14 attempt](../20261228T033742Z-74f6d3b2/) (same netlist, same SS
export, same converted ns SDF, `2cabf6a0…`) now get this far:

| | klt 0.10.14 (`06e558f0`) | klt 0.10.15 (`1b91a1d1`) |
|---|---|---|
| `COND`-only XOR/XNOR instances | 19,543: 15,232 carried, 4,311 refused | 19,543 carried, 0 refused |
| wrapper modules written (`klt_sdf_cond_wrappers.v`) | 15,232 | 19,543 (u_pe 15,232, u_rq 4,132, u_ctrl 149, u_banks 25, u_host 5) |
| #9513 gate | refused before the build, exit 1 | **passed**; `klt_sdf_cond_expression_dropped.sdf` written |
| preparation to the gate | 107 min 51 s unmodified, 8 min 09 s indexed | **1 min 15 s** unmodified |
| after the gate | not reached | no artifact for 25 min; stopped (below) |

So both fixes do what they claim against this design. #11654 is confirmed:
the pass that took 98 min 42 s unmodified at 0.10.14 took 24 s here, with
no launcher.

## The stall after the gate

The last artifact is `klt_sdf_cond_expression_dropped.sdf` at 07:53:49Z.
For the next 25 min 22 s the process ran at 50 to 90 % of a core with a flat
392 MB RSS and wrote nothing; it was sent SIGTERM at 08:19:11Z (exit 143,
1597 s wall, 792 s CPU). There is no `error.json`: klt never exited by
itself.

An instrumented replay of the pin's own `prepare_sdf_annotation` on this
run's inputs ([`stall-replay.txt`](stall-replay.txt),
[`profile-postcond.py`](profile-postcond.py)) puts the time in one place:
the #2363 physical-only pass, `_collect_sdf_physical_only_instances`. It
classifies each distinct cell name of the parsed top module with
`_sdf_cell_model_is_physical_only`, which runs
`re.finditer(r"\bmodule\s+<cell>\b.*?\bendmodule\b", text, re.DOTALL)` over
every source text. The leading `\b` keeps `re` from skipping with a literal
prefix, so a call that finds nothing is a per-position scan: 0.37 s on the
18 MB netlist and 0.73 s on the 17 MB wrappers file here (0.03 s for the
same pattern without the leading `\b`).

Before #11246 that loop ran once per library cell (88 here). The wrapper
pass makes every wrapped instance its own module name, so the retyped
netlist has 19,631 distinct cell names, and it adds the 17 MB wrappers file
to the texts scanned: 19,543 × 36 MB ≈ 700 GB of regex scanning, several
hours on this host. The six stack dumps in `stall-replay.txt`, one per
minute, are all inside that pass (the first in its netlist parse, the rest
in the predicate). This is the stall the
[folded-SDF probe](../20261228T041952Z-dfaf2bc9/) saw for 55 min at 0.10.14
without an explanation.

Microbenchmark ([`bench-physical-only.py`](bench-physical-only.py),
synthetic, the pin's function called directly, shared worker at load about
60). The time is the collector call alone, including its own read and parse
of the sources:

| wrapper modules | ordinary instances | top size | `_collect_sdf_physical_only_instances` |
|---|---|---|---|
| 100 | 20k | 0.9 MB | 2.4 s |
| 200 | 20k | 0.9 MB | 4.1 s |
| 400 | 20k | 0.9 MB | 11.7 s |
| 100 | 80k | 3.7 MB | 12.2 s |

It grows with the wrapper count at fixed instance count and with the source
size at fixed wrapper count, consistent with the product (single timings on a
loaded host, not a fit).
Filed generically as
[klayout-tools#11968](https://github.com/2AMLogic/klayout-tools/issues/11968).
The fix belongs in the tool, not in this SDF.

## Digests (verified by `run.sh`/`materialize.py` before klt ran)

| Input | SHA-256 |
|---|---|
| post-route netlist `layout/records/2026-12-08-asap7-n8/npu_top_postroute.v` | `a7ed2b69b8acb5197361731cad4d5522187c1921c87dc43aa925f943a2711d5e` |
| archived export `npu_top_RVT_SS.sdf.gz` (`layout/records/2026-12-26-spef-sta-postroute-n8/`) | `a40ea5edabc6cd77215d706479768c3feec9ad1836f009b8fd60d6e9ceea9eb4` |
| decompressed 1 ps export | `def5513c8fb2b10ed6644419ee64d08381ad4e606ab9e12c66426ee88d2de871` |
| converted 1 ns simulation copy (`simulation.ns.sdf`) | `2cabf6a0a5b2fa72a060ea964d97ef8dd6c3aed7b85016748420a159424887fd` |

Unchanged from the 0.10.14 record; the request is the same document
(`request.json` here is byte-identical to it, so the record id is too).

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
  `annotation`). That is the STA extraction's coverage; no simulator ran
  in this attempt to add to it.
- **Dropped constructs**: none to report from a simulator; none ran. The
  #9513 gate passed with no `cond_wrapper_uncovered` entry.

## Reproduce

```
uvx --from "klayout-tools[functional-verification] @ git+https://github.com/2AMLogic/klayout-tools@1b91a1d15f443eec46f0f42506c2b3ff4dcd9fcf" \
  klt --version
TESTCASE=test_workload_mm_smoke SDF_RECORD=layout/records/2026-12-26-spef-sta-postroute-n8 \
  verification/postroute/run.sh
```

`run.sh` reads the pin from `.github/workflows/signoff.yml` and checks the
netlist, archive and decompressed stream against the export record before
invoking klt. Expect `klt_sdf_cond_expression_dropped.sdf` about 75 s after
klt starts (longer under load) and nothing after it for hours. To see
where, run `profile-postcond.py` beside the run directory as its header
says; it replays the post-gate steps from the run's own artifacts into a
directory of its own and dumps the stack every 60 s.
