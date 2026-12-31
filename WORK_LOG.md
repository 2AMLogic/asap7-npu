# Work Log

Chronological record of merged PRs and closed issues. Maintained by the Guide role.

## Entries

### 2026-12-31

- **PR #208**: feat: record worker DRC runs on the external 262,144-MAC array stream
- **PR #207**: feat: record external layout DRC batch refusals
- **PR #198**: Skip the unused SHA-256 read when publishing the OpenRCX SPEF
- **Issue #142** (closed): layout/tool-scaling: record klt drc on the released 262,144-MAC array GDS (arXiv 2612.36377) as an external scale test
- **Issue #162** (closed): Skip the unused digest when publishing the OpenRCX SPEF archive

### 2026-12-30

- **PR #197**: Generate macro views directly in STA request inputs
- **PR #202**: Share route artifact pin validation across replay, SDF and STA
- **PR #201**: layout: record SDF checksums and annotation coverage with one decompression
- **PR #200**: layout: load only TT Liberty for Yosys netlist preparation
- **PR #199**: layout: share the /proc parent-PID scan between DRC cleanup and RSS sampling
- **PR #196**: refactor: share run provenance in route and merge records
- **Issue #182** (closed): Generate validated STA macro views directly in the request directory
- **Issue #181** (closed): Consolidate route-record artifact pin validation
- **Issue #178** (closed): Record SDF checksums and annotation coverage with one decompression
- **Issue #184** (closed): Load only TT Liberty for Yosys netlist preparation
- **Issue #187** (closed): Share the Linux parent-PID scan between DRC cleanup and RSS sampling
- **Issue #188** (closed): Share run host and batch-source provenance between the route and merge record writers
- **PR #194**: layout: record the named asap7 DRC deck 978720e3 (flat and hierarchical) and decline it
- **PR #193**: layout: attribute the 15 failing DRC rules; record the newer deck's unfinished runs
- **PR #192**: spec: propose avoiding the library masters behind SDT.ACTIVE.AUX.2
- **PR #189**: test: record an accepted SDF-annotated post-route smoke report (Part of #82)
- **PR #186**: test: move klt pin to v0.10.16 and annotate the previously refused post-route arcs (Part of #82)
- **PR #180**: T1 item 3: flat klt drc of the routed NPU, with its tool-scaling record
- **PR #176**: Fix undriven aliases in the 8×8 route input
- **Issue #179** (closed): Record flat and hierarchical DRC runs of the named asap7 deck 978720e3 on the attested stream
- **Issue #191** (closed): Decide how to handle SDT.ACTIVE.AUX.2 from five shipped library cells
- **Issue #24** (closed): T1 item 3 (DRC clean): klt drc on the routed NPU, flat and hierarchical, with tool-scaling records
- **Issue #172** (closed): Make the prepared 8×8 netlist pass pinned klt open-input preflight

### 2026-12-29

- #169 replayed the mapped route with via-pad trimming and refreshed the layout attestation (#105).
- #168 recorded the first SDF-annotated smoke test. The test passed bit-exactly, but 28 unapplied nonzero delays still prevent a report (#82).
- #167 attested the shipped testbenches (#166).
- **PR #174**: layout: router via-in-pin trial on the 8x8 route (tip_check 8,904 -> 21)
- **PR #173**: Record SPEF-annotated timing on the mapped 8 × 8 route
- **PR #168**: test: move the klt pin to v0.10.15; record the first post-route SDF-annotated runs (#82)
- **PR #169**: layout: replay the mapped n8 DEF with the via-pad trim and rebind item 2
- **PR #167**: manifests: attest and cite T1 item 9 (testbenches shipped)
- **Issue #170** (closed): Try the router's via-in-pin setting on the 8x8 route to cut the via-landing DRC hits
- **Issue #105** (closed): layout/flow: run via-pad trim on the mapped ASAP7 n8 stream and refresh item 2
- **Issue #166** (closed): T1 item 9: attest the shipped testbenches and cite the attestation in the manifest

### 2026-12-28

- #165 completed the mapped 8 × 8 route after #164 preserved pin names during DEF import.
- #161 consolidated OpenRCX digest calculation (#153).
- **PR #165**: layout: finish the mapped ASAP7 n8 route and refresh item 2
- **PR #164**: fix(layout): keep top-level pin names through the DEF import
- **PR #161**: refactor(flow): digest each OpenRCX pass once for both evidence lines
- **PR #158**: refactor(flow): probe klt --version once for each route, merge and pre-route STA record
- **PR #159**: refactor(flow): share the macro-view regeneration check between the three layout runners
- **PR #156**: refactor(flow): share the archived SPEF unpack-and-digest between SDF export and STA replay
- **Issue #163** (closed): layout: asap7.map drops top-level pin labels from the routed GDS
- **Issue #160** (closed): Remove the second digest read of each OpenRCX extraction pass
- **Issue #157** (closed): Use one klt version probe for each route, merge and pre-route STA record
- **Issue #154** (closed): Consolidate the SRAM macro-view checks in the three layout runners
- **Issue #153** (closed): Share archived OpenRCX SPEF verification between STA replay and SDF export

