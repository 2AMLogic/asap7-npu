# 2026-12-29 ASAP7 DEF-to-GDS replay with the via-pad trim, `ARRAY_N = 8`: finished

Append-only record. A tool result against a predictive model, not a measurement.

**Outcome: `finished`.** `klt place-and-route <request> --from-def <DEF>` on
the committed routed DEF of `../2026-12-28-rerun-asap7-n8/`, at a klt that
carries the fix for klayout-tools#11779 and with `via_pad_max_placements:
1000000` in the request, exited 0 with `status: ok`. **klt's `via_pad_trim`
ran on this block for the first time** and reports `trimmed`; its tip check
reports `violations` with the residual counts below. The GDS carries the
DEF's top-level pin names on the map's text layers. This is the stream T1 item
2 cites (`manifests/attestations/item-2.json`).

It is the third job of this replay. The first two
(`../2026-12-29-from-def-asap7-n8`, `../2026-12-29-repro-from-def-asap7-n8`)
ran with `merge-def.sh`'s stack sampler armed and died with SIGSEGV at a dump;
this one ran with the sampler off (`KLT_STACK_INTERVAL_S=0`) and finished. The
sampler is off by default since.

| | |
|---|---|
| DEF | `../2026-12-28-rerun-asap7-n8/npu_top.def.gz`, sha256 `f0ace984912b38ceffeefbb995838ed9f2decea6001276e29bc0623cbb7624f1` (checked against the argument before klt ran); unpacked `e9319afc01be0cb705f3373d412d3ce5df1e1bb720309ff0a629fc362076d4d8`, klt's `from_def.def_content_hash`. Post-route netlist beside it `../2026-12-28-rerun-asap7-n8/npu_top_postroute.v`, sha256 `b1dc65aea27425188f53de706cb6538f8928efe2a93bc2f21d617c76a30840d9`. No OpenROAD stage ran |
| Request | that record's `request.json` (sha256 `ae86f9715a6dd1a24a637f3fb424750fdf7bcfa89a7dc7678c42fb3367196476`) plus one key, `via_pad_max_placements: 1000000` (`run.json` `request_overrides`); the staged copy is `request.json` here |
| Flow | `layout/flow/merge-def.sh` via `batch-route.sh`, source commit `9f4e484`, batch job `rs-20261229T114746Z-9f4e4841-s00`, on-demand `m6i.4xlarge`, 16 vCPU, the only job on its instance |
| klt | `0.10.16.dev6+g6d58cf55ed89`, pinned to `6d58cf55ed89ca5180fa3491c66f56496bca5339`, the `main` merge of klt PR #11821; the installed build was verified against the pin by `batch-route.sh` |
| Layer map | `layout/flow/asap7.map` as of #164 (sha256 `df90dde4...`, `tool-versions.txt`), `layer_map.resolution: exact`; KLayout's reader ignored only `OUTLINE` and `BLOCKAGE`, no `LABEL` purpose |
| Runtime | 1759.79 s (29:20) wall, 99% of one core; 1883 s job |
| Peak memory | 3,455,408 KiB (3.30 GiB), `/usr/bin/time -v` |

## The stream

| File | Raw size | sha256 of the committed file |
|---|---|---|
| `npu_top.gds.gz` | 155,773,508 bytes | `2490914d0f9c3ac9bca346a3a038b1d33660193ea7e6e3e1844d8e526f852a14` |

GDS (read with KLayout 0.30.12): top cell `npu_top`, dbu 0.001 um, bounding
box 156.87 um x 157.01 um, as the December 28 stream.

**Top-level pin names.** `layout/flow/tests/test-record-pin-text.py` reads
this GDS back and compares the distinct names on every text layer the map
declares (`NAME <metal>/PIN <n> 251`) with the source DEF's `PINS` section:

| Text layer | DEF metal | Distinct names in the GDS | Declared in the DEF |
|---|---|---|---|
| 40/251 | M4 | 1 (`clk`) | 1 |
| 50/251 | M5 | 91 | 91 |
| 60/251 | M6 | 2 (`VDD`, `VSS`) | 2 |
| 19, 20, 30, 70, 80, 90, 96 /251 | M1-M3, M7-M9, Pad | 0 | 0 |

The sets agree (`PASS`). The same check on `../2026-12-28-rerun-asap7-n8`'s
GDS fails with every name missing (#163).

## The passes, from `klt.stderr.txt` and the progress file

| Pass | Time | Result |
|---|---|---|
| `def_read` | 11.8 s | |
| `library_merge` | 0.8 s | |
| `single_pin_nets` | 26.5 s | |
| `merge_checks` | 0.1 s | |
| `min_area_repair` | 20.1 s | `clean`: 0 patches, 0 repaired, 0 remaining |
| `power_stack_repair` | 15.2 s | `repaired`: 14,690 patches |
| `m4_grid_repair` | 552.7 s | `violations`: 556 of 45,333 targets repaired, 1,112 patches, 44,777 left |
| `via_pad_trim` | **1115.5 s** (18.6 min) | `trimmed`, see below |
| `dbu_refine` | 0.0 s | |
| `gds_write` | 7.1 s | |

The seven passes before the trim took the same time in all three jobs (the
trim aside, 629 s here, 629 s and 272 s-and-crashing in the others), so the
DEF-to-GDS step without the trim is the December 28 figure and the trim is
this record's addition: 1,115 s for 782,073 top-level via placements, on one
core, 1.4 ms per placement. klt PR #11821's synthetic 782,076-placement layout
took 3,173 s on a loaded shared host, 1,220 s of it CPU at the 44-minute mark.
The peak memory is 3.3 GiB where the synthetic run's was 3.7 GB.

## `via_pad_trim`, from `report.json`

| Field | Value |
|---|---|
| `status` | `trimmed` |
| `cells_touched` | 3 |
| `pads_trimmed` / `pads_shrunk` / `pads_left` | 6 / 0 / 5 |
| per layer | M1: 3 trimmed, 1 left; M2: 3 trimmed, 2 left; M3: 0 trimmed, 2 left |
| `m1_v1_enclosures_repaired` / `remaining` | 202,701 / 6,594 |
| `m1_landing_pairs_extended` | 512 |
| `m1_landing_pad_wire_pairs_extended` | 1,215 |
| `m1_landing_wire_tips_retracted` | 0 |

`trimmed` means pads were dropped or shrunk, not that the deck result
improved; `tip_check` is what the deck's tip rules say about the merged
geometry. It ran (`router_fill_scan: scanned`, 0 unresolved; the DEF scan
reconstructed every patch) and reports `violations`:

| Rule | Layer | Threshold | Violations | On via pads | On router fill |
|---|---|---|---|---|---|
| `M1.S.2` | M1 | 25 nm | 1,409 | 376 | 0 |
| `M1.S.4` | M1 | 31 nm | 7,487 | 7,487 | 0 |
| `M1.S.5` | M1 | 31 nm | 6 | 4 | 0 |
| `M3.S.2` | M3 | 25 nm | 2 | 2 | 0 |
| **Total** | | | **8,904** | **7,869** | 0 |

`report.json` carries up to 200 markers per rule (`markers_truncated: true`
for `M1.S.2` and `M1.S.4`) with the full counts beside them. Before this
record the residual was neither repaired nor counted (the pass was `skipped`).

## What did not close

For #24, #25 and #26: the deck verdicts are theirs.

- **`m4_grid_repair` is `violations`**: 44,777 of 45,333 off-grid M4 targets
  are left, as on December 28.
- **`tip_check` is `violations`**: 8,904 tip-rule hits remain after the trim,
  7,869 of them on `VIA_*` landing geometry (table above), and 6,594 V1
  landings still lack the deck's M1 enclosure.
- **No byte-for-byte reproduction.** This is one finished run. The envelope
  carries no regeneration claim: the two jobs meant to reproduce it crashed
  before the GDS write, and no fourth job was run.
- **Predicted timing is not re-evaluated.** The DEF and post-route netlist are
  those of `../2026-12-28-rerun-asap7-n8`; its timing tables and the
  [post-route STA records](../../README.md#post-route-sta) stand.
- `pin_conductor` is `unchanged` (the map draws pins on one line per layer).
- Antenna repair and the macro pin audit belong to the route; neither ran here.

## Files

`npu_top.gds.gz` (the stream), `request.json` (the staged one),
`inputs.sha256`, `report.json`, `run.json`,
`npu_top_from_def_post_route_progress.json` (`complete`), `klt.stderr.txt`,
`stack-samples.txt` (empty: the sampler was off), `time-v.txt`, `peak-rss.txt`,
`tool-versions.txt`, `batch-image.json`, `batch-run.json`, `batch-status.json`,
`batch-harness.log`.

To repeat the replay, use a fresh record label and pass `0` for the sampler.
At `9f4e484` the default interval was 30 s.

```
layout/flow/batch-route.sh "$(date -u +%F-%H%M%S)-nosampler" 6600 \
    layout/records/2026-12-28-rerun-asap7-n8 \
    f0ace984912b38ceffeefbb995838ed9f2decea6001276e29bc0623cbb7624f1 1000000 0
```
