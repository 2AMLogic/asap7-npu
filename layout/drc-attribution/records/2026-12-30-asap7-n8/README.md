# 2026-12-30 attribution of the 15 failing DRC rules, `ARRAY_N = 8`

Append-only record. Tool results against a predictive model (ASAP7), not
measurements; the block is never fabricated. The verdict being explained is
[`2026-12-30-drc-8x8-flat-3`](../../../tool-scaling/2026-12-30-drc-8x8-flat-3.json)
(#24). These logs are diagnostics on layer subsets, **not** DRC verdicts.

## Inputs and tools

| | |
|---|---|
| Stream | `../../../records/2026-12-29-nosampler-from-def-asap7-n8/npu_top.gds.gz`, sha256 `2490914d0f9c3ac9bca346a3a038b1d33660193ea7e6e3e1844d8e526f852a14` |
| Deck whose expressions are used | `sha256:08dba3ee047a3ec68b3cd761f982809c62a0d128b8d34ef4e76a28f61221aa6a` (decision 0003) |
| Comparison stream | `../../../records/2026-12-29-via-in-pin-from-def-asap7-n8/` (#170) |
| Cell library | `asap7sc7p5t_28_R_220121a.gds` at `f970bd3`, sha256 `f43d5b33df635cf9e66cbca66b6bdd05364f824d8040cd21528b9e12808b9263` |
| Tool | KLayout application 0.30.12 (no `klt` run), dispatch worker |
| Script hashes | [`inputs.txt`](inputs.txt) |

```
layout/drc-attribution/run.sh <asap7sc7p5t_28_R_220121a.gds> <new out dir>
```

[`attribute.drc`](../../attribute.drc) evaluates each failing rule with the
deck's expression on that rule's input layers of the whole block. All 15 counts
in [`rules-attested.txt`](rules-attested.txt) equal the flat report's
`rule_counts` (sum 2,369,295). `drawn_by` counts markers whose box touches
geometry of that cell family; one marker can touch several. Locations come from
re-running the script, which holds every marker; no marker list is committed.

`m4-residues.txt` is from a separate command (`run.sh` does not run it), on the
attested stream decompressed, with
[`m4_residues.py`](../../m4_residues.py), sha256
`e60444a3a4774a3eeb2b51c931d98b6387783d2516fa5b56a740932a548a7a52`:

```
klayout -b -r layout/drc-attribution/m4_residues.py -rd input=<stream.gds>
```

## Attribution

Cause classes are the issue's: router, flow setting, stream merge, cell
library, deck, other. "Flow setting" means our own request.

| Rule | Markers | Cause class | Evidence | Next step |
|---|---|---|---|---|
| `GATE.S.3` | 1,935,663 | flow setting (stream dbu 0.001 um), with a deck rounding defect | 0 on the same geometry at 0.00025 um ([fine grid](rules-attested-fine-grid.txt)); the deck's `34.25.nm` rounds to 34 nm at 1 nm | #175; deck fixed upstream in [klayout-tools#12232](https://github.com/2AMLogic/klayout-tools/issues/12232) (decision 0008) |
| `GATE.S.1` | 5,393 | same | same | same |
| `SDT.ACTIVE.AUX.2` | 8,435 | cell library | all markers on standard cells; SDT/ACTIVE identical to the library; library edges x placements = 8,435 ([`library-cells.txt`](library-cells.txt)) | #191 |
| `M4.AUX.1` | 179,092 | flow setting (M4 track offset 0.003 um) for 179,060; routing cause not established for 32 | 179,060 have off-grid edges at 15 mod 24 nm, from 24 nm wires centred at 3 mod 48 (deck wants 12); 32 are at 12 mod 24, on 8 rectangles centred at 24 mod 48 ([`m4-residues.txt`](m4-residues.txt)) | #190 |
| `M4.AUX.2` | 179,108 | flow setting (M4 track offset), dominant population | most minimum-width wires are centred at 3 mod 48; 12 top-level and 24 via shapes are centred at 24 or 36 ([`track-offsets.txt`](track-offsets.txt)); markers not split by phase | #190 |
| `M5.AUX.1` | 24,312 | flow setting: track offset, and probably PDN strap position; split not established | minimum-width centres at 0 mod 48, want 12; `on_power_straps=7780` marker boxes touch merged metal over 80 nm wide, 16,532 do not | #190 |
| `M5.AUX.2` | 16,532 | flow setting (M5 track offset) | same centres; no marker touches wide metal | #190 |
| `M6.AUX.1` | 5,120 | flow setting: track offset, and probably PDN strap position; split not established | minimum-width centres at 0 mod 64, want 16; `on_power_straps=232` marker boxes touch merged metal over 80 nm wide, 4,888 do not | #190 |
| `M6.AUX.2` | 4,888 | flow setting (M6 track offset) | same centres | #190 |
| `M7.AUX.1` | 924 | flow setting (M7 track offset) | same centres | #190 |
| `M7.AUX.2` | 924 | flow setting (M7 track offset) | same centres | #190 |
| `M1.S.4` | 7,487 | router (pin access) | 0 with routed M1 removed ([cells only](rules-cells-only.txt)); all markers on `VIA_*` pads; 0 on the via-in-pin stream ([log](rules-via-in-pin.txt)) | #190 |
| `M1.S.2` | 1,409 | router (pin access) | 0 with routed M1 removed; 0 on the via-in-pin stream; 376 markers touch `VIA_*` pads | #190 |
| `M1.S.5` | 6 | router | 0 with routed M1 removed; 4 markers touch `VIA_*` pads; the other 2 were not traced further. Via-in-pin raises it to 18 | #190 |
| `M3.S.2` | 2 | router | 0 with routed M3 removed; both markers on `VIA_*` pads, at (40.05, 54.05) and (80.66, 54.25) um (the replay's `report.json` `tip_check`). Via-in-pin gives 3 | #190 |

## What these do not establish

- **`on_power_straps` is not a count of strap violations.** It counts marker
  boxes touching merged metal wider than 80 nm, which includes wide via
  landings. The offending vertex and its net are not identified, so the
  `M5.AUX.1` and `M6.AUX.1` totals are not split between track offset and PDN
  strap position.
- **No route with corrected settings was run.** The track and strap causes rest
  on the deck's grid predicate and the measured positions. What remains after
  such a route is unknown; klt documents router-chosen M4 line ends as a
  possible residual.
- The strap remedy (core origin or `offset_um`) is klt's documented one and was
  not tried here.
- Rules that now count 0 were not re-evaluated on the finer grid, and no newer
  deck gave a verdict: its flat and hierarchical fleet runs both timed out
  ([decision 0009](../../../../spec/decisions/0009-decline-newer-asap7-deck-and-hierarchical-mode.md)).

## Also observed

The 1 nm stream rounds the library's GATE ends from 275.5 to 276 nm: GATE
differs from the library GDS in 64 of 94 masters, and no other compared layer
does. The geometry is the merge's write at 0.001 um (#175).