## Archives

- [2026-10](work_log/WORK_LOG_2026-10.md)

### 2026-12-28

- **PR #152**: test: move the klt pin to v0.10.14 and record the post-route SDF attempt
- **PR #151**: refactor(flow): decode GNU time -v output in one place for every record writer
- **PR #150**: Pin the mapped n8 batch route past the power-stack fix; record that it now stops in m4_grid_repair
- **PR #148**: test: record extracted timing at the target and fallback periods
- **Issue #149** (closed): Share GNU time output parsing in the STA and SDF record writers

### 2026-12-26

- **PR #144**: feat(verification): post-route SS SDF flow and the item-7 SDF-annotated attempt record (item 7 still unmet)
- **PR #143**: docs(layout): compare the released 262,144-MAC ASAP7 array with this flow (#141)
- **PR #140**: Item 5 evidence: bit-exact functional-verification report cited; post-route STA recorded (fails / does not finish); klt pin 90e4f507
- **Issue #141** (closed): Study the released 262,144-MAC ASAP7 array (arXiv 2612.36377) for route closure and signoff ideas
- **Issue #145** (closed): layout/flow/make-request.py: library.wire_rc capacitance is read by OpenSTA in the Liberty's fF, so the route's wire capacitance is a thousandth of the intended value
- **Issue #133** (closed): Add a merge-only runner that takes the committed routed n8 DEF to GDS and records which pass stalls

### 2026-12-25

- **PR #139**: layout/flow: completed routes get artifact paths (ignore work/ files, not the directory)
- **PR #18**: feat(verification): stamp sky130-npu verification harness and golden model
- **PR #138**: Add a merge-only DEF-to-GDS runner; record that it stops in klt's power_stack_repair
- **PR #137**: Turn the post-route corner sweep back on (RVT_SS/TT/FF) at the pinned klt
- **Issue #136** (closed): layout/flow: a completed route is recorded did_not_finish at the pinned klt (no artifact paths for a git-ignored work dir)
- **Issue #16** (closed): T1 item 9: stamp sky130-npu's verification harness, golden model and workloads with a reuse.lock.json pin
- **Issue #134** (closed): Turn the post-route corner sweep back on: the klt 0.9.0 crash that disabled it is fixed at the pin

### 2026-12-24

- **PR #132**: refactor(flow): share one setup helper between run.sh and sta-preroute.sh
- **Issue #131** (closed): Share one setup helper between layout/flow/run.sh and sta-preroute.sh
- **PR #129**: feat(layout): record the mapped n8 route timing out at klt v0.10.2
- **PR #128**: feat(layout): record mapped n8 timeout, pin batch klt to v0.10.2

### 2026-12-22

- **PR #125**: fix(flow): keep peak-rss.txt whole when the sampler is killed
- **Issue #124** (closed): test flake: test-sample-peak-rss.py reads an empty peak file in flow-tests

### 2026-12-21

- **PR #122**: docs: refresh the roadmap to 2026-12-21

### 2026-12-17

- **PR #120**: Bump Repo Skills 0.26.1 -> 0.29.20

### 2026-12-13

- **PR #118**: docs(manifests): record item-1 provenance compatibility reproducer
- **Issue #116** (closed): T1 item 1 — check the eleven attested sources against the reader’s provenance requirements

### 2026-12-11

- **PR #115**: fix(layout): pass the configured OpenROAD thread count once
- **PR #114**: feat(layout): pin batch route klt and record the failed n8 attempt
- **PR #113**: refactor(manifests): move T1 item 1 attestation onto the item-10 layout
- **Issue #51** (closed): Consolidate T1 item 1 attestation files onto the item-10 manifests layout

### 2026-12-10

- **PR #111**: ci(signoff): re-attest T1 item 1 in CI and fail on a stale envelope
- **PR #110**: fix(signoff): drop the klt-version clause from item 1 freshness
- **PR #109**: feat(layout): asap7 LEF/DEF layer map in the PDK root; r3 batch re-run did not finish
- **Issue #71** (closed): No CI leg re-attests T1 item 1: its evidence can go stale with the report unchanged and CI green
- **Issue #54** (closed): Remove the klt-version clause from rtl/synth/check-fresh.sh: item 1 freshness fails under the pinned klt

