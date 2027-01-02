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
Items 2 and 3 were re-graded on the FinFET-grid stream on 2027-01-01, and
again the same day on a new route on the DRC deck's grid (#190). Items 1, 2
and 3 were re-graded on 2027-01-02 on a netlist and route without the ten
`SDT.ACTIVE.AUX.2` library masters (#214).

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
| 1 Design sources | met | `manifests/attestations/item-1.json`; stamped RTL in `rtl/common/` (pin in `reuse.lock.json`), netlist in `rtl/synth/records/2027-01-01-asap7-n8/`, synthesized without the ten masters of decision 0008 (#214); re-attested in CI (#71) |
| 2 Layout | met | `manifests/attestations/item-2.json`, bound to the [January 1 route without the ten `SDT.ACTIVE.AUX.2` masters](layout/records/2027-01-01-cell-exclusion-asap7-n8/): a batch-fleet route at klt `557ca43a`, 0.00025 µm, with 0 router violations, the mapped layers and all 94 top-level pin names (#214). One job; no second job has reproduced its bytes |
| 3 DRC clean | unmet (`check_failed`) | Flat DRC reported 1,321 violations on the attested stream, and 9,679 on the route before it (#214, #190). The 8,465 library-cell markers are gone; 1,219 are from a deck rule that pairs two polygons, and the rest are router via stacks and via landing pads with open upstream issues. [Run, coverage and causes](layout/README.md#drc). [Decision 0011](spec/decisions/0011-drc-deck-and-macro-pin-view-after-cell-exclusion.md) is proposed. Successor: #223 |
| 4 LVS clean | unmet | #25. The [deck-grid run](layout/lvs/2027-01-01-deck-grid/) timed out in `netlist.purge()` during extraction. The [cell-exclusion request](layout/lvs/2027-01-01-cell-exclusion/request.json) pairs the newly attested stream with its own post-route netlist. Its comparison and power-connectivity verdicts are pending |
| 5 Full corner verification | unmet (`partial_coverage`, passing STA citation missing) | [11 of 11 bit-exact tests](verification/records/20261226T130901Z-0730a2a6/fv.json) pass. The December 28 route, replaced as the attested stream in #190, fails predicted timing at both the [1.0 ns target](layout/records/2026-12-29-mapped-target-sta-postroute-asap7-n8/) and [2.0 ns fallback](layout/records/2026-12-29-mapped-fallback-sta-postroute-asap7-n8/). Neither the deck-grid route (#190) nor the attested cell-exclusion route (#214) has had extraction or post-route STA. #81 remains open. |
| 6 Statistical claims | not applicable | `manifests/spec-rows.json`, `manifests/item6-na-statement.json` |
| 7 Post-layout verification | unmet | #82, needs an SS SDF-annotated run of the whole merged suite on the routed netlist; the record below is on the December 28 route's netlist. At the `klt` 0.10.16 pin klt accepts an annotated report on the simulation copy with `test_workload_mm_smoke` passing bit-exactly ([record](verification/records/20261230T105323Z-5c08ad68/)); the other ten tests have not run, and the full suite is estimated at about a day |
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
The [flat DRC run on the 0.00025 µm replay of that route](layout/tool-scaling/2027-01-01-drc-8x8-flat-1.json)
reports 1,129 s and 8,207,492 KiB, and the
[flat DRC run on the January 1 deck-grid route](layout/tool-scaling/2027-01-01-drc-8x8-flat-2.json)
1,047 s and 8,216,124 KiB, and the
[flat DRC run on the attested stream](layout/tool-scaling/2027-01-02-drc-8x8-flat-2.json)
1,026 s and 8,102,876 KiB. With the upstream deck `8f7edc4d` the same stream
took [1,685 s and 10,286,832 KiB](layout/tool-scaling/2027-01-02-drc-8x8-flat-3.json);
on the deck-grid stream that deck took
[1,563 s flat](layout/tool-scaling/2027-01-01-drc-8x8-flat-3.json) and
[1,806 s hierarchical](layout/tool-scaling/2027-01-02-drc-8x8-hierarchical-1.json),
the first runs of a newer deck to finish on this block.
The first [flat LVS scaling record](layout/tool-scaling/2026-12-30-lvs-8x8-flat-03.json)
records a 3,600 s timeout and 4,566,704 KiB peak RSS on the dispatch worker.
On the [January 1 deck-grid route](layout/tool-scaling/2027-01-01-lvs-8x8-flat-1.json),
the 9,000 s limit ended the run after 9,001.95 s at 4,449,000 KiB peak RSS.
The first ERC run is pending.

**The limits of the committed stream.** The attested GDS is the
[January 1 cell-exclusion route](layout/records/2027-01-01-cell-exclusion-asap7-n8/README.md)
at klt `557ca43a`: 1,819.45 s and 9,501,068 KiB peak RSS on the batch fleet,
written with the layer map (`layer_map.resolution: exact`,
`gds_view_rounding` `exact`), with the DEF's top-level pin names and with
klt's `via_pad_trim` run (`trimmed`, 213 s). What the merge left is counted,
not cleared: its `tip_check` reports 26 tip-rule hits, all on via landing
geometry, and `m4_grid_repair` reports `violations` with 11 of 521 targets
left; `power_stack_repair` left none of 1,488 M3 stub spacings. The route
differs from the one before it in the netlist (no instance of the ten
masters), the CTS buffer and the klt pin, so it is not a one-variable
comparison; the [same request at the pin before](layout/records/2027-01-01-cell-exclusion-6d58cf55-asap7-n8/README.md)
is recorded beside it. Its predicted timing uses estimated parasitics only,
and no gate-level simulation, extraction or LVS has run on it.

## Now

1. **Item 3, the 1,321 markers left on the cell-exclusion route** (#223). Each
   rule has a cause in the
   [attribution record](layout/drc-attribution/records/2027-01-02-cell-exclusion-asap7-n8/README.md):
   a deck rule that pairs two polygons (1,219, 0 with the upstream deck
   `8f7edc4d`), 11 router via stacks off the M4 track (72,
   [klayout-tools#12571](https://github.com/2AMLogic/klayout-tools/issues/12571)),
   a V1 landing pad beside one master's pin (17,
   [klayout-tools#12600](https://github.com/2AMLogic/klayout-tools/issues/12600))
   and V3 landing pads on memory-bank pins the stream does not draw (13,
   [klayout-tools#12594](https://github.com/2AMLogic/klayout-tools/issues/12594)).
   The upstream deck adds `V3.M4.AUX.2`, 1,020 markers on the power grid's
   M3-M5 stacks
   ([klayout-tools#12601](https://github.com/2AMLogic/klayout-tools/issues/12601)).
   [Decision 0011](spec/decisions/0011-drc-deck-and-macro-pin-view-after-cell-exclusion.md)
   proposes the deck and a pin-only bank view; both wait on a human.

## Next

- **Item 3, after decision 0011** (#223). If the pin-only bank view is
  ratified, generate it, re-route and rerun full-chip DRC. When an upstream
  issue above closes, re-route at the fixed pin and rerun both decks.
  If the deck and writer are ratified, run both flat and hierarchical DRC
  on the same attested stream. The [hierarchical counts on the deck-grid
  route](spec/decisions/0011-drc-deck-and-macro-pin-view-after-cell-exclusion.md#hierarchical-mode)
  agree with flat after accounting for repeated cell placements.
- **Item 4, LVS** (#25, `loom:important`). Run the cell-exclusion request
  on a dedicated worker with time for [netlist cleanup](https://github.com/2AMLogic/klayout-tools/issues/12536#issuecomment-8296239675)
  and comparison. Record the verdict against the post-route netlist with
  `power_connectivity`. Verifying the SRAM macro pins also needs
  [FinFET black-box support](https://github.com/2AMLogic/klayout-tools/issues/12082).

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
