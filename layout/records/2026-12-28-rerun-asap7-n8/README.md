# 2026-12-28 ASAP7 place-and-route with the layer map, `ARRAY_N = 8`: finished

Append-only record. A tool result against a predictive model, not a measurement.

**Outcome: `finished`.** `klt place-and-route` exited 0 with `status: ok`, and
the routed GDS, DEF and post-route netlist are in this record. This is the
first finished run of the block with the KLayout LEF/DEF layer map
(`layout/flow/asap7.map`, `layer_map.resolution: exact`).

`via_pad_trim` **did not run** (see "What did not run or did not close").

| | |
|---|---|
| Design | `npu_top`, `ARRAY_N = 8`, from `rtl/synth/records/2026-10-27-asap7-n8/` |
| Source | `a7f76fee`, job `rs-20261228T201620Z-a7f76fee-s00` |
| Host | on-demand `m6i.4xlarge`, 16 vCPU, 16 OpenROAD threads, the only job on its instance |
| Tools | klt pinned to `bfd518a91e1b` (the `main` merge of klt PR #11660), OpenROAD `26Q4-1310-g98c6045c72`, Yosys 0.68+ (`tool-versions.txt`) |
| Runtime | 27:26 wall (1645.83 s); the detailed router took 11:17, klt's DEF-to-GDS step 645 s |
| Peak memory | 10,645,844 KiB, process-tree sample (`peak-rss.txt`); `/usr/bin/time -v` reports 10,644,680 KiB |

## The stream

| File | Raw size | sha256 of the committed file |
|---|---|---|
| `npu_top.gds.gz` | 142,561,552 bytes | `1f64df8aa99f5366364b7b8fcd20e1488ccfafa98c502c14914ed05745cabf53` |
| `npu_top.def.gz` | 132,436,369 bytes | `f0ace984912b38ceffeefbb995838ed9f2decea6001276e29bc0623cbb7624f1` |
| `npu_top_postroute.v` | 340,489 lines | `b1dc65aea27425188f53de706cb6538f8928efe2a93bc2f21d617c76a30840d9` |

DEF: `COMPONENTS 658959`, `PINS 94`, `NETS 80511`, `SPECIALNETS 2`. GDS (read
with KLayout 0.30.14): top cell `npu_top`, dbu 0.001 um, bounding box
156.87 um x 157.01 um.

## The route

Global routing and five detailed-route iterations; violations by the router's
own check: 33,296, 5,180, 4,170, 114, 0. 80,511 nets, wirelength 298,855 um,
741,673 single-cut vias, 0 antenna violations.

## The DEF-to-GDS step

From `klt.stderr.txt`. `m4_grid_repair`, where
`../2026-12-28-asap7-n8` ran out of the flow timeout, finished.

| Pass | Time |
|---|---|
| `def_read` | 11.8 s |
| `single_pin_nets` | 29.4 s |
| `min_area_repair` | 21.1 s |
| `power_stack_repair` | 16.5 s |
| `m4_grid_repair` | 557.6 s (45,333 targets) |
| `via_pad_trim` | 0.9 s (skipped) |
| `gds_write` | 7.0 s |

## What did not run or did not close

For #24, #25 and #26.

- **`via_pad_trim` and its tip check are `skipped`**: 782,073 top-level via
  placements exceed klt's fixed cap of 100,000
  ([klayout-tools#11779](https://github.com/2AMLogic/klayout-tools/issues/11779)).
  The M1/M3 tip-rule residual is neither repaired nor counted.
- **`m4_grid_repair` is `violations`**: of 45,333 off-grid M4 targets it
  repaired 556 and left 44,777. Whether the DRC deck flags them is for #24.
- **No top-level pin text.** Layers 40/251, 50/251 and 60/251 are empty, and
  `klt.stderr.txt` says KLayout ignored the `LABEL` purpose for M4, M5 and M6
  (and `OUTLINE` and `BLOCKAGE`). An LVS run cannot match ports by name
  (#163).
- `min_area_repair` ran and reports `clean` (0 patches).
  `power_stack_repair` reports `repaired` (14,690 patches, 0 left).
- **Whether wiring touches the macro supply pins was not measured**
  (first `report.json` warning).
- **Antenna repair did not run** (`antenna_diode: null`); the check ran.
- 157 single-pin net markers; none unresolved.
- No metal density fill, and density rules are not evaluated.

## Predicted timing

Predicted against ASAP7 at the 2.0 ns flow input, with estimate-only
parasitics. No target is claimed met. Slacks in ns.

| Corner | Worst setup | Worst hold | Max-transition violations |
|---|---|---|---|
| `RVT_SS` | -0.628 | -0.126 | 640 |
| `RVT_TT` | +0.240 | -0.089 | 0 |
| `RVT_FF` (provisional) | +0.673 | -0.066 | 0 |

At the nominal corner 76 hold violations remain after routing. The memory
banks use placeholder Liberty views.

## Reproduction

`../2026-12-28-repro-asap7-n8` is a second run of the same commit on its own
instance; its README says what matched.

## Files

`npu_top.gds.gz`, `npu_top.def.gz`, `npu_top_postroute.v` (the stream),
`request.json`, `npu_top_pnr_in.v`, `renames.json`, `tie.ys` (the flow's
inputs), `inputs.sha256`, `report.json`, `run.json`, `tool-versions.txt`,
`time-v.txt`, `peak-rss.txt`, `klt.stderr.txt`, `stages/`, `openroad-logs/`,
`batch-image.json`, `batch-run.json`, `batch-status.json`,
`batch-harness.log`.
