# 2027-01-01 attribution of the DRC markers left on the deck-grid route, `ARRAY_N = 8`

Append-only record. Tool results against a predictive model (ASAP7), not
measurements; the block is never fabricated. The verdict being explained is
[`2027-01-01-drc-8x8-flat-2`](../../../tool-scaling/2027-01-01-drc-8x8-flat-2.json),
the flat `klt drc` run of the route
[`2027-01-01-deck-grid-asap7-n8`](../../../records/2027-01-01-deck-grid-asap7-n8/README.md)
(#190). These logs are diagnostics on layer subsets, **not** DRC verdicts.

## Inputs and tools

| | |
|---|---|
| Stream | `../../../records/2027-01-01-deck-grid-asap7-n8/npu_top.gds.gz`, sha256 `1bfc7ce31ab0eddfdeec49eed57fa421287662e5f68438d0326d222fc9da47a1`, 0.00025 um |
| Routed DEF and route report | the same record's `npu_top.def.gz` and `report.json` ([`inputs-def.txt`](inputs-def.txt)) |
| Baseline stream | `../../../records/2027-01-01-finfet-grid-from-def-asap7-n8/npu_top.gds.gz`, sha256 `5c59c0e7…`, the replay of the December 28 route on the same grid; logs with the `-attested` suffix |
| Deck whose expressions are used | `sha256:08dba3ee047a3ec68b3cd761f982809c62a0d128b8d34ef4e76a28f61221aa6a` (decision 0003) |
| Cell library | `asap7sc7p5t_28_R_220121a.gds` at `f970bd3`, sha256 `f43d5b33…` |
| Tool | KLayout application 0.30.12 and Python 3 (no `klt` run), dispatch worker |
| Script hashes | [`inputs.txt`](inputs.txt), [`inputs-attested.txt`](inputs-attested.txt), [`inputs-def.txt`](inputs-def.txt) |

```
layout/drc-attribution/run-stream.sh layout/records/2027-01-01-deck-grid-asap7-n8/npu_top.gds.gz <out dir>
layout/drc-attribution/run-stream.sh layout/records/2027-01-01-finfet-grid-from-def-asap7-n8/npu_top.gds.gz <out dir> -attested
python3 -I layout/drc-attribution/def_offtrack_m4.py layout/records/2027-01-01-deck-grid-asap7-n8/npu_top.def.gz
python3 -I layout/drc-attribution/def_cells_at.py layout/records/2027-01-01-deck-grid-asap7-n8/npu_top.def.gz \
    layout/records/2027-01-01-deck-grid-asap7-n8/report.json
klayout -b -r layout/drc-attribution/library_cells.py -rd input=<stream.gds> -rd library=<asap7sc7p5t_28_R_220121a.gds>
```

[`run-stream.sh`](../../run-stream.sh) evaluates the 17 rules of
[`attribute.drc`](../../attribute.drc) and the four `W.3` rules of
[`width_multiples.drc`](../../width_multiples.drc) with the deck's
expressions, each on its own input layers of the whole block. The counts of
[`rules.txt`](rules.txt) and [`width-multiples.txt`](width-multiples.txt) sum
to 9,677 and equal the flat report's `rule_counts` for each of those rules.
The report counts 9,679: its eighth failing rule, `M3.S.6` (2), is not one the
scripts evaluate, and is placed from the report's own marker list. On the
baseline stream the scripts' counts sum to 429,201, that stream's flat report
total.

## Against the baseline

Both streams are on the 0.00025 um grid, with the same deck expressions.

| Rule | Baseline (December 28 route) | This route |
|---|---:|---:|
| `M4.AUX.1` | 179,092 | 20 |
| `M4.AUX.2` | 179,108 | 60 |
| `M5.AUX.1` | 24,312 | 0 |
| `M5.AUX.2` | 16,532 | 0 |
| `M6.AUX.1` | 5,120 | 0 |
| `M6.AUX.2` | 4,888 | 0 |
| `M7.AUX.1` | 924 | 0 |
| `M7.AUX.2` | 924 | 0 |
| `M1.S.4` | 7,487 | 0 |
| `M1.S.2` | 1,409 | 0 |
| `M1.S.5` | 6 | 18 |
| `M3.S.2` | 2 | 6 |
| `SDT.ACTIVE.AUX.2` | 8,435 | 8,465 |
| `M5.W.3` | 962 | 928 |
| `M4.W.3` | 0 | 180 |
| `M3.S.6` | 0 | 2 |
| Flat report total | 429,201 | 9,679 |

The routes differ in four settings and in the input netlist (the route
record lists them), so a single row is not the effect of one setting. Two
are separable from the geometry: [`track-offsets.txt`](track-offsets.txt) has
every minimum-width M5, M6 and M7 shape on its track and every wide M5 and M6
shape with on-grid edges, and all but 15 top-level and 30 via M4 shapes on
theirs.

## Attribution of what is left

Cause classes as in the [December 30 record](../2026-12-30-asap7-n8/README.md):
router, flow setting, stream merge, cell library, deck, other.

| Rule | Markers | Cause class | Evidence | Next step |
|---|---:|---|---|---|
| `SDT.ACTIVE.AUX.2` | 8,465 | cell library | all markers on standard cells; library edges x placements = 8,465 over the same five masters as before ([`library-cells.txt`](library-cells.txt)). The 30 more are 12 more `BUFx4` and 3 more `BUFx4f` placements | [decision 0008](../../../../spec/decisions/0008-sdt-active-aux-2-library-cells.md) (proposed) |
| `M5.W.3` | 928 | deck | 0 of 928 markers lie inside one polygon: each pairs an edge of a 216 nm strap centred at 36 mod 48 nm with the far edge of a separate 24 nm wire 336 to 480 nm away ([`width-multiples.txt`](width-multiples.txt)). The deck evaluates `W.3` on the layer's whole edge set | [klayout-tools#7226](https://github.com/2AMLogic/klayout-tools/issues/7226), fixed in a later deck than the adopted one |
| `M4.W.3` | 180 | deck | 0 of 180 inside one polygon; the polygons touched are 72 nm pads (pdngen's stack pads after `m4_grid_repair`), separate 24 nm wires, and the 15 off-track patches below. 0 on the baseline | same |
| `M4.AUX.2` | 60 | router | 15 points, 4 markers each. At every one the DEF has an M3 wire ending in a V3, a V4 with the router's own 61 nm M4 patch and no M4 wire, and an M5 wire: a stacked via between two vertical layers, at a y that is 12, 24 or 36 nm past an M4 track ([`def-offtrack-m4.txt`](def-offtrack-m4.txt)). The other 5,904 M4 patches and all 41,277 M4 wires are on track. These are `m4_grid_repair`'s 15 `left` | [klayout-tools#12571](https://github.com/2AMLogic/klayout-tools/issues/12571), filed from this record |
| `M4.AUX.1` | 20 | router | the 5 of those 15 points whose patch edges are at 12 mod 24 nm ([`m4-residues.txt`](m4-residues.txt)); the other 10 are half a track off, with on-grid edges | same |
| `M1.S.5` | 18 | router (pin access) | all 18 on `VIA_*` landing pads, all inside one master, `AO21x2_ASAP7_75t_R`, and on the same cell (`_0844_`) of 18 of the 64 processing elements ([`tip-marker-cells.txt`](tip-marker-cells.txt)). The edge pair was not measured | [klayout-tools#12102](https://github.com/2AMLogic/klayout-tools/issues/12102) describes a via-in-pin landing changing the length class of a library pin's edge, on two other masters; it closed after the batch pin `6d58cf55`. Not tried at a later pin, and not shown to be the same mechanism |
| `M3.S.2` | 6 | router (pin access) | all 6 on `VIA_*` landing pads (the route report's `tip_check`); 5 are inside a memory bank's footprint within 0.5 um of its lower edge, where its M3 pin stubs are, and 1 is over an `OAI21xp33` cell at (142.965, 35.083) um | [klayout-tools#7405](https://github.com/2AMLogic/klayout-tools/issues/7405) names the family; the 6 were not traced to a landing pair |
| `M3.S.6` | 2 | router (pin access), not established | one place, two markers, at (83.35, 52.93) to (83.37, 52.94) um in the flat report's marker list: inside the footprint of `g_bank_2`, 10 to 23 nm above its lower edge, beside the `M3.S.2` markers there. No script here evaluates the rule | none yet |

## What these do not establish

- **The `M5.W.3` and `M4.W.3` markers are not shown to be harmless.** They are
  not widths of any one polygon, which is what the rule's text constrains; no
  deck that evaluates the rule per polygon has given a verdict on this stream.
- **`M1.S.5` and `M3.S.2` are located, not explained edge by edge.** The
  master and the landing pad are identified; the pair of edges and the
  landing position inside the pin were not measured here.
- **No setting was isolated.** Track offsets, core origin, via-in-pin and the
  repaired input netlist changed together.
- The 5 of 6 `M3.S.2` markers and the `M3.S.6` pair are placed by position
  against the bank footprint; the bank is an empty cell in the stream and its
  pins are not drawn. Which shapes make the `M3.S.6` corner pair is not
  identified.
- `power_stack_repair` left 1 of 1,486 M3 stub spacings; it is not matched to
  a marker here.

## Also observed

- The stream holds snapped variants of 82 cell masters (`<master>$VAR<n>`),
  from the refinement to 0.00025 um; [`library_cells.py`](../../library_cells.py)
  compares each with its master. GATE differs from the library in 65 of 93
  masters (the merge's 1 nm rounding,
  [klayout-tools#12174](https://github.com/2AMLogic/klayout-tools/issues/12174));
  no other compared layer differs.
- `M5.W.3` was unattributed on the baseline stream. Its 962 markers there are
  the same cross-polygon pairs, on straps centred at 24 mod 48 nm
  ([`width-multiples-attested.txt`](width-multiples-attested.txt)).
