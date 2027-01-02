# 2027-01-02 attribution of the DRC markers before and after the cell-exclusion route, `ARRAY_N = 8`

Append-only record. Tool results against a predictive model (ASAP7), not
measurements; the block is never fabricated. It explains six flat or
hierarchical `klt drc` runs on three streams (#214). The logs here are
diagnostics on layer subsets, on one library cell or on made-up shapes, **not**
DRC verdicts.

## The streams, decks and reports

| Name here | Route record | Stream sha256 | Log suffix |
|---|---|---|---|
| January 1 | [`2027-01-01-deck-grid-asap7-n8`](../../../records/2027-01-01-deck-grid-asap7-n8/README.md), merged in #190, attested until #214 | `1bfc7ce31ab0eddfdeec49eed57fa421287662e5f68438d0326d222fc9da47a1` | `-deck-grid` |
| attested | [`2027-01-01-cell-exclusion-asap7-n8`](../../../records/2027-01-01-cell-exclusion-asap7-n8/README.md), klt `557ca43a` | `fcfc8f6d3d38d4e0158aa473a0378ff26d1ced402237ac99352e776eae61304f` | none |
| previous pin | [`2027-01-01-cell-exclusion-6d58cf55-asap7-n8`](../../../records/2027-01-01-cell-exclusion-6d58cf55-asap7-n8/README.md), klt `6d58cf55` | `a495373d259e958224bd4524ef13fae9783b7b5f0bb3c878f89175193809907f` | `-6d58cf55` |

All three are 0.00025 um per database unit. Two decks: the adopted
`sha256:08dba3ee047a3ec68b3cd761f982809c62a0d128b8d34ef4e76a28f61221aa6a`
(263 categories, decision 0003) and the upstream
`sha256:8f7edc4d0b4926d1234bd3d39d54a37a9fddd58779f620707a187453b8b6095d`
(272 categories, klt `557ca43a`).

| Report | Stream | Deck | `violation_count` | Wall | Peak RSS |
|---|---|---|---:|---:|---:|
| [`2027-01-01 flat-2`](../../../tool-scaling/2027-01-01-drc-8x8-flat-2.report.json) | January 1 | `08dba3ee` | 9,679 | 1,047.38 s | 8,216,124 KiB |
| [`2027-01-01 flat-3`](../../../tool-scaling/2027-01-01-drc-8x8-flat-3.report.json) | January 1 | `8f7edc4d` | 9,591 | 1,562.72 s | 10,303,484 KiB |
| [`2027-01-02 hierarchical-1`](../../../tool-scaling/2027-01-02-drc-8x8-hierarchical-1.report.json) | January 1 | `8f7edc4d`, hierarchical | 1,152 | 1,806.35 s | 10,406,824 KiB |
| [`2027-01-02 flat-1`](../../../tool-scaling/2027-01-02-drc-8x8-flat-1.report.json) | previous pin | `08dba3ee` | 1,262 | 1,085.42 s | 8,174,804 KiB |
| [`2027-01-02 flat-2`](../../../tool-scaling/2027-01-02-drc-8x8-flat-2.report.json) | attested | `08dba3ee` | 1,321 | 1,026.04 s | 8,102,876 KiB |
| [`2027-01-02 flat-3`](../../../tool-scaling/2027-01-02-drc-8x8-flat-3.report.json) | attested | `8f7edc4d` | 1,122 | 1,685.36 s | 10,286,832 KiB |

Every run finished with `status: violations`, 0 waivers, no skipped rule and
no deck edit. Each report's `violation_count` equals the sum of its
`rule_counts` and the `violations` of its tool-scaling record.

## The January 1 table, reconciled

The table #214 opens with is `2027-01-01 flat-2`'s `rule_counts`:

| Rule | `rule_counts` | Cause | Standing |
|---|---:|---|---|
| `SDT.ACTIVE.AUX.2` | 8,465 | library cells | **confirmed**: 0 once none of the ten masters is placed |
| `M5.W.3` | 928 | the adopted deck pairs two polygons | **confirmed**: 0 with the deck that checks inside one polygon, same stream |
| `M4.W.3` | 180 | the same | **confirmed**, the same way |
| `M4.AUX.2` | 60 | 15 router V3/V4 stacks off the M4 track | **confirmed** from the DEF (#190's record); not cleared |
| `M4.AUX.1` | 20 | the same stacks | **confirmed**; not cleared |
| `M1.S.5` | 18 | a V1 landing pad beside the foot of one master's pin | **confirmed** on the stream and on one cell alone; not cleared |
| `M3.S.2` | 6 | a V3 landing pad beside a wire; 5 of 6 on a bank pin the stream does not draw | geometry **confirmed**; the remedy is shown on made-up shapes only |
| `M3.S.6` | 2 | one place: a V3 pad on a bank pin and a V2 pad on the next track, corners 18.75 nm apart | geometry **confirmed**; the remedy is shown on made-up shapes only |
| **Sum** | **9,679** | | equals `violation_count` |

## Per rule, across the streams

| Rule | January 1, `08dba3ee` | January 1, `8f7edc4d` | Previous pin, `08dba3ee` | Attested, `08dba3ee` | Attested, `8f7edc4d` |
|---|---:|---:|---:|---:|---:|
| `SDT.ACTIVE.AUX.2` | 8,465 | 8,465 | 0 | 0 | 0 |
| `M5.W.3` | 928 | 0 | 994 | 1,054 | 0 |
| `M4.W.3` | 180 | 0 | 167 | 165 | 0 |
| `M4.AUX.2` | 60 | 60 | 40 | 44 | 44 |
| `M4.AUX.1` | 20 | 20 | 32 | 28 | 28 |
| `M1.S.5` | 18 | 18 | 22 | 17 | 17 |
| `M3.S.2` | 6 | 6 | 5 | 9 | 9 |
| `M3.S.6` | 2 | 2 | 2 | 4 | 4 |
| `V3.M4.AUX.2` | not in the deck | 1,020 | not in the deck | not in the deck | 1,020 |
| **Total** | **9,679** | **9,591** | **1,262** | **1,321** | **1,122** |

The hierarchical run on the January 1 stream has the `8f7edc4d` flat counts
for every rule except `SDT.ACTIVE.AUX.2`, which is 26 where flat is 8,465: the
mode does not count a marker inside a cell once per placement. The ten
masters' edges number 23 (`sdt-cell-counts.txt`), so 26 is not one per master
edge either; how the mode counts was not traced.

## Evidence for each cause

### `SDT.ACTIVE.AUX.2`: cleared

The ten masters of decision 0008 are excluded in synthesis and in
place-and-route. [`sdt-cell-counts.txt`](sdt-cell-counts.txt) and
[`sdt-cell-counts-6d58cf55.txt`](sdt-cell-counts-6d58cf55.txt)
(`studies/sdt-aux2-cell-counts.py`): `total: 0`, 0 DEF instances of the ten
masters, on both new streams. All three flat runs of those streams report no
`SDT.ACTIVE.AUX.2` marker.

### `M4.W.3`, `M5.W.3`: the adopted deck, not the layout

On the January 1 stream the only counts that differ between the two decks are
these two rules (1,108 markers, both 0 under `8f7edc4d`) and the rule the newer
deck adds. On the attested stream the adopted deck counts 1,219 and the newer
deck 0. [`width-multiples.txt`](width-multiples.txt) and
[`width-multiples-6d58cf55.txt`](width-multiples-6d58cf55.txt) reproduce the
adopted deck's counts (165 and 1,054; 167 and 994) and report
`inside_one_polygon=0` for every width group: no marker is the width of one
polygon. The cause upstream is
[klayout-tools#7226](https://github.com/2AMLogic/klayout-tools/issues/7226),
closed.

`M5.W.3` is 126 higher on the attested stream than on January 1. The rule
pairs a strap edge with the far edge of a separate wire, so its count follows
where the router put M5 wires near the straps; the route is a different one.
None of the 1,054 is inside one polygon.

### `M4.AUX.1`, `M4.AUX.2`: router stacks off the M4 track

[`def-offtrack-m4.txt`](def-offtrack-m4.txt): 11 points in the attested
route's DEF where a V3 and a V4 are stacked at a y that is not an M4 track
(4 points 12 nm past a track, 4 at 24 nm, 3 at 36 nm), each with the router's
own 61 nm M4 patch; all 41,450 M4 wires and the other 6,332 patches are on
track. [`def-offtrack-m4-6d58cf55.txt`](def-offtrack-m4-6d58cf55.txt): 10
points on the previous-pin route. January 1 had 15.

Each point carries 4 `M4.AUX.2` markers: 44 = 4 x 11, 40 = 4 x 10, 60 = 4 x 15.
`M4.AUX.1` is raised only by the points 12 or 36 nm past a track, 4 markers
each ([`m4-residues.txt`](m4-residues.txt): 28 markers on 7 polygons;
[`m4-residues-6d58cf55.txt`](m4-residues-6d58cf55.txt): 32 on 8). So
`M4.AUX.1` rose from 20 to 28 while the number of points fell from 15 to 11:
more of the points are a quarter pitch off. `m4_grid_repair` reports the same
11 and 10 as `left`. Open upstream:
[klayout-tools#12571](https://github.com/2AMLogic/klayout-tools/issues/12571).

### `M1.S.5`: a V1 pad re-entering the notch of one pin

[`tip-marker-edges.txt`](tip-marker-edges.txt),
[`tip-marker-edges-6d58cf55.txt`](tip-marker-edges-6d58cf55.txt) and
[`tip-marker-edges-deck-grid.txt`](tip-marker-edges-deck-grid.txt) take every
`M1.S.5`, `M3.S.2` and `M3.S.6` marker in a report and print the two edges
that raise it and the shapes they belong to. All 30, 29 and 26 markers are
reproduced from the stream.

Every `M1.S.5` marker (17, 22, 18) is the same pair: the 31 nm foot edge of
the `AO21x2_ASAP7_75t_R` pin polygon (103 x 205 nm) and an 8 nm edge left by a
`VIA_VIA12` pad of 18 x 22 nm, 21 nm apart where the rule needs 31.
[`tip-marker-cells.txt`](tip-marker-cells.txt) names the instance under each.

[`pin-notch-pad.txt`](pin-notch-pad.txt) (`pin_notch_pad.py`) is the cell
alone, read from the PDK's library stream: 0 markers; with one 18 x 22 nm box
on the pad's row, 1 marker at four of five x positions and 0 once the box is
past the pin's arm. So the cell is clean and the pad placement makes the
marker. klt `557ca43a` carries the repair of klayout-tools#12102, and the
count did not go to 0. Filed:
[klayout-tools#12600](https://github.com/2AMLogic/klayout-tools/issues/12600).

### `M3.S.2`, `M3.S.6`: V3 pads on bank pins the stream does not draw

The memory bank is an empty cell in the stream (decision 0002), so its M3 pin
stubs, 18 x 576 nm in the LEF, are not drawn. A `VIA_VIA34` landing pad on a
stub is then an 18 x 34 nm shape by itself.

- `M3.S.2` (9 attested, 5 previous pin, 6 January 1): the pad's 34 nm edge is
  18 nm from a long M3 edge on the next track, where the rule needs 25. On
  the attested stream all 9 pads are on a bank pin; previous pin 5 of 5;
  January 1 5 of 6, the sixth being a pad beside a wire away from any bank.
- `M3.S.6` (4 attested, 2 and 2): two places on the attested stream, two
  markers each. One is a bank-pin pad and a `VIA_VIA23` pad on the next
  track, corners 18.75 nm apart; the other a bank-pin pad and the end of a
  top-level M3 box, 19.75 nm apart. The rule needs 20.

[`macro-pin-pad.txt`](macro-pin-pad.txt) (`macro_pin_pad.py`), made-up shapes
of those sizes: the pad and a passing wire give `M3.S.2` = 1, and 0 with the
pin rectangle drawn; the pad and a wire end give `M3.S.6` = 2, and 0 with the
pin rectangle. This was not tried on the block. Filed:
[klayout-tools#12594](https://github.com/2AMLogic/klayout-tools/issues/12594).
[Decision 0011](../../../../spec/decisions/0011-drc-deck-and-macro-pin-view-after-cell-exclusion.md)
proposes a pin-only view of the bank.

The rise from 8 to 13 follows how many pads the router put beside a
neighbouring wire at the bank edge; it is a different route.

### `V3.M4.AUX.2`: the power grid's M3-M5 stack pads (newer deck only)

[`v3-m4-width.txt`](v3-m4-width.txt),
[`v3-m4-width-6d58cf55.txt`](v3-m4-width-6d58cf55.txt) and
[`v3-m4-width-deck-grid.txt`](v3-m4-width-deck-grid.txt) evaluate the newer
deck's expression: 1,020 markers on 510 of 87,929 V3 on the attested stream,
and 1,020 on 510 on the other two. Under each flagged V3 (18 x 24 nm) the
stream has the two via pads, level with the V3, and a top-level M4 box 46 nm
tall that starts 11 nm below it; the merged M4 is 72 nm tall, 24 nm past the
V3 on each side. [`track-offsets.txt`](track-offsets.txt) counts 510 top-level
M4 shapes 46 nm across the track and 1,020 that are 13 nm across, which fits
the pad and the two patches of `m4_grid_repair` (510 `repaired`, 1,020
patches). The rule
wants the M4 exactly as tall as the V3 there. Filed:
[klayout-tools#12601](https://github.com/2AMLogic/klayout-tools/issues/12601).

## What these do not establish

- Whether a pin-only bank view clears the M3 markers on the block.
- Whether the `V3.M4.AUX.2` stacks are the same 510 that `m4_grid_repair`
  repaired, coordinate by coordinate; the counts and sizes agree.
- Why the two klt pins place a different design from one request.
- How hierarchical mode arrives at 26 for `SDT.ACTIVE.AUX.2`.
- Anything about the 62 rules the newer deck declares unmodelled (67 for the
  adopted deck), or about the inside of the memory banks.

## Inputs and tools

KLayout application 0.30.12 and Python 3 on the dispatch worker; no `klt` run.
Hashes of every input and script: [`inputs-scripts.txt`](inputs-scripts.txt),
[`inputs.txt`](inputs.txt), [`inputs-6d58cf55.txt`](inputs-6d58cf55.txt). The
library stream is `asap7sc7p5t_28_R_220121a.gds`, sha256 `f43d5b33…`, from
the pinned PDK and not committed.

```
layout/drc-attribution/run-stream.sh layout/records/2027-01-01-cell-exclusion-asap7-n8/npu_top.gds.gz <out dir>
layout/drc-attribution/run-stream.sh layout/records/2027-01-01-cell-exclusion-6d58cf55-asap7-n8/npu_top.gds.gz <out dir> -6d58cf55
klayout -b -r layout/drc-attribution/tip_marker_edges.py -rd input=<stream.gds> -rd report=<klt drc report.json> \
    -rd lef=layout/macros/npu_sram_bank.lef -rd request=<route request.json>
klayout -b -r layout/drc-attribution/v3_m4_width.py -rd input=<stream.gds>
klayout -b -r layout/drc-attribution/macro_pin_pad.py
klayout -b -r layout/drc-attribution/pin_notch_pad.py -rd lib=<asap7sc7p5t_28_R_220121a.gds>
python3 -I layout/drc-attribution/def_offtrack_m4.py <route record>/npu_top.def.gz
```
