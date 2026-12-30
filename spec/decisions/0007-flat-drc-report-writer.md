# 0007: writer for the flat 8 × 8 DRC record

- Status: proposed
- Date: 2026-12-30
- Issue: #24, with item 3 follow-up in #179
- Affects the DRC writer pin in the DRC / LVS acceptance section of [the ratified spec](../npu.md)

## Decision proposed

Use `klayout-tools@1b91a1d15f443eec46f0f42506c2b3ff4dcd9fcf` (0.10.15)
to write the flat DRC report on the routed 8 × 8 stream. Take the deck file
from the ratified revision `7ee09483b74867a47a05eb353015c2cf5ca33ef3` and
verify its SHA-256, `08dba3ee047a3ec68b3cd761f982809c62a0d128b8d34ef4e76a28f61221aa6a`,
before running its 263 rule categories. The batch runner checks the writer
against `layout/flow/batch-drc-requirements.txt`. The signoff workflow pins its
grader separately.

Keeping the 263-category deck makes this a writer change within the ratified
DRC scope. The ASAP7 bring-up origin adopted the 272-category `82a03bff…`
deck in its decision 0022. That deck is bundled with the proposed writer
and accounts for the grader's `deck_drift: stale` on this citation. Its
adoption here needs a separate decision because it changes rule coverage.
[Origin decision 0022](https://github.com/2AMLogic/asap7-riscv-core/blob/14a2dcb7b4584c820f5b8bdc3b51f3c77009ea76/spec/decisions/0022-pin-klt-0-10-0-and-ratify-asap7-drc-deck.md)

The earlier writer serializes every marker. Version 0.10.15 can serialize the
first 1,000 with `--max-violations 1000` and retain the full per-rule counts
and total. Its `--portable-paths` option lets another checkout verify the
cited stream. These options make the report small enough to inspect and
commit. [Writer options at the proposed revision](https://github.com/2AMLogic/klayout-tools/blob/1b91a1d15f443eec46f0f42506c2b3ff4dcd9fcf/src/klayout_tools/cli/parsers/drc.py)

## Evidence and scope

The [flat report](../../layout/tool-scaling/2026-12-30-drc-8x8-flat-1.report.json)
identifies the writer commit, the adopted deck hash and the item 2 stream.
It records 2,369,295 violations and item 3 grades `unmet / check_failed`.
KLayout 0.30.12 ran the deck. The writer reports a version mismatch with its
tested KLayout 0.30.14. The counts are provisional pending comparison with
the ratified writer.

The 1,000 serialized markers are all `GATE.S.1`; the other 14 rules have
counts and no locations. The gate counts also depend on the database grid.
With this writer, deck and KLayout 0.30.12, two 20 nm gates at the specified
54 nm pitch give one `GATE.S.1` and two `GATE.S.3` hits on a 1 nm grid, the
stream's grid, and no gate hits on a 0.25 nm grid. The effect on the
full-chip `GATE.S.3` count is unmeasured. The follow-up in #179 has to
establish it.
[Upstream reproducer](https://github.com/2AMLogic/klayout-tools/issues/12232)

The ratified writer for DRC acceptance is `7ee09483b748` until a human
accepts this change. The failing run can be cited and preserved under the
tool-scaling protocol. A future clean claim needs an accepted writer, a clean
full-chip report, and the coverage and waiver disclosures in the spec. This
proposal concerns only the flat DRC writer.

The adopted deck runs flat. Upstream implemented hierarchical execution in
a later deck (`978720e3da241aa40d3aa68af599ef98532aaf8cfad6ba6c6398b5e1b900cb91`).
The item 3 follow-up tracks the decision on adopting that deck and its writer.
After adoption, run flat and hierarchical DRC on the same attested stream
with that deck and publish both tool-scaling records. The report's
`deck_execution` fields identify the actual mode and rules evaluated flat.
[Upstream implementation](https://github.com/2AMLogic/klayout-tools/pull/12149) ·
[Item 3 follow-up](https://github.com/2AMLogic/asap7-npu/issues/179)
