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

Status as of 2026-12-26, `main` @ `31c2756`.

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
[`.github/workflows/signoff.yml`](.github/workflows/signoff.yml) (`90e4f507`,
v0.10.12): 3 met, 1 not applicable, 7 unmet of 11.

| Item | State | Evidence or owner |
|---|---|---|
| 1 Design sources | met | `manifests/attestations/item-1.json`; stamped RTL in `rtl/common/` (pin in `reuse.lock.json`), netlist in `rtl/synth/records/2026-10-27-asap7-n8/`; re-attested in CI (#71) |
| 2 Layout | met | `manifests/attestations/item-2.json`, bound to `layout/records/2026-12-08-asap7-n8/npu_top.gds.gz` (#23, PR #106); to be refreshed by #105 |
| 3 DRC clean | unmet | #24, waits on #105 |
| 4 LVS clean | unmet | #25, waits on #105 |
| 5 Full corner verification | unmet (partial: `partial_coverage`, functional half cited and verified, `sta` missing) | `verification/records/20261226T130901Z-0730a2a6/fv.json` (11 of 11 bit-exact tests); the timing half is open in #81: the SPEF-annotated `klt sta` does not finish (klayout-tools #11351) and the no-SPEF fallback fails at 2.0 ns (`layout/records/2026-12-26-sta-postroute-*`) |
| 6 Statistical claims | not applicable | `manifests/spec-rows.json`, `manifests/item6-na-statement.json` |
| 7 Post-layout verification | unmet | #82, needs the routed design and item 9 |
| 8 Characterization report | unmet | #83, needs items 3, 4, 5 and 7 |
| 9 Testbenches shipped | unmet | #16, PR #18 open and held (see below) |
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

Not on `main`: any DRC, LVS or ERC run (`layout/tool-scaling/` does not exist
yet; [`spec/tool-scaling-record.md`](spec/tool-scaling-record.md) is still a
proposed format with no record), and the verification harness
(`verification/` holds a placeholder README).

**The limit of the committed stream.** The attested GDS was written with no
layer map (`layer_map.resolution: none` in its `report.json`), so routing
layers carry KLayout's default numbers and `klt` itself warns that DRC on it is
unreliable. No mapped route has finished: the two attempts since the map
landed (`2026-12-08-r3`, `2026-12-10`) did not finish. That is why #105 sits
between item 2 and items 3 and 4.

## Now

1. **Finish a mapped 8 x 8 batch route and refresh item 2** (#105,
   `loom:important`). The new append-only record must show outcome
   `finished`, elapsed time and peak RSS, and include nonempty GDS, DEF and
   post-route netlist files. Its `report.json` must show
   `layer_map.resolution: exact` and that `min_area_repair` and
   `via_pad_trim` ran. Stderr must be free of missing-layer-map warnings.
   Once these checks pass, index the record in `layout/README.md`. Follow the
   [item 2 recipe](manifests/README.md#item-2-evidence-layout) with the
   signoff pin to regenerate `manifests/attestations/item-2.json` from the
   committed `npu_top.gds.gz`. Set item 2's `content_hash` in
   `manifests/asap7-npu.json` to that compressed file's SHA-256, then
   regenerate `manifests/asap7-npu.signoff.json` and check that item 2
   grades `met`.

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
- **Item 9, testbenches** (#16, PR #18). Done when the stamped harness from
  `sky130-npu` runs from a fresh clone, every stamped file matches its
  `reuse.lock.json` hash, and the `verification` workflow is green. Held for
  a ruling: see Blocked.

## Later

- **Item 11, power delivery** (#26) after item 4: `klt erc` supply evidence on
  the routed block, cited with the P&R `power` block and item 4's
  `power_connectivity`.
- **Item 5, corner verification** (#81) and **item 7, post-layout
  verification** (#82): item 5's functional half is cited (the stamped
  bit-exact suite as a `klt functional-verification` report, 11 of 11). Its
  timing half is open: the SPEF for the routed 8 x 8 DEF is derived and
  committed (OpenRCX, reproducible), but `klt sta` with it does not finish
  (klayout-tools #11351), and without it the design fails at the 2.0 ns
  fallback (SS setup -0.63 ns; hold on the input-to-bank-macro boundary at
  every corner under a propagated clock with 0 ns input delay). Closure
  work: a `klt` that finishes the annotated run, then an input-delay or
  hold-buffer decision for the bank inputs and a setup fix at SS. Item 7
  then needs the suite SDF-annotated on the post-route netlist (#82).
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
- **PR #18 (item 9) is held for an operator ruling** (`loom:operator` since
  2026-11-01). The stamped bit-exact suite cannot pass here because
  `rtl/pdk/asap7/npu_sram_bank.v` is a black box with no behaviour, so every
  bank read is X (10 of 11 tests fail). The ranked options are on the PR: a
  simulation-only behavioural seam authored here with a decision record, a
  fix at the origin, or a recorded waiver. The PR also conflicts with `main`
  and needs a re-stamp after the ruling. Items 5 and 7 already have the
  routed design from #23, and #80 supplied item 5's timing inputs. Both
  still need the harness from #16.

No issue is dispatchable today: no open issue carries `loom:issue`, and
everything on the critical path is parked on one of the two holds above.

## Not planned

- Fabrication, a shuttle, silicon measurement, or any tier above T1: the
  report grades those `tier_not_supported`, and ASAP7 is not manufacturable.
- An SRAM bitcell or compiler; memory stays an abstract macro view
  (decision 0002).
- A new architecture, or a local edit to a stamped file.
- Array sizes 16 x 16, 32 x 32 or 64 x 64 as targets; `spec/npu.md` sets none.

## Open direction questions

1. Which memory treatment does item 9 use: a simulation-only behavioural bank
   authored in this repo (with a decision record), a fix at the origin, or a
   recorded waiver? PR #18 has waited on this since 2026-11-01, and items 5
   and 7 inherit the answer.
2. If a mapped route still does not finish, may items 3 and 4 run on the
   committed unmapped stream and be recorded as scale measurements only
   (runtime and peak memory, no `clean` or `match` claim), or do they wait
   for #105 regardless?
3. `spec/npu.md` asks at what array size a flat DRC run stops finishing.
   The origin implements 4 x 4 and 8 x 8. Its largest size, 8 x 8, is the
   only one ratified for this port. Is the canary complete at T1 on 8 x 8,
   or does it stay open until the origin offers a larger size?
4. Are decisions 0001 to 0004 to be ratified, and by which path? They are
   still `proposed`, 0005 does not cover them, and 0003 and 0002 are what
   items 3 and 4 rest on.
