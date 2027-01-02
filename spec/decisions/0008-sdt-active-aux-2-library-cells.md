# 0008: `SDT.ACTIVE.AUX.2` in shipped library cells: avoid the affected masters

- Status: proposed
- Date: 2026-12-30
- Issue: #191; item 3 as a whole stays with #179
- Affects the cell choice of synthesis and place-and-route. It changes no
  criterion in [the ratified spec](../npu.md)

ASAP7 is a predictive PDK. This block is never fabricated.

## Decision proposed

Exclude every master of the pinned library that carries the
`SDT.ACTIVE.AUX.2` geometry, ten in all, from both synthesis and
place-and-route. Keep the deck, the library and the acceptance criteria as
they are. A follow-up makes the change; this record changes no flow input.

## Inputs

| Input | Pin |
|---|---|
| Library `asap7sc7p5t_28`, RVT GDS | `f970bd3c3292b79ae4d022a3ec80533534614066` ([decision 0003](0003-adopt-asap7-riscv-core-bring-up.md)); sha256 `f43d5b33df635cf9e66cbca66b6bdd05364f824d8040cd21528b9e12808b9263` |
| [Routed stream](../../layout/records/2026-12-29-nosampler-from-def-asap7-n8/npu_top.gds.gz) (item 2) | sha256 `2490914d0f9c3ac9bca346a3a038b1d33660193ea7e6e3e1844d8e526f852a14` |
| [Source DEF](../../layout/records/2026-12-28-rerun-asap7-n8/npu_top.def.gz) | sha256 `f0ace984912b38ceffeefbb995838ed9f2decea6001276e29bc0623cbb7624f1` |
| [DRC deck](https://github.com/2AMLogic/klayout-tools/blob/7ee09483b74867a47a05eb353015c2cf5ca33ef3/src/klayout_tools/decks/asap7.drc) | sha256 `08dba3ee047a3ec68b3cd761f982809c62a0d128b8d34ef4e76a28f61221aa6a` |
| [DRC report](../../layout/tool-scaling/2026-12-30-drc-8x8-flat-1.report.json) writer | `1b91a1d15f443eec46f0f42506c2b3ff4dcd9fcf`, proposed in [decision 0007](0007-flat-drc-report-writer.md) |

## Count

The report gives 8,435 hits for this rule, out of 2,369,295 violations. It
serializes only the first 1,000 markers, all `GATE.S.1`, so it does not say
where these 8,435 are.

[`sdt-aux2-cell-counts.py`](../../layout/studies/sdt-aux2-cell-counts.py)
applies the deck's expression for the rule,
`horz(sdt_ns).not_interacting(horz(active))`, to each cell's own geometry.
**This is a geometry calculation, not a `klt drc` run of the isolated cells.**
Its header gives the command; KLayout 0.30.12 produced these figures.

| Master (`_ASAP7_75t_R`) | Placements | Edges per master | Product | In synthesized netlist |
|---|---:|---:|---:|---:|
| `AO33x2` | 1 | 6 | 6 | 1 |
| `BUFx2` | 2 | 2 | 4 | 0 |
| `BUFx4` | 956 | 2 | 1,912 | 0 |
| `BUFx4f` | 74 | 2 | 148 | 0 |
| `OAI22xp33` | 1,273 | 5 | 6,365 | 585 |
| Total | 2,306 | | 8,435 | 586 |

Placements are the direct references under `npu_top` in the stream and equal
the DEF component counts. SDT, ACTIVE and SRAMDRC polygons of these five
masters are the same in the stream and the library on a 0.25 nm grid, and
`npu_top` draws no SDT or ACTIVE of its own. The total matches the report's.
The last column counts the
[netlist given to place-and-route](../../layout/records/2026-12-28-rerun-asap7-n8/npu_top_pnr_in.v),
so the other 1,720 instances first appear during place-and-route.

Across all cells of the library GDS, ten have such edges: the five above and
`CKINVDCx9p33`, `ICGx2p67DC`, `ICGx4DC`, `ICGx5p33DC` and `ICGx6p67DC`. They
are the same ten as the writer's
[shipped-cell deviation list](https://github.com/2AMLogic/klayout-tools/blob/1b91a1d15f443eec46f0f42506c2b3ff4dcd9fcf/src/klayout_tools/decks/asap7_rules.py#L757).

## Why avoidance

The ratified criterion is zero violations from the pinned deck on the full
chip, with waivers only per location and approved by a human. While any of
these masters is placed, that is not reachable without waivers, a deck or
library edit, or a spec change. Excluding them removes the geometry and needs
none of those.

The cost is a new netlist, a new route and new evidence, for masters that
make up 2,306 placed instances. Whether the replacements route, meet the
predicted timing targets or add hits under other rules is **not measured**.

**Rejected: retain and disclose.** It leaves item 3 unmet for as long as the
masters are placed, however the other rules are resolved.
[Decision 0021 of `asap7-riscv-core`](https://github.com/2AMLogic/asap7-riscv-core/blob/main/spec/decisions/0021-sdt-active-aux-2-shipped-cell-disclosure.md)
(proposed there, for another design) discloses the same family, keeps item 3
unmet and names avoidance as the flow-side alternative.

**Rejected: claim the grader's stock-cell exception.** The grader's text for
item 3, quoted in the [signoff report](../../manifests/asap7-npu.signoff.json),
allows violations inside unmodified foundry cells to not block `met`. That is
looser than the ratified zero-violation criterion, and this record does not
adopt it; doing so would be a spec change for a human to ratify. It requires:

- an uncapped report;
- the same rules and counts reproduced on each unmodified cell checked alone;
- each exception pinned to the cell's content hash, naming rules and counts;
- the placement multiplicity, with block counts that multiple of the cell's;
- every exception listed in the claim.

The current report is truncated, so it cannot establish eligibility. The
calculation above is neither the isolated-cell run nor the per-cell hashes.

## Current result

Item 3 grades `unmet` / `check_failed` and this record does not change that.
The other violating rules stay with #179.

## Follow-up: what avoidance has to do

1. Add the ten full names (with suffix `_ASAP7_75t_R`) to
   `constraints.dont_use` in [the synthesis request](../../rtl/synth/synth-request.json)
   and to `library.dont_use` in
   [the route request](../../layout/flow/make-request.py). Both are needed:
   synthesis alone does not stop the resizer or CTS, and place-and-route
   exclusion does not remove instances already in its input netlist.
   Confirm from each report's `cell_exclusions` that the list was applied.
2. Replace `"cts_buffer": "BUFx4_ASAP7_75t_R"`. `klt` rejects an exclusion
   that covers the CTS buffer. `BUFx5_ASAP7_75t_R` is a first candidate with
   no such edges; it is untried here, and the choice is the follow-up's.
3. Check the inventory: run the count script on the new stream and DEF. Both
   `total` and `DEF instances of affected library masters` must be 0.
4. Commit a new synthesis record and a new layout record, leaving the old ones
   in place. Re-attest item 1 (netlist) and item 2 (stream), and re-grade the
   signoff manifest.
5. Rerun full-chip DRC on the newly attested stream on the batch fleet, with a
   tool-scaling record.
6. Reassess predicted timing: post-route STA on the new route against the
   values in the spec, and repeat any netlist or SDF simulation that is cited
   for the old netlist.

Each re-route is costly, so share one with any flow changes #179 has ready.

## Reconsider if

- the replacement cells cannot be synthesized or routed, or the predicted
  timing result gets materially worse;
- the pinned library or deck changes so that the hits disappear or the
  affected set differs (rerun the script either way);
- a human ratifies a stock-cell exception into the spec.

## Follow-up carried out (2027-01-02, #214)

Added after the record was written; the status above is unchanged and the
avoidance is still not ratified.

Steps 1 to 5 were done. Synthesis
([`rtl/synth/records/2027-01-01-asap7-n8`](../../rtl/synth/records/2027-01-01-asap7-n8/README.md))
and place-and-route exclude the ten masters, the CTS buffer is
`BUFx5_ASAP7_75t_R`, and both reports list the exclusion as applied. The count
script gives `total: 0` and 0 DEF instances of the ten masters on the
[new route](../../layout/records/2027-01-01-cell-exclusion-asap7-n8/README.md),
which is attested for item 2, and flat DRC of it reports no
`SDT.ACTIVE.AUX.2` marker. Items 1 and 2 were re-attested.

Step 6 was not done: no post-route STA with extracted parasitics and no
netlist or SDF simulation has run on the new netlist or route. The route's own
predicted slacks, from estimated parasitics, are in its record.
