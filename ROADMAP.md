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
2026-12-28 against the December 8 route on `e6f8829`.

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
[`.github/workflows/signoff.yml`](.github/workflows/signoff.yml) (`06e558f0`,
v0.10.14): 4 met, 1 not applicable, 6 unmet of 11.

| Item | State | Evidence or owner |
|---|---|---|
| 1 Design sources | met | `manifests/attestations/item-1.json`; stamped RTL in `rtl/common/` (pin in `reuse.lock.json`), netlist in `rtl/synth/records/2026-10-27-asap7-n8/`; re-attested in CI (#71) |
| 2 Layout | met | `manifests/attestations/item-2.json`, bound to `layout/records/2026-12-29-nosampler-from-def-asap7-n8/npu_top.gds.gz`: the mapped December 28 route replayed through the DEF-to-GDS merge with klt's via-pad trim run, its pin names on the map's text layers (#105) |
| 3 DRC clean | unmet | #24; the via-trimmed stream is committed, `tip_check` leaves 8,904 hits and `m4_grid_repair` 44,777 targets (#105) |
| 4 LVS clean | unmet | #25; the attested stream carries the DEF's 94 top-level pin names on 40/251, 50/251 and 60/251 (#163) |
| 5 Full corner verification | unmet (`partial_coverage`, passing STA citation missing) | [11 of 11 bit-exact tests](verification/records/20261226T130901Z-0730a2a6/fv.json) pass. The routed n8 design fails predicted timing at both the [1.0 ns target](layout/records/2026-12-28-target-sta-postroute-asap7-n8/) and [2.0 ns fallback](layout/records/2026-12-28-fallback-sta-postroute-asap7-n8/). #81 remains open. |
| 6 Statistical claims | not applicable | `manifests/spec-rows.json`, `manifests/item6-na-statement.json` |
| 7 Post-layout verification | unmet | #82, needs an SS SDF-annotated run of the merged suite on the routed netlist. At the `klt` 0.10.14 pin the request is still refused before the build: 15,232 of 19,543 `COND`-only XOR/XNOR instances are carried by wrappers, 4,311 are not ([klayout-tools#11653](https://github.com/2AMLogic/klayout-tools/issues/11653)); klt's own preparation took 108 min to reach that refusal ([klayout-tools#11654](https://github.com/2AMLogic/klayout-tools/issues/11654)); no simulator has started on a correct-unit SDF ([record](verification/records/20261228T033742Z-74f6d3b2/)) |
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

The first DRC, LVS and ERC runs are still pending. The proposed
[tool-scaling record format](spec/tool-scaling-record.md) has no record yet.

**The limits of the committed stream.** The attested GDS is written with the
layer map (`layer_map.resolution: exact`), carries the DEF's top-level pin
names, and klt's `via_pad_trim` ran on it (`trimmed`, 1,115 s on 782,073 via
placements, after [klayout-tools#11779](https://github.com/2AMLogic/klayout-tools/issues/11779)).
What the trim left is counted, not cleared: its `tip_check` reports 8,904
tip-rule hits (7,869 on via landing geometry) and `m4_grid_repair` reports
`violations` with 44,777 targets left. No second run has reproduced this
stream byte for byte. See the
[record](layout/records/2026-12-29-nosampler-from-def-asap7-n8/README.md).

## Now

1. **Item 3, DRC on the via-trimmed stream** (#24, `loom:important`), next
   below. #105 is done: the mapped December 28 route's DEF is replayed with
   klt's via-pad trim (`2026-12-29-nosampler-from-def-asap7-n8`: 29:20 wall,
   3.3 GiB peak, sampler off) and item 2 cites that stream. A fresh route at
   the new pin (`batch-requirements.txt` now `6d58cf55`) has not been run; the
   replay carries the December 28 DEF and netlist.

## Next

- **Item 3, DRC** (#24, `loom:important`) on #105's mapped stream. Done when
  flat and hierarchical `klt drc` runs each have a record in
  `layout/tool-scaling/` (a did-not-finish is a valid record, with a gap
  issue filed at klayout-tools), the coverage fields and the memory macros'
  black-box treatment are disclosed, and item 3 is graded from them. This is
  the measurement the repo exists to make.
- **Item 4, LVS** (#25, `loom:important`) on the same stream. Done when
  `klt lvs` against the post-route netlist, with `power_connectivity`, is
  recorded the same way. Together with item 3 this answers the spec's open
  question on whether the abstract memory views pass DRC and LVS as black
  boxes.

## Later

- **Item 11, power delivery** (#26) after item 4: `klt erc` supply evidence on
  the routed block, cited with the P&R `power` block and item 4's
  `power_connectivity`.
- **Item 5, corner verification** (#81). The slow-corner predicted setup
  slack at 2.0 ns is −1.233 ns on a controller-to-requantizer path. The
  worst hold path runs from a data input to a bank write-data pin, with
  placeholder macro arcs, a propagated clock and 0 ns I/O delays. Timing
  closure needs to address both paths. The FF library remains provisional.
  [Fallback evidence](layout/records/2026-12-28-fallback-sta-postroute-asap7-n8/)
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

- **#105 waits on a batch submission, not on design.** The Builder session of
  2026-12-11 could not submit batch jobs and launched none; the issue body
  carries the staged invocation. The issue is `loom:blocked` with no other
  blocker named on it. Items 3 and 4 need the mapped stream. Item 8 needs
  their DRC and LVS records, and item 11 needs item 4's power-connectivity
  result. The ratified size for this work is 8 x 8, including in #24 and
  #26, whose issue bodies still cite the 32 x 32 draft.
- **#81 needs passing timing and a complete SPEF annotation verdict.**
  The fix for klayout-tools #11351 let all three corners complete. All
  80,118 SPEF net names match. The strict annotation check also counts
  the two supply nets and two loadless input nets absent from the signal
  extraction. A one-flop reproducer tracks this independently of the
  timing violations. [klayout-tools #11618](https://github.com/2AMLogic/klayout-tools/issues/11618)

## Not planned

- Fabrication, a shuttle, silicon measurement, or any tier above T1: the
  report grades those `tier_not_supported`, and ASAP7 is not manufacturable.
- An SRAM bitcell or compiler; memory stays an abstract macro view
  (decision 0002).
- A new architecture, or a local edit to a stamped file.
- Array sizes 16 x 16, 32 x 32 or 64 x 64 as targets; `spec/npu.md` sets none.

## Open direction questions

1. If a mapped route still does not finish, may items 3 and 4 run on the
   committed unmapped stream and be recorded as scale measurements only
   (runtime and peak memory, no `clean` or `match` claim), or do they wait
   for #105 regardless?
2. `spec/npu.md` asks at what array size a flat DRC run stops finishing.
   The origin implements 4 x 4 and 8 x 8. Its largest size, 8 x 8, is the
   only one ratified for this port. Is the canary complete at T1 on 8 x 8,
   or does it stay open until the origin offers a larger size?
3. Are decisions 0001 to 0004 to be ratified, and by which path? They are
   still `proposed`, 0005 does not cover them, and 0003 and 0002 are what
   items 3 and 4 rest on.
