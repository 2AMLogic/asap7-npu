# Work Log

Chronological record of merged PRs and closed issues. Maintained by the Guide role.

## Entries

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

### 2026-10-27

- **PR #33**: docs: install EE and market ratification keys for the ASAP7 NPU
- **PR #27**: feat(signoff): pin klt v0.8.0 and attest T1 item 10 (repo hygiene)
- **Issue #21** (closed): T1 item 10 (repo hygiene): bump the signoff klt pin to one with --attest, add reproduce steps, attest item 10
- **PR #28**: feat(rtl): stamp origin RTL and attest T1 item 1 at ARRAY_N = 8 (ASAP7 synthesis)
- **Issue #22** (closed): T1 item 1 (design sources): stamp sky130-npu RTL at the ASAP7 array size and synthesize to asap7sc7p5t_28

### 2026-10-23

- **PR #19**: docs: adopt asap7-riscv-core ASAP7 bring-up by reference (decision 0003)
- **Issue #17** (closed): Adopt asap7-riscv-core's ASAP7 bring-up by pinned reference (decision 0001 re-check)

### 2026-10-21

- **PR #14**: Bump Repo Skills 0.24.3 -> 0.24.7

### 2026-10-20

- **PR #7**: ci: grade klt signoff manifest and fail on report drift
- **Issue #5** (closed): T1 item 10: commit a klt signoff block manifest and a CI job that keeps it graded
- **PR #11**: chore: remove always-green stub gate scripts from package.json
- **Issue #9** (closed): Remove stub package.json gate scripts that always exit 0 (test/lint/check:*)

### 2026-10-17

- **Issue #3** (closed): Draft and ratify the target spec
- **PR #6**: docs(spec): draft proposed target spec, ASAP7 pin and memory decision
- **PR #2**: chore(loom): commit the Loom merge-driver .gitattributes
- **PR #1**: chore(loom): Install Loom 0.19.1180
