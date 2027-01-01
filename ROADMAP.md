# asap7-npu roadmap

An INT8 multiply-accumulate array ported from
[sky130-npu](https://github.com/2AMLogic/sky130-npu) onto ASAP7, a predictive
7 nm PDK, to find out how `klt` DRC and LVS behave on a large, regular layout:
runtime, peak memory, hierarchy handling, and whether the results stay
trustworthy. The deliverable is T1 on the klayout-tools evidence checklist at
the ratified 8 x 8 size (`ARRAY_N = 8`, 64 MACs), with every DRC and LVS run
recorded as a result in its own right, including runs that do not finish.
Nothing here is fabricated; every figure is a tool result against a predictive
model, and timing is "predicted".

Baseline as of 2026-12-26, `main` @ `31c2756`. Item 5 timing updated
2026-12-29 against the mapped December 28 route from `a7f76fee`.
Items 2 and 3 were re-graded on the FinFET-grid stream on 2027-01-01.

The graded state of record is
[`manifests/asap7-npu.signoff.json`](manifests/asap7-npu.signoff.json), which CI
regenerates and diffs on every PR and push. This file says what comes next and
why; when the two disagree, the report wins. The tracker is #4.

## Where it stands

The spec is ratified at 8 x 8: decision
[0005](spec/decisions/0005-ratify-npu-spec.md), `65d9e28`. Decisions 0001 to
0004 are still proposed ([`spec/README.md`](spec/README.md)). The origin RTL
accepts `ARRAY_N` 4 and 8 only, and the origin deferred 16 and keeps 32 outside
its spec ([`spec/npu.md`](spec/npu.md), Open questions).

T1 checklist as graded by the `klt` pin in
[`.github/workflows/signoff.yml`](.github/workflows/signoff.yml) (`377a3719`,
v0.10.16): 4 met, 1 not applicable, 6 unmet of 11.

| Item | State | Evidence or owner |
|---|---|---|
| 1 Design sources | met | `manifests/attestations/item-1.json`; stamped RTL in `rtl/common/` (pin in `reuse.lock.json`), netlist in `rtl/synth/records/2026-10-27-asap7-n8/`; re-attested in CI (#71) |
| 2 Layout | met | `manifests/attestations/item-2.json`, bound to the [0.00025 µm stream](layout/records/2027-01-01-finfet-grid-from-def-asap7-n8/), a batch-fleet replay of the December 28 DEF. Its masks equal the 0.001 µm stream's on all 31 GDS layer/datatype pairs and it carries all 94 top-level pin names (#175) |
| 3 DRC clean | unmet (`check_failed`) | Flat DRC reported 429,201 violations on the attested 0.00025 µm stream, and 2,369,295 on the 0.001 µm stream before it (#179, #175). [Run and coverage](layout/README.md#drc) |
| 4 LVS clean | unmet | #25; the [flat run](layout/lvs/2026-12-30-finfet-grid/) passed the grid guard and timed out during device extraction. The comparison and power-connectivity verdicts are pending |
| 5 Full corner verification | unmet (`partial_coverage`, passing STA citation missing) | [11 of 11 bit-exact tests](verification/records/20261226T130901Z-0730a2a6/fv.json) pass. The mapped n8 route fails predicted timing at both the [1.0 ns target](layout/records/2026-12-29-mapped-target-sta-postroute-asap7-n8/) and [2.0 ns fallback](layout/records/2026-12-29-mapped-fallback-sta-postroute-asap7-n8/). #81 remains open. |
| 6 Statistical claims | not applicable | `manifests/spec-rows.json`, `manifests/item6-na-statement.json` |
| 7 Post-layout verification | unmet | #82, needs an SS SDF-annotated run of the whole merged suite on the routed netlist. At the `klt` 0.10.16 pin klt accepts an annotated report on the simulation copy with `test_workload_mm_smoke` passing bit-exactly ([record](verification/records/20261230T105323Z-5c08ad68/)); the other ten tests have not run, and the full suite is estimated at about a day |
| 8 Characterization report | unmet | #83, needs items 3, 4, 5 and 7 |
| 9 Testbenches shipped | met | `manifests/attestations/item-9.json`: the [cold start](verification/port/COLD_START.md) of the shipped bit-exact suite at `ARRAY_N` 8 and 4 and its one-bit negative control; bound files re-hashed in CI (#166) |
| 10 Repo hygiene | met | `manifests/attestations/item-10.json` |
| 11 Power delivery | unmet | #26, needs item 4 |

Landed since the previous snapshot (`af4b608`, 2026-11-14):

- **The place-and-route flow and the abstract memory macro LEF** are on `main`
  (`layout/flow/`, `layout/macros/`; #65, PR #66), with macro Liberty views at
  SS/TT/FF and a pre-route multi-corner `klt sta` bring-up
  (`rtl/synth/records/2026-11-21-sta-preroute-n8/`; #80, PR #88).
- **The 8 x 8 route finished.** Of seven batch records in
  [`layout/README.md`](layout/README.md), two finished
  (`2026-12-08-asap7-n8`: 16:08 wall, 9.8 GiB peak; its rerun is byte-identical)
  and five did not and are kept as results. What turned the route was the PDN:
  klt's `asap7sc7p5t` preset in place of hand-written straps.
- **Item 2 is attested** from the first finished record, and item 1 is
  re-attested in CI with the `klt`-version clause removed from its freshness
  check (#54, #71, #51; PRs #110, #111, #113).
- **A LEF/DEF layer map** is committed (`layout/flow/asap7.map`, PR #109), and
  the batch route is pinned to a `klt` that names post-route errors (PR #114)
  and passes the thread count once (PR #115).
- **The stamped verification harness shipped** in PR #18 on 2026-12-25
  (merge `f0fee90`). The n8 baseline passed all 11 tests with the
  simulation-only bank described in proposed decision 0006.
  [Runner record](verification/records/20261225T150604Z-11151c2a/record.json)
  · [Memory seam](spec/decisions/0006-simulation-memory-seam.md)

The [corrected record for the first flat DRC run](layout/tool-scaling/2026-12-30-drc-8x8-flat-3.json)
reports 1,379 s wall time and 10,000,944 KiB peak RSS on the 0.001 µm stream.
The [flat DRC run on the 0.00025 µm stream](layout/tool-scaling/2027-01-01-drc-8x8-flat-1.json)
reports 1,129 s and 8,207,492 KiB.
The first [flat LVS scaling record](layout/tool-scaling/2026-12-30-lvs-8x8-flat-03.json)
records a 3,600 s timeout and 4,566,704 KiB peak RSS on the dispatch worker.
The first ERC run is pending.

**The limits of the committed stream.** The attested GDS is written with the
layer map (`layer_map.resolution: exact`), carries the DEF's top-level pin
names, and klt's `via_pad_trim` ran on it (`trimmed`, 1,144 s on the batch
fleet, after [klayout-tools#11779](https://github.com/2AMLogic/klayout-tools/issues/11779)).
What the trim left is counted, not cleared: its `tip_check` reports 8,904
tip-rule hits (7,869 on via landing geometry) and `m4_grid_repair` reports
`violations` with 44,777 targets left. The 0.00025 µm grid is applied at
writeout, so the stream keeps the merge's 1 nm rounding of the library's gate
shapes ([klayout-tools#12174](https://github.com/2AMLogic/klayout-tools/issues/12174),
fixed after the batch pin). A dispatch-worker replay and the fleet replay
wrote this stream byte for byte. See the
[record](layout/records/2027-01-01-finfet-grid-from-def-asap7-n8/README.md).

## Now

1. **Item 3, DRC on the via-trimmed stream** (#179). Attribute the 15 rules
   with violations in #24's flat report. Item 2 cites the FinFET-grid replay
   of the mapped December 28 DEF. The replay used klt `6d58cf55`, preserved
   the via-trim bound from #105 and finished in 1,798.26 s at 3,418,212 KiB
   peak RSS on the batch fleet. A fresh route at that pin has not been
   run; the replay carries the December 28 DEF and netlist.

## Next

- **Item 3, hierarchical DRC** (#179). Decide whether to adopt the upstream
  hierarchy-capable deck and writer in a new decision record. After adoption,
  record a flat and a hierarchical run on the same attested stream, including
  the actual execution mode, coverage, wall time and peak RSS. For a run that
  stops early, publish its diagnostic record with the filed gap issue.
  [Upstream hierarchy support](https://github.com/2AMLogic/klayout-tools/pull/12149)
- **Item 4, LVS** (#25, `loom:important`) on the same stream. Done when
  `klt lvs` against the post-route netlist, with `power_connectivity`, is
  recorded the same way. Together with item 3 this answers the spec's open
  question on whether the abstract memory views pass DRC and LVS as black
  boxes.

## Later

- **Item 11, power delivery** (#26) after item 4: `klt erc` supply evidence on
  the routed block, cited with the P&R `power` block and item 4's
  `power_connectivity`.
- **Item 5, corner verification** (#81). On the mapped route the 2.0 ns
  fallback has predicted SS setup slack of −1.151 ns from the controller
  to the requantizer. TT also misses setup (−0.079 ns). Provisional FF
  misses hold (−0.00365 ns) from Wishbone select bit 0 to a host register.
  The checks include the bank placeholder Liberty arcs, a propagated clock
  and 0 ns I/O delays.
  [Fallback evidence](layout/records/2026-12-29-mapped-fallback-sta-postroute-asap7-n8/)
- **Item 7, post-layout verification** (#82). Run the suite with SS SDF
  annotation on the post-route netlist.
- **Item 8, characterization report** (#83). Write a verdict for each spec row
  from its cited evidence. Report predicted Fmax, area and power for each
  corner. List the report and its evidence in the item 8 inventory, then run
  `klt signoff --attest 8 --inventory manifests/inventories/item-8.json` to
  generate the attestation.
- **A larger array.** Question first: does the origin implement and ratify a
  legal `ARRAY_N` above 8? Until it does, forking `npu_banks.v` here is
  rejected (decision 0004). When it does: re-stamp, re-synthesize, re-run the
  flow at that size, and add a row to the tool-scaling sweep by a new
  decision record.

## Blocked and waiting

- **#81 needs a route that closes timing.** The mapped DEF has complete
  SPEF annotation at SS, TT and FF. The prepared 8 x 8 netlist now passes
  the batch pin's open-input check for a fresh route (#172).
  [Annotation record](layout/records/2026-12-29-mapped-target-sta-postroute-asap7-n8/)
  · [Netlist preflight](layout/records/2026-12-30-prep-netlist-asap7-n8/)

## Not planned

- Fabrication, a shuttle, silicon measurement, or any tier above T1: the
  report grades those `tier_not_supported`, and ASAP7 is not manufacturable.
- An SRAM bitcell or compiler; memory stays an abstract macro view
  (decision 0002).
- A new architecture, or a local edit to a stamped file.
- Array sizes 16 x 16, 32 x 32 or 64 x 64 as targets; `spec/npu.md` sets none.

## Open direction questions

1. `spec/npu.md` asks at what array size a flat DRC run stops finishing.
   The origin implements 4 x 4 and 8 x 8. Its largest size, 8 x 8, is the
   only one ratified for this port. Is the canary complete at T1 on 8 x 8,
   or does it stay open until the origin offers a larger size?
2. Are decisions 0001 to 0004 to be ratified, and by which path? They are
   still `proposed`, 0005 does not cover them, and 0003 and 0002 are what
   items 3 and 4 rest on.
