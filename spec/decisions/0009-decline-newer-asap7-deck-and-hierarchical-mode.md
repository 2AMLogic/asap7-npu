# 0009: do not adopt the hierarchical-mode ASAP7 DRC deck for item 3 yet

- Status: proposed
- Date: 2026-12-30
- Issue: #179
- Affects the DRC deck of [decision 0003](0003-adopt-asap7-riscv-core-bring-up.md)
  and the DRC / LVS acceptance section of [the ratified spec](../npu.md).
  Neither changes.

## Decision proposed

Decline the newer deck, including its hierarchical execution mode. Item 3 stays
on `sha256:08dba3ee047a3ec68b3cd761f982809c62a0d128b8d34ef4e76a28f61221aa6a`
(263 rule categories), run flat.

## What was tried

[klayout-tools#12149](https://github.com/2AMLogic/klayout-tools/pull/12149) added
the opt-in hierarchical mode in deck
`sha256:978720e3da241aa40d3aa68af599ef98532aaf8cfad6ba6c6398b5e1b900cb91`
(272 categories, klt `4df0d40059ab7340116dc1d6884e8095f8c8f7a2`), the deck #179
names. Its successor `6368c0a0…` (klt `f5b1a5d9…`) adds the 1 nm database-grid
fix of
[klayout-tools#12234](https://github.com/2AMLogic/klayout-tools/pull/12234).
Each deck was run with flat and with hierarchical mode requested on the stream
attested for item 2 (`2490914d…`), one job each on the batch fleet, with a
6,000 s limit. Which mode the deck executed is confirmed for `hierarchical-2`
only among the hierarchical requests.

| Record | Deck | Requested mode | Outcome | Wall | Peak RSS |
|---|---|---|---|---|---|
| [`flat-3`](../../layout/tool-scaling/2026-12-30-drc-8x8-flat-3.json) | `08dba3ee` | flat | finished, 2,369,295 violations | 1,379 s | 10,000,944 KiB |
| [`flat-5`](../../layout/tool-scaling/2026-12-30-drc-8x8-flat-5.json) | `978720e3` | flat | did not finish (timeout) | 6,004 s | 10,226,520 KiB |
| [`hierarchical-2`](../../layout/tool-scaling/2026-12-30-drc-8x8-hierarchical-2.json) | `978720e3` | hierarchical | did not finish (timeout) | 6,004 s | 8,985,916 KiB |
| [`flat-4`](../../layout/tool-scaling/2026-12-30-drc-8x8-flat-4.json) | `6368c0a0` | flat | did not finish (timeout) | 6,004 s | 9,203,228 KiB |
| [`hierarchical-1`](../../layout/tool-scaling/2026-12-30-drc-8x8-hierarchical-1.json) | `6368c0a0` | hierarchical | did not finish (timeout) | 6,004 s | 9,019,616 KiB |

What the named pair showed:

- Neither mode finished, so there is no violation count and no comparison of
  flat with hierarchical results.
- `hierarchical-2` did run hierarchically: the deck printed
  `asap7 execution_mode: hierarchical` before the limit
  ([deck stdout](../../layout/tool-scaling/2026-12-30-drc-8x8-hierarchical-2.deck-stdout.txt)).
  Hierarchical mode did not bring the run under the limit.
- `978720e3…` predates the grid fix, so the fix is not needed to produce a
  slowdown past 6,000 s. Which change does is not established here.
- `hierarchical-1` kept no deck output, so whether it ran deep or fell back to
  flat is not established.

`flat-3` differs from the other runs in deck and klt. The gap is
[klayout-tools#12297](https://github.com/2AMLogic/klayout-tools/issues/12297).

## Why

- Neither newer deck produced a verdict in either mode, so neither can grade
  item 3.
- The successor's gate-rule fix is not needed for this block's next stream:
  #175 writes the stream at 0.00025 um, and the adopted deck's gate expressions
  give 0 markers on that grid
  ([attribution record](../../layout/drc-attribution/records/2026-12-30-asap7-n8/README.md)).

## Cost of declining

On a 1 nm stream the adopted deck also misses violations of some rules (the list
is in klayout-tools#12234), and it checks nine fewer categories. A clean report
from it must come from a 0.00025 um stream.

## Revisit when

klayout-tools#12297 is resolved, or a run of a newer deck finishes on a
0.00025 um stream.

## The revisit condition was met (2027-01-02, #214)

Added after the record was written; the status above is unchanged.

A later deck, `8f7edc4d…` at klt `557ca43a`, finished on 0.00025 um streams,
flat and hierarchical
([`2027-01-01 flat-3`](../../layout/tool-scaling/2027-01-01-drc-8x8-flat-3.json),
[`2027-01-02 hierarchical-1`](../../layout/tool-scaling/2027-01-02-drc-8x8-hierarchical-1.json)).
klayout-tools#12297 is closed.
[Decision 0011](0011-drc-deck-and-macro-pin-view-after-cell-exclusion.md)
proposes adopting that deck, flat, and withdrawing this decline.
