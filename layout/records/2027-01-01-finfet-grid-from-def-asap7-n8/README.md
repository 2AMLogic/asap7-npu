# 2027-01-01 ASAP7 DEF-to-GDS replay on the FinFET grid, `ARRAY_N = 8`: finished

Append-only record. A tool result against a predictive model, not a measurement.

**Correction.** `geometry.json` and the placed polygon total below count
pieces: KLayout's deep region store split the complex polygons on layer 19/0.
[`geometry-corrected.json`](geometry-corrected.json) counts them as drawn:
2,191,183 on 19/0 in place of 2,473,892, and **24,271,766** in all in place of
24,554,475, the same in both streams and equal to klt stats'
`flattened_polygon_count`. Every other value is unchanged, including the empty
XOR on all 31 layer/datatype pairs. The LVS scaling
record cited below is corrected by
[a later one](../../tool-scaling/2026-12-30-lvs-8x8-flat-03.json).

**Outcome: `finished`.** `klt place-and-route <request> --from-def <DEF>` on
the committed routed DEF of `../2026-12-28-rerun-asap7-n8/` exited 0 with
`status: ok` on the batch fleet and wrote the stream at **0.00025 µm per
database unit**, the grid the packaged `asap7` FinFET extraction deck
requires. This is the stream T1 item 2 cites
(`manifests/attestations/item-2.json`). It supersedes the 0.001 µm stream of
`../2026-12-29-nosampler-from-def-asap7-n8/` for item 2; that record stays.

| | |
|---|---|
| DEF | `../2026-12-28-rerun-asap7-n8/npu_top.def.gz`, sha256 `f0ace984912b38ceffeefbb995838ed9f2decea6001276e29bc0623cbb7624f1`; unpacked `e9319afc01be0cb705f3373d412d3ce5df1e1bb720309ff0a629fc362076d4d8`, klt's `from_def.def_content_hash`. Post-route netlist beside it, `../2026-12-28-rerun-asap7-n8/npu_top_postroute.v`, sha256 `b1dc65aea27425188f53de706cb6538f8928efe2a93bc2f21d617c76a30840d9`. `merge-def.sh` checked both against that route's `run.json` before klt ran |
| Request | that record's `request.json` (sha256 `ae86f9715a6dd1a24a637f3fb424750fdf7bcfa89a7dc7678c42fb3367196476`, unchanged) plus two keys, `output_dbu_um: 0.00025` and `via_pad_max_placements: 1000000` (`run.json` `request_overrides`). The effective copy is `request.json` here, sha256 `a1c9a3b210aaaf0f2b1843801b5b94a738c6e142428ba34ade05cf58afed2868` |
| Flow | `layout/flow/merge-def.sh` via `batch-route.sh`, source commit `e327111`, batch job `rs-20270101T174940Z-e3271116-65bc9c586d920d91972be9bac3408be6-s00`, on-demand `m6i.4xlarge`, 16 vCPU, the only job on its instance, stack sampler off |
| klt | `0.10.16.dev6+g6d58cf55ed89`, pinned to `6d58cf55ed89ca5180fa3491c66f56496bca5339`; `batch-route.sh` verified the installed build against the pin |
| Layer map | `layout/flow/asap7.map` (sha256 `df90dde4...`, `tool-versions.txt`), `layer_map.resolution: exact`; KLayout's reader ignored only `OUTLINE` and `BLOCKAGE` |
| Runtime | 1,798.26 s (29:58) wall, 99% of one core; 1,894 s job |
| Peak memory | 3,418,212 KiB (3.26 GiB), process-tree sampler; GNU time 3,417,764 KiB |

**No OpenROAD stage ran.** The report's `stage_reached` is `merge`, it has no
stage list, and `klt.stderr.txt` holds only the post-route passes below.

## The stream

| File | Raw size | sha256 of the committed file |
|---|---|---|
| `npu_top.gds.gz` | 163,209,570 bytes | `5c59c0e75d3dedf0899ad599ff4d2596cb7f56cf417ddb672afa96b044ef3938` |

`report.json` gives `gds_dbu_um: 0.00025`, and KLayout 0.30.12 reads the
committed file back at dbu 0.00025 um (top cell `npu_top`, bounding box
156.87 um x 157.01 um; [`pin-text.txt`](pin-text.txt)).

**Reproduced byte for byte.** `npu_top.gds.gz` here is the same file, byte for
byte, as the one the dispatch-worker replay of December 30 wrote
(`../2026-12-30-worker-grid-from-def-asap7-n8/`, another host and source
commit `72a1f1d`, same klt pin, DEF and effective request). The two
`report.json` files are equal as JSON. The item 2 envelope still carries no
regeneration claim: the other run was not a second fleet job of this commit.

## The passes, from `klt.stderr.txt` and the progress file

| Pass | Time | Result |
|---|---|---|
| `def_read` | 11.8 s | |
| `library_merge` | 0.9 s | |
| `single_pin_nets` | 26.5 s | |
| `merge_checks` | 0.1 s | |
| `min_area_repair` | 21.1 s | `clean`: 0 patches, 0 repaired, 0 remaining |
| `power_stack_repair` | 16.2 s | `repaired`: 14,690 patches |
| `m4_grid_repair` | 553.7 s | `violations`: 556 of 45,333 targets repaired, 1,112 patches, 44,777 left |
| `via_pad_trim` | 1,143.7 s | `trimmed`: 6 pads trimmed, 0 shrunk, 5 left in 3 cells; 202,701 M1 V1 enclosures repaired, 6,594 remaining |
| `dbu_refine` | 7.0 s | the exact 4x refinement, after every repair |
| `gds_write` | 6.6 s | |