### 2026-12-08

- **PR #106**: feat(layout): route the n8 NPU with klt's asap7 PDN preset, record the stream and attest T1 item 2
- **Issue #23** (closed): T1 item 2 (layout): routed NPU GDS on ASAP7 from a committed OpenROAD flow with abstract memory macros
- **PR #104**: fix(layout): put macro pins on the routing grid, sample a killed engine's memory, record the n8 routes that did not finish

### 2026-11-28

- **PR #99**: chore: resync installed Loom surfaces

### 2026-11-24

- **PR #94**: chore: drop dangling worktree:return script from package.json
- **Issue #58** (closed): Remove the dangling worktree:return script from the root package.json

### 2026-11-23

- **PR #93**: test: drop the source-parsing helper from test-prep-netlist
- **PR #92**: fix(flow): derive macro Liberty cell area from the LEF SIZE footprint
- **Issue #89** (closed): macro Liberty area_um2 (1495.502) has no named source and matches neither the LEF footprint nor decision 0002's rule
- **Issue #87** (closed): Remove the source-parsing helper from the prep-netlist regression test

### 2026-11-22

- **Issue #90** (closed): sta-preroute.sh has never run from a clean clone: the fresh-PDK_ROOT leg of the documented one-command path is unexercised

### 2026-11-21

- **Issue #80** (closed): T1 item 5 groundwork: Liberty view of npu_sram_bank at SS/TT/FF and a multi-corner klt sta bring-up on the synthesized netlist
- **PR #88**: feat(sta): placeholder macro Liberty at SS/TT/FF and a pre-route multi-corner klt sta bring-up
- **Issue #85** (closed): Guide docs PRs that edit README.md leave manifests/attestations/item-10.json stale and red the signoff gate
- **PR #86**: docs: add item-10 re-attest rule for inventoried hygiene files to agent entry points

### 2026-11-14

- **PR #75**: docs: drop duplicate item 6 row from README Reproduce table
- **PR #74**: fix(flow): fail prep-netlist.py when its rewrite pattern matches nothing
- **Issue #73** (closed): prep-netlist.py succeeds silently with 0 renames when its pattern matches nothing
- **Issue #72** (closed): Remove README's T1 item 6 row from the Reproduce table: it repeats row 1's command and manifests/README.md
- **PR #70**: docs(manifests): split the re-attest recipes by what actually changed
- **PR #66**: feat(layout): land the OpenROAD place-and-route flow and the abstract macro LEF
- **PR #64**: docs: roadmap as of 2026-11-13
- **Issue #68** (closed): Remove the no-op content_hash and report steps from manifests/README.md's re-attest recipes: the cited hash is the inventory's
- **Issue #67** (closed): gen-macro-lef.py cites the footprint rule to decision 0005, which has no footprint rule (it is 0002)
- **Issue #65** (closed): Land the place-and-route flow and the abstract memory macro LEF on main, without the route
- **PR #63**: docs: replace README's hand-maintained status prose with pointers to the graded report
- **Issue #62** (closed): Remove README's hand-maintained status and Current position prose: it duplicates the CI-graded signoff report and is already stale

### 2026-11-13

- **PR #59**: chore: drop sim/ and flow/ ignore rules, ignore rtl/synth/.klt scratch
- **Issue #57** (closed): Remove sim/ and flow/ ignore rules that match nothing in this repo; ignore the synth .klt scratch directory instead
- **PR #56**: docs: drop removed array-size tiers from market-key rubric and rtl README
- **Issue #53** (closed): Remove leftover 16 x 16 fallback / 64 x 64 stretch text from the market-key rubric and rtl/README

### 2026-11-12

- **PR #49**: Bump Repo Skills 0.25.10 -> 0.26.1

### 2026-11-07

- **PR #47**: Bump Repo Skills 0.25.1 -> 0.25.10

### 2026-11-06

- **PR #45**: feat: record item 6 not_applicable evidence from spec rows
- **Issue #44** (closed): T1 item 6: record the hash-bound not_applicable statement for the ratified ASAP7 NPU spec

### 2026-11-01

- **PR #42**: docs: align README, CLAUDE.md and spec index with ratified 8x8 spec
- **Issue #40** (closed): spec: tool-scaling-record Sweep still names 16x16/32x32/64x64; README, CLAUDE.md and spec/README still say nothing is ratified
- **PR #34**: docs(spec): propose ratifying spec/npu.md on operator approval
- **Issue #30** (closed): Install the two-key ratification path and ratify spec/npu.md

### 2026-10-31

- **PR #37**: Bump Repo Skills 0.24.7 -> 0.25.1

