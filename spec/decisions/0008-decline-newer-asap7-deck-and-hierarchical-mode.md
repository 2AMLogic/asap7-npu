# 0008: do not adopt the hierarchical-mode ASAP7 DRC deck for item 3 yet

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
the opt-in hierarchical mode (deck `978720e3…`). The runs use its successor on
`main`, `sha256:6368c0a04bb2632bfd3487703d9f3cfb20a21f19e56c0a8e4c3cb057156853aa`
(272 categories, klt `f5b1a5d9465378f753efc7508c77a73b293210f2`), which also
carries the 1 nm database-grid fix of
[klayout-tools#12234](https://github.com/2AMLogic/klayout-tools/pull/12234). Both
modes ran on the stream attested for item 2 (`2490914d…`), one job each on the
batch fleet.

This substitutes for the deck #179 names: `978720e3…` itself was not run. The
successor also moves the engine grid on this 1 nm input to 0.25 nm, so its two
timeouts do not tell how long `978720e3…` takes. That acceptance criterion of
#179 stays open until the substitution is accepted or the named pair is
recorded.

| Record | Deck | Mode | Outcome | Wall | Peak RSS |
|---|---|---|---|---|---|
| [`flat-3`](../../layout/tool-scaling/2026-12-30-drc-8x8-flat-3.json) | `08dba3ee` | flat | finished, 2,369,295 violations | 1,379 s | 10,000,944 KiB |
| [`flat-4`](../../layout/tool-scaling/2026-12-30-drc-8x8-flat-4.json) | `6368c0a0` | flat | did not finish (timeout) | 6,004 s | 9,203,228 KiB |
| [`hierarchical-1`](../../layout/tool-scaling/2026-12-30-drc-8x8-hierarchical-1.json) | `6368c0a0` | hierarchical | did not finish (timeout) | 6,004 s | 9,019,616 KiB |

`flat-3` and `flat-4` differ in deck and klt, so the slowdown is not attributed
to a particular change. No report came out of the two unfinished runs, so
nothing here says what the newer deck counts on this stream, or whether the
hierarchical request ran deep or fell back to flat. The gap is
[klayout-tools#12297](https://github.com/2AMLogic/klayout-tools/issues/12297).

## Why

- The deck did not produce a verdict in either mode, so it cannot grade item 3.
- Its gate-rule fix is not needed for this block's next stream: #175 writes the
  stream at 0.00025 um, and the adopted deck's gate expressions give 0 markers on
  that grid
  ([attribution record](../../layout/drc-attribution/records/2026-12-30-asap7-n8/README.md)).

## Cost of declining

On a 1 nm stream the adopted deck also misses violations of some rules (the list
is in klayout-tools#12234), and it checks nine fewer categories. A clean report
from it must come from a 0.00025 um stream.

## Revisit when

klayout-tools#12297 is resolved, or a run of the newer deck finishes on a
0.00025 um stream.
