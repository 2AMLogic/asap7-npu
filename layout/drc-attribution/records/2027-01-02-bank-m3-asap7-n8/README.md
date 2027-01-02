# 2027-01-02 bank pin geometry on the 8 × 8 cell-exclusion route

All 13 M3 markers disappear when the four banks' M3 pin rectangles are
included in the geometry check. This append-only diagnostic supports
[proposed decision 0011](../../../../spec/decisions/0011-drc-deck-and-macro-pin-view-after-cell-exclusion.md).
ASAP7 is a predictive PDK. These are tool results.

The [script](../../check_bank_m3.py) reads layer 30/0 across the
[recorded GDS](../../../records/2027-01-01-cell-exclusion-asap7-n8/)
on its 0.25 nm grid. Before adding pins it reproduces the counts and every
marker box for `M3.S.2` (9) and `M3.S.6` (4) in the
[flat report](../../../tool-scaling/2027-01-02-drc-8x8-flat-2.report.json).
It then places the 123 `M3.PIN` rectangles from the
[bank LEF](../../../macros/npu_sram_bank.lef) at each bank's GDS transform,
merges all 492 rectangles into M3 in memory and repeats the checks.
`M3.S.5`, minimum width and unconditional 18 nm spacing give zero hits
before and after. [Check output](check.txt) · [Input and script hashes](inputs.sha256)

The check covers selected M3 geometry only. It excludes M5 supply pins,
other layers and connectivity. It writes no GDS and runs no full deck.
The item 3 citation remains the original 1,321-violation report.

## Reproduce from the repository root

KLayout 0.30.12 took 18.69 s wall time with 876,768 KiB peak RSS for this
Python process on the dispatch worker (GNU time 1.9).

```sh
record=layout/drc-attribution/records/2027-01-02-bank-m3-asap7-n8
sha256sum -c "$record/inputs.sha256"
uv run --no-project --with klayout==0.30.12 python -I layout/drc-attribution/check_bank_m3.py
```
