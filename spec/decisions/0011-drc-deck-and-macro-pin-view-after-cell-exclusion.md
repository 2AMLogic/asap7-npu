# 0011: after the cell-exclusion route, which deck grades item 3 and what draws the macro pins

- Status: proposed
- Date: 2027-01-02
- Issue: #214
- Proposes two amendments to the [ratified spec](../npu.md), under
  [DRC / LVS acceptance](../npu.md#drc--lvs-acceptance) and
  [On-chip memory](../npu.md#on-chip-memory). Each needs a human decision
  in #223. The current text governs until ratification.

ASAP7 is a predictive PDK and this block is never fabricated. Every count here
is a tool result.

## Decisions proposed

### 1. Adopt the upstream deck and writer for item 3

In **DRC / LVS acceptance**, the first two bullets currently pin deck
`08dba3ee…` (263 categories) and klt `0.7.1.dev1743+g7ee09483b748`. On
ratification, replace the sentence attributing all values to the bring-up
origin and those two bullets with the following text.

> Changes to these ratified values require a decision record. The DRC pins
> come from decision 0011. The LVS pin and options remain those adopted from
> `2AMLogic/asap7-riscv-core@22aa180`.
>
> - DRC deck file hash
>   `sha256:8f7edc4d0b4926d1234bd3d39d54a37a9fddd58779f620707a187453b8b6095d`
>   (272 categories).
> - For DRC, use klt `0.10.19.dev244+g557ca43addf5` at
>   `557ca43addf55c15eb8f47adf80be140e7975fd9` for the deck and report
>   writer. For LVS, retain klt `0.7.1.dev1743+g7ee09483b748`.

This would replace the deck in [0003](0003-adopt-asap7-riscv-core-bring-up.md),
supersede the proposed flat writer in [0007](0007-flat-drc-report-writer.md)
and withdraw the decline in [0009](0009-decline-newer-asap7-deck-and-hierarchical-mode.md).
The [candidate deck definition](../../layout/flow/asap7-drc-deck-8f7edc4d.json)
pins the file, writer requirements and missing rules. The signoff grader
has its own pin. The LVS options stay in force.

Use the flat report for the item 3 citation. The full-chip target remains
zero violations in **both flat and hierarchical** runs. The hierarchical-only
fallback still requires a documented failure to finish flat. Until ratification
the citation stays on the adopted deck. Item 3 is `unmet` under either deck.

### 2. Give the memory bank a pin-only layout view

In **On-chip memory**, replace the first bullet (three views and no internal
layout) with the following text on ratification.

> - Each macro has four views. A parameter table generates the LEF abstract,
>   Liberty timing model and behavioural Verilog model. The fourth view is a
>   GDS generated from the LEF. It contains only the `PIN` → `PORT` → `RECT`
>   metal at the declared coordinates on the corresponding layers, including
>   M3 signal pins and M5 VDD and VSS pins. Exclude obstructions (`OBS`),
>   outlines, vias, internal wiring, devices and bitcells. The macro has no
>   internal layout.

This would extend the three views proposed in [0002](0002-memory-representation.md).
DRC would see the pin metal and its interaction with the route. The **Macros**
limitation under DRC / LVS acceptance still applies. The interior remains a
black box for both checks. Banking, word geometry and timing models stay the same.

### 3. Leave the other markers to the upstream issues below

No waiver, disabled rule or local deck edit is proposed.

## What #214 changed

The avoidance [decision 0008](0008-sdt-active-aux-2-library-cells.md) proposed
was carried out: synthesis and place-and-route exclude the ten masters, the
clock tree uses `BUFx5_ASAP7_75t_R`, and the design was re-routed once at the
klt pin of the route before (`6d58cf55`) and once at `557ca43a`
([records](../../layout/README.md)). The `557ca43a` route is the stream
attested for item 2. Neither stream has an instance of the ten masters.

## What was run

Flat unless marked; one batch-fleet job each, 6,000 s limit (4,800 s for the
hierarchical run). "January 1" is the deck-grid stream of #190, `1bfc7ce3…`;
"attested" is the `557ca43a` route, `fcfc8f6d…`; "previous pin" is the
`6d58cf55` route of the same request, `a495373d…`.

| Record | Stream | Deck | Violations | Wall | Peak RSS |
|---|---|---|---:|---:|---:|
| [`2027-01-01 flat-2`](../../layout/tool-scaling/2027-01-01-drc-8x8-flat-2.json) | January 1 | `08dba3ee` | 9,679 | 1,047 s | 8,216,124 KiB |
| [`2027-01-01 flat-3`](../../layout/tool-scaling/2027-01-01-drc-8x8-flat-3.json) | January 1 | `8f7edc4d` | 9,591 | 1,563 s | 10,303,484 KiB |
| [`2027-01-02 hierarchical-1`](../../layout/tool-scaling/2027-01-02-drc-8x8-hierarchical-1.json) | January 1 | `8f7edc4d`, hierarchical | 1,152 | 1,806 s | 10,406,824 KiB |
| [`2027-01-02 flat-1`](../../layout/tool-scaling/2027-01-02-drc-8x8-flat-1.json) | previous pin | `08dba3ee` | 1,262 | 1,085 s | 8,174,804 KiB |
| [`2027-01-02 flat-2`](../../layout/tool-scaling/2027-01-02-drc-8x8-flat-2.json) | attested | `08dba3ee` | 1,321 | 1,026 s | 8,102,876 KiB |
| [`2027-01-02 flat-3`](../../layout/tool-scaling/2027-01-02-drc-8x8-flat-3.json) | attested | `8f7edc4d` | 1,122 | 1,685 s | 10,286,832 KiB |

Per rule:

| Rule | January 1, `08dba3ee` | January 1, `8f7edc4d` | Attested, `08dba3ee` | Attested, `8f7edc4d` |
|---|---:|---:|---:|---:|
| `SDT.ACTIVE.AUX.2` | 8,465 | 8,465 | 0 | 0 |
| `M5.W.3` | 928 | 0 | 1,054 | 0 |
| `M4.W.3` | 180 | 0 | 165 | 0 |
| `M4.AUX.2` | 60 | 60 | 44 | 44 |
| `M4.AUX.1` | 20 | 20 | 28 | 28 |
| `M1.S.5` | 18 | 18 | 17 | 17 |
| `M3.S.2` | 6 | 6 | 9 | 9 |
| `M3.S.6` | 2 | 2 | 4 | 4 |
| `V3.M4.AUX.2` | not in the deck | 1,020 | not in the deck | 1,020 |
| **Total** | **9,679** | **9,591** | **1,321** | **1,122** |

The previous-pin stream under `08dba3ee`: 1,262 (`M5.W.3` 994, `M4.W.3` 167,
`M4.AUX.2` 40, `M4.AUX.1` 32, `M1.S.5` 22, `M3.S.2` 5, `M3.S.6` 2). No rule
fails on the new streams that did not fail on the January 1 stream under the
same deck; four counts are higher on the attested stream (`M5.W.3`,
`M4.AUX.1`, `M3.S.2`, `M3.S.6`), and the attribution record accounts for each.

## Each rule, and where it goes

| Rule | Cause | Confirmed by | Disposition |
|---|---|---|---|
| `SDT.ACTIVE.AUX.2` | ten library masters, five of them placed | 0 markers once none is placed | cleared by the flow change |
| `M4.W.3`, `M5.W.3` | the adopted deck pairs the edges of two polygons | 0 markers on both streams with the deck that checks inside one polygon | decision 1; [klayout-tools#7226](https://github.com/2AMLogic/klayout-tools/issues/7226), closed |
| `M4.AUX.1`, `M4.AUX.2` | router V3/V4 stacks off the M4 track | the DEF: 11 points on the attested route, 15 on January 1 | [klayout-tools#12571](https://github.com/2AMLogic/klayout-tools/issues/12571), open |
| `M1.S.5` | a V1 landing pad beside the foot of one master's pin | a single-cell reproducer | [klayout-tools#12600](https://github.com/2AMLogic/klayout-tools/issues/12600), open |
| `M3.S.2`, `M3.S.6` | V3 landing pads on omitted bank pins account for all 13 markers on the attested stream and 7 of 8 on January 1 | Adding the pin rectangles in memory clears the 13 markers in the [M3 check](#the-macro-pin-view) | Decision 2 and [klayout-tools#12594](https://github.com/2AMLogic/klayout-tools/issues/12594), open. One January 1 pad lies away from any bank |
| `V3.M4.AUX.2` (`8f7edc4d` only) | the power grid's M3-M5 stack pads are taller than the V3 | the drawn shapes under each of the 510 V3 | [klayout-tools#12601](https://github.com/2AMLogic/klayout-tools/issues/12601), open |

The evidence for each row is in the
[attribution record](../../layout/drc-attribution/records/2027-01-02-cell-exclusion-asap7-n8/README.md).

## Why adopt the deck

- **It finishes.** Decision 0009 declined the newer decks because none
  finished on the 1 nm stream, and named a finished run on a 0.00025 um stream
  as the condition to revisit. Three runs of `8f7edc4d` have now finished on
  such streams.
- **It corrects the width check.** The adopted expression pairs edges of
  separate polygons. None of the 1,219 `W.3` markers on the attested stream
  measures the width of one polygon
  ([width log](../../layout/drc-attribution/records/2027-01-02-cell-exclusion-asap7-n8/width-multiples.txt)).
  The new expression checks width within each polygon. The layout is identical
  in the two runs.
- **It adds five previously missing checks.** Comparing `coverage.rule_categories`
  in the [adopted](../../layout/tool-scaling/2027-01-02-drc-8x8-flat-2.report.json)
  and [candidate](../../layout/tool-scaling/2027-01-02-drc-8x8-flat-3.report.json)
  reports gives nine additions and no removals. Five come off the missing
  list, reducing it from 67 to 62. They are `V0.M1.EN.1`, `V1.M1.EN.1`,
  `V1.M2.EN.2`, `V2.M3.EN.2` and `V3.M4.AUX.2`. The last reports 1,020
  violations on each stream checked with this deck.
- **Four additions are assumptions.** The
  [deck](https://github.com/2AMLogic/klayout-tools/blob/557ca43addf55c15eb8f47adf80be140e7975fd9/src/klayout_tools/decks/asap7.drc#L499-L523)
  labels `THICKOX.ACTIVE.EN`, `THICKOX.S`, `THICKOX.GATE.L` and
  `THICKOX.ACTIVE.W` as assumed. They add no design rule manual coverage.

### Why this klt pin

The [proposed decision 0026 in asap7-riscv-core](https://github.com/2AMLogic/asap7-riscv-core/blob/b91630101d2a58b548f363ca58be46812912930b/spec/decisions/0026-pin-klt-0-10-18-and-asap7-drc-deck.md)
uses the same deck hash through release 0.10.18 (`1878a840`). Here the
development build `557ca43a` produced the attested route and all three
`8f7edc4d` reports. Pinning that build keeps the writer identical to the
one used for these comparisons. We have no comparison of the two writers
on this block.

## Cost of adopting

- About 1.5 to 1.6 times the wall time and 2 GiB more memory than the adopted
  deck: 1,563 s against 1,047 s and 10.30 against 8.22 million KiB on the
  January 1 stream, 1,685 s against 1,026 s and 10.29 against 8.10 million KiB
  on the attested stream.
- The report writer changes with the deck: klt `557ca43a` in place of
  `1b91a1d1`, which [decision 0007](0007-flat-drc-report-writer.md) proposed.
  Adopting the deck means adopting its writer for item 3.

## Hierarchical mode

After adoption, run both modes on the same attested stream as called for
in 0007. Publish both scaling records, including actual mode and any rules
evaluated flat. The only completed hierarchical run here used the earlier
January 1 deck-grid stream. Its [report](../../layout/tool-scaling/2027-01-02-drc-8x8-hierarchical-1.report.json)
names 13 rules evaluated flat. It took 1,806 s against 1,563 s flat.

Only `SDT.ACTIVE.AUX.2` differs from the [flat report](../../layout/tool-scaling/2027-01-01-drc-8x8-flat-3.report.json).
The hierarchical report includes all 26 entries for this rule despite the
overall serialization cap. They are cell-local edges in eight reported cells,
including three `$VAR1` variants. Summing each entry's `placement_count`
recovers the flat count.

| Master | Edges per variant | Placements (base + variant where present) | Flat occurrences |
|---|---:|---:|---:|
| `AO33x2` | 6 | 1 | 6 |
| `BUFx2` | 2 | 2 | 4 |
| `BUFx4` | 2 | 505 + 463 | 1,936 |
| `BUFx4f` | 2 | 30 + 47 | 154 |
| `OAI22xp33` | 5 | 659 + 614 | 6,365 |
| **Total** | | **2,321** | **8,465** |

The [record test](../../layout/flow/tests/test-drc-record.py) checks this
reconciliation. Keep each report's own counts. The smaller hierarchical
total gives no evidence of fewer violations.

## The macro pin view

Seven of the eight M3 markers on the January 1 stream, and all thirteen on the
attested stream, are at a V3 pad on a bank pin stub absent from the stream.
Drawing the 18 × 576 nm pin makes the pad part of a long shape in the
[synthetic example](../../layout/drc-attribution/macro_pin_pad.py).

The [block M3 check](../../layout/drc-attribution/records/2027-01-02-bank-m3-asap7-n8/README.md)
reproduced all thirteen marker boxes on the attested stream. Merging 492
placed LEF pin rectangles into M3 in memory took `M3.S.2` from 9 to 0 and
`M3.S.6` from 4 to 0. `M3.S.5`, 18 nm spacing and 18 nm width stayed at 0.
This geometry check leaves the stream unchanged. It says nothing about M5
supply pins, connectivity or a full-deck result. If decision 2 is ratified,
generate the fourth view, supply it through `macros[].gds`, re-route and
check the resulting stream.

## Not established

- Which change between klt `6d58cf55` and `557ca43a` makes the two routes of
  one request differ.
- Whether upstream will repair the power stacks, the pin-notch pads or the
  off-track router stacks; all three issues are open.
- Predicted timing on the new route is from estimated parasitics only.

## Revisit when

- any of klayout-tools#12571, #12594, #12600, #12601 closes: re-route at the
  fixed pin and rerun both decks;
- a human declines decision 1: item 3 then needs the `W.3` markers of the
  adopted deck resolved some other way, and none is known here.