`tip_check` reports `violations`, 8,904 in all and 7,869 of them on via pads:
`M1.S.2` 1,409 (376 on via pads), `M1.S.4` 7,487 (7,487), `M1.S.5` 6 (4),
`M3.S.2` 2 (2); 0 on router fill. These are the counts of the 0.001 µm replay.

## Readback against the 0.001 µm stream

[`geometry.json`](geometry.json) is `layout/flow/tests/test-record-grid.py`
on `../2026-12-29-nosampler-from-def-asap7-n8` (the stream item 2 cited
before) and this record, read with KLayout 0.30.12. It puts the old stream on
this grid with an exact 4x transform and compares what is placed under
`npu_top`:

| KLayout readback | 0.001 µm stream | This stream |
|---|---:|---:|
| Top cell | `npu_top` | `npu_top` |
| Cell definitions | 109 | 189 |
| Shapes across cell definitions | 932,495 | 939,821 |
| Instance records | 1,441,032 | 1,441,032 |
| Polygons placed under the top cell | 24,554,475 | 24,554,475 |
| Texts placed under the top cell | 2,894,754 | 2,894,754 |

On each of the 31 layer/datatype pairs the bounds in micrometres are equal,
the placed polygon counts are equal, the mask XOR is empty and the label
strings and anchors agree.

**Top-level pin names.** [`pin-text.txt`](pin-text.txt) is
`layout/flow/tests/test-record-pin-text.py` on this record: the 94 distinct
pin names of the source DEF are on the map's text layers, `clk` on 40/251
(M4), 91 names on 50/251 (M5) and `VDD` and `VSS` on 60/251 (M6). `PASS`.

## What did not close

For #24, #25, #26 and #190: the deck verdicts are theirs.

- **The refinement adds 80 cell definitions and changes label display
  height.** The pinned klt scales at writeout with `Layout.scale_and_snap`,
  which writes a master placed in more than one orientation as `<name>$VAR<n>`
  copies (109 cells become 189) and leaves the text height in database units,
  so it shows a quarter as tall. Names, anchors and masks are unchanged
  (above). klt changed this after the pin, under klayout-tools#12081.
- **The gates keep the merge's 1 nm rounding.** The merge imports the cell
  library on the DEF's 1 nm grid and refines afterwards, so a finer output
  grid cannot restore library vertices that are off that grid: the GATE layer
  (7/0) is the 0.001 µm stream's, XOR-empty above, and that stream's GATE
  differs from the library GDS in 64 of 94 masters
  (`../../drc-attribution/records/2026-12-30-asap7-n8/library-cells.txt`; an
  `INVx1_ASAP7_75t_R` gate ends at 276 nm where the library has 275.5 nm).
  This is klayout-tools#12174, fixed after the batch pin `6d58cf55`. No replay
  at a later pin was run.
- **`m4_grid_repair` is `violations`**: 44,777 of 45,333 off-grid M4 targets
  are left, as in the 0.001 µm replay.
- **`tip_check` is `violations`**: 8,904 tip-rule hits remain after the trim,
  7,869 of them on `VIA_*` landing geometry, and 6,594 V1 landings still lack
  the deck's M1 enclosure.
- **DRC is not clean.** The flat run of the adopted deck on these bytes counts
  429,201 violations
  ([record](../../tool-scaling/2027-01-01-drc-8x8-flat-1.json)).
- **LVS has no verdict.** The flat run on these bytes passed the deck's DBU
  guard and was stopped by its 3,600 s limit in `device_extraction`
  ([case](../../lvs/2026-12-30-finfet-grid/),
  [record](../../tool-scaling/2026-12-30-lvs-8x8-flat-02.json)).
- **Predicted timing is not re-evaluated.** The DEF and post-route netlist are
  those of `../2026-12-28-rerun-asap7-n8`; its timing tables and the
  [post-route STA records](../../README.md#post-route-sta) stand.
- `pin_conductor` is `unchanged`. Antenna repair and the macro pin audit belong
  to the route; neither ran here.

## Files

`npu_top.gds.gz` (the stream), `request.json` (the effective one),
`inputs.sha256`, `report.json`, `run.json`,
`npu_top_from_def_post_route_progress.json` (`complete`), `klt.stderr.txt`,
`stack-samples.txt` (empty: the sampler was off), `time-v.txt`, `peak-rss.txt`,
`tool-versions.txt`, `batch-image.json`, `batch-run.json`, `batch-status.json`,
`batch-harness.log`, and the two readbacks made after collection on a dispatch
worker, `geometry.json` and `pin-text.txt`.

The batch image is `ami-0b9d55da80622d603` (`batch-image.json`); the submitter
warned that its pin digest is older than the submitting checkout's.

To repeat the replay, use a fresh record label:

```
layout/flow/batch-route.sh "$(date -u +%F-%H%M%S)-finfet-grid" 6600 \
    layout/records/2026-12-28-rerun-asap7-n8 \
    f0ace984912b38ceffeefbb995838ed9f2decea6001276e29bc0623cbb7624f1 1000000 0
```

and the readbacks, from the repository root with KLayout Python 0.30.12:

```
old=layout/records/2026-12-29-nosampler-from-def-asap7-n8
new=layout/records/2027-01-01-finfet-grid-from-def-asap7-n8
python -I layout/flow/tests/test-record-grid.py "$old" "$new"
python -I layout/flow/tests/test-record-pin-text.py "$new"
```
