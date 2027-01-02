# 0011: after the cell-exclusion route, which deck grades item 3 and what draws the macro pins

- Status: proposed
- Date: 2027-01-02
- Issue: #214
- Affects the DRC deck of [decision 0003](0003-adopt-asap7-riscv-core-bring-up.md),
  the decline in [decision 0009](0009-decline-newer-asap7-deck-and-hierarchical-mode.md)
  and the memory representation of [decision 0002](0002-memory-representation.md).
  None of them changes until a human ratifies this record. The ratified spec
  does not change.

ASAP7 is a predictive PDK and this block is never fabricated. Every count here
is a tool result.

## Decisions proposed

1. **Adopt the upstream deck
   `sha256:8f7edc4d0b4926d1234bd3d39d54a37a9fddd58779f620707a187453b8b6095d`**
   (272 rule categories, klt `557ca43addf55c15eb8f47adf80be140e7975fd9`,
   [`flow/asap7-drc-deck-8f7edc4d.json`](../../layout/flow/asap7-drc-deck-8f7edc4d.json))
   for item 3, run flat, in place of `08dba3ee…` (263 categories). This
   withdraws the decline proposed in decision 0009.
2. **Give the memory bank a pin-only layout view**, so the stream draws the
   bank's pin rectangles. Today the bank is an empty cell and a via pad on one
   of its pins stands alone. The view would hold pin shapes only: no bitcell,
   no internals, still the abstract macro of decision 0002.
3. **Leave the other markers to the upstream issues below.** No waiver, no
   disabled rule and no local deck edit is proposed.

Until 1 is ratified, item 3 stays cited on the adopted deck's report of the
attested stream. Item 3 is `unmet` under either deck.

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
| `M3.S.2`, `M3.S.6` | V3 landing pads on a bank pin the stream does not draw: all 13 markers on the attested stream, 7 of 8 on January 1 | synthetic shapes: drawing the pin clears both. Not tried on the block | decision 2; [klayout-tools#12594](https://github.com/2AMLogic/klayout-tools/issues/12594), open. A pad away from a bank (one on January 1) is not cleared by it |
| `V3.M4.AUX.2` (`8f7edc4d` only) | the power grid's M3-M5 stack pads are taller than the V3 | the drawn shapes under each of the 510 V3 | [klayout-tools#12601](https://github.com/2AMLogic/klayout-tools/issues/12601), open |

The evidence for each row is in the
[attribution record](../../layout/drc-attribution/records/2027-01-02-cell-exclusion-asap7-n8/README.md).

## Why adopt the deck

- **It finishes.** Decision 0009 declined the newer decks because none
  finished on the 1 nm stream, and named a finished run on a 0.00025 um stream
  as the condition to revisit. Three runs of `8f7edc4d` have now finished on
  such streams.
- **It removes a deck defect, not a layout defect.** None of the `W.3` markers
  of the adopted deck is the width of one polygon
  ([January 1 attribution](../../layout/drc-attribution/records/2027-01-01-deck-grid-asap7-n8/README.md));
  upstream fixed the expression.
- **It is the stricter deck on what remains.** It checks nine more
  categories, and one of them, `V3.M4.AUX.2`, fails 1,020 times on every
  stream here. Adopting it trades one set of markers for another; it does not
  bring item 3 closer to `met` by count.
- The attested route was made at the klt pin that ships this deck.

## Cost of adopting

- About 1.5 to 1.6 times the wall time and 2 GiB more memory than the adopted
  deck: 1,563 s against 1,047 s and 10.30 against 8.22 million KiB on the
  January 1 stream, 1,685 s against 1,026 s and 10.29 against 8.10 million KiB
  on the attested stream.
- The report writer changes with the deck: klt `557ca43a` in place of
  `1b91a1d1`, which [decision 0007](0007-flat-drc-report-writer.md) proposed.
  Adopting the deck means adopting its writer for item 3.
- 62 rules stay declared unmodelled, against the adopted deck's 67; the five
  that left the list are `V0.M1.EN.1`, `V1.M1.EN.1`, `V1.M2.EN.2`,
  `V2.M3.EN.2` and `V3.M4.AUX.2`.

## Hierarchical mode

Not proposed. On the January 1 stream the hierarchical run finished, in 1,806 s
against the flat run's 1,563 s, at about the same memory (10.41 against 10.30
million KiB). Its counts equal the flat
run's for every rule but one: `SDT.ACTIVE.AUX.2` is 26 where flat is 8,465,
so the mode does not count a marker inside a cell once per placement; how it
does count was not traced. A hierarchical count is therefore not comparable
with the flat records, and the run was not faster. One run; the mode is confirmed by the deck's
own output (`asap7 execution_mode: hierarchical`).

## The macro pin view

Seven of the eight M3 markers on the January 1 stream, and all thirteen on the
attested stream, are at a V3 pad on a bank pin stub that is not in the stream. With the 18 x 576 nm pin drawn, the pad is part of
a long shape and neither rule fires on synthetic shapes of the measured sizes
([`macro_pin_pad.py`](../../layout/drc-attribution/macro_pin_pad.py)). This has
not been tried on the block. `klt place-and-route` accepts a layout view per
macro (`macros[].gds`); generating one from the LEF's pin rectangles is the
follow-up's work.

It changes what decision 0002 commits to the stream, so it needs its own
ratification. It also changes what DRC sees inside the bank outline from
nothing to pin metal; the bank's interior stays unchecked (decision 0002's
black-box limitation is unchanged).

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
