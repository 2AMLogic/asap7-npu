# 2027-01-01 8 x 8 route on the DRC deck's grid, `ARRAY_N = 8`: finished

Append-only record. A tool result against a predictive model (ASAP7), not a
measurement; this block is never fabricated.

**Outcome: `finished`.** `klt place-and-route` exited 0 with `status: ok`, 0
router violations, and the routed GDS, DEF and post-route netlist are in this
record. It is the first route with the three settings of #190 and the first
fresh route at klt `6d58cf55`. The stream is on the 0.00025 um grid with the
exact layer map, the via-pad trim ran, and the GDS carries all 94 DEF pin
names.

| | |
|---|---|
| Design | `npu_top`, `ARRAY_N = 8`, from `rtl/synth/records/2026-10-27-asap7-n8/` |
| Source | `b95c967e`, job `rs-20270101T203559Z-b95c967e-72a07feaa1d27b17f55956941c03ec80-s00` |
| Host | on-demand `m6i.4xlarge`, 16 vCPU, 16 OpenROAD threads, the only job on its instance |
| Tools | klt `6d58cf55` (`flow/batch-requirements.txt`), OpenROAD `26Q4-1310-g98c6045c72`, Yosys 0.68+ (`tool-versions.txt`) |
| Runtime | 30:36 wall (1,835.59 s); the detailed router took 20:19, klt's DEF-to-GDS step 297 s |
| Peak memory | 9,625,852 KiB, process-tree sample (`peak-rss.txt`); `/usr/bin/time -v` reports 9,624,440 KiB |

## What changed in the request

`request.json` against `../2026-12-28-rerun-asap7-n8/request.json`, the route
whose DEF supplied the stream attested for item 2 until now:

| Setting | December 28 | This route |
|---|---|---|
| M4 track offset (x and y) | 0.003 um | 0.012 um |
| M5 track offset | 0 | 0.012 um |
| M6 and M7 track offset | 0 | 0.016 um |
| Core origin | (2.16, 2.16) um | (2.268, 1.08) um; the die is unchanged |
| Macro origins | x 4.32, 38.88, 73.44, 108.0; y 54.0 um | each moved with the core, by (+0.108, -1.08) um |
| `route_pin_access` | absent | via-in-pin M1 to M2 (`VIA_IN_PIN=M1:M2`) |
| `via_pad_max_placements` | absent (klt's 100,000) | 1,000,000 |
| `output_dbu_um` | absent (0.001 um) | 0.00025 um |

The PDN is still klt's `asap7sc7p5t` preset. pdngen measures its strap
offsets from the core origin, so the move is what puts the straps on the
deck's grid: all 109 M5 stripes (216 nm) and all 58 M6 stripes (288 nm) of
this DEF have their edges on the 24 nm and 32 nm grids, where all of them were
off it in the December 28 DEF. `flow/tests/test-make-request.py` pins the
arithmetic.

The input netlist differs too: `npu_top_pnr_in.v` (sha256 `e9c5524a…`) is the
output of the repaired `prep-netlist.sh` (#172), which the December 28 route
predates. It differs from the repaired input of
`../2026-12-30-prep-netlist-asap7-n8` (`750e53a9…`, prepared with Yosys
0.67+post on a dispatch worker) only in the Yosys version comment on its first
line. So this is not a one-variable comparison with the December 28 route.

## The stream

| File | Raw size | sha256 of the committed file |
|---|---|---|
| `npu_top.gds.gz` | 149,907,908 bytes | `1bfc7ce31ab0eddfdeec49eed57fa421287662e5f68438d0326d222fc9da47a1` |
| `npu_top.def.gz` | 131,859,136 bytes | `fcb6ce8e3382c5be75d99c9ceb954f7ab748e5851f079bb33763afe324c2b068` |
| `npu_top_postroute.v` | 342,078 lines | `ab1b39f96559fefc128c7c42618e18fc4eaa470d4cff4149ab8a522ac5f56c5b` |

DEF: `COMPONENTS 658527`, `PINS 94`, `NETS 80602`, `SPECIALNETS 2`, 1000
database units per micron. GDS: 0.00025 um per database unit
(`report.json` `gds_dbu_um`), `layer_map.resolution: exact`.

The GDS was read back with `flow/tests/test-record-pin-text.py` (KLayout
0.30.12): the pin names on 40/251, 50/251 and 60/251 are the DEF's 1, 91 and
2, and the test passes.

## The route

Global routing and 19 detailed-route iterations. Violations by the router's
own check: 47,109, 11,212, 10,167, 1,887, 689, 318, 170, 78, 17, 15, 10, 10,
3, 3, 3, 3, 3, 3, 0. 80,602 nets, wirelength 304,160 um, 742,576 vias, 0
antenna violations. The December 29 via-in-pin trial, on the old tracks, took
13 iterations (`../2026-12-29-via-in-pin-bfd518-asap7-n8`).

## The DEF-to-GDS step

From `klt.stderr.txt` and `report.json`.

| Pass | Time | Result |
|---|---|---|
| `def_read` | 11.9 s | |
| `single_pin_nets` | 26.2 s | |
| `min_area_repair` | 20.6 s | `clean`, 0 patches |
| `power_stack_repair` | 15.9 s | `violations`: 13,220 patches; 1 of 1,486 M3 stub spacings left |
| `m4_grid_repair` | 4.7 s | `violations`: 525 targets, 510 repaired, 15 left |
| `via_pad_trim` | 204.2 s | `trimmed`: 6 pads trimmed, 5 left |
| `dbu_refine` | 6.4 s | |
| `gds_write` | 6.5 s | |

`m4_grid_repair` had 45,333 targets on the December 28 route and left 44,777;
`via_pad_trim` took 1,144 s on the replay of that DEF
(`../2027-01-01-finfet-grid-from-def-asap7-n8`).

## What did not close

- **`m4_grid_repair` left 15 targets.** Each is a point where the detailed
  router stacked a V3 and a V4 on a vertical M3-to-M5 connection at a y that
  is not an M4 track, and drew its own 61 nm M4 patch there. The 510 it
  repaired are pdngen's 46 nm M4 pads under the five narrow M5 stripes.
- **The tip check reports 24 hits, all on via landing pads**: 18 `M1.S.5`
  and 6 `M3.S.2` (`report.json` `via_pad_trim.tip_check`). It reported 8,904
  on the replay of the December 28 DEF.
- **`power_stack_repair` left 1 M3 stub spacing** of 1,486.
- **Whether wiring touches the macro supply pins was not measured**
  (first `report.json` warning).
- **Antenna repair did not run** (`antenna_diode: null`); the check ran.
- No metal density fill, and density rules are not evaluated.
- The grid is refined at writeout (`dbu_refine`), so the stream keeps the
  merge's 1 nm rounding of the library's gate shapes, as the attested stream
  does ([klayout-tools#12174](https://github.com/2AMLogic/klayout-tools/issues/12174),
  fixed after this pin).

The DRC verdict of this stream, and the cause of each remaining marker, are in
[`../../README.md`](../../README.md#drc) and
[`../../drc-attribution/records/2027-01-01-deck-grid-asap7-n8/`](../../drc-attribution/records/2027-01-01-deck-grid-asap7-n8/README.md).

## Predicted timing

Predicted against ASAP7 at the 2.0 ns flow input, with estimate-only
parasitics. No target is claimed met. Slacks in ns.

| Corner | Setup | Hold |
|---|---|---|
| `RVT_SS` | -0.61924 | -0.12062 |
| `RVT_TT` | 0.24726 | -0.08551 |
| `RVT_FF` (provisional) | 0.67641 | -0.06374 |

The macro Liberty views are placeholders, so no slack through a memory bank is
a memory timing result. No OpenRCX extraction or post-route `klt sta` has run
on this DEF; the item 5 records are on the December 28 DEF.

## Reproduce

From the repo root at `b95c967e`:

```
<2am>/infra/aws/repo-script-submit.py --source-dir . --script layout/flow/batch-route.sh \
    --shard "2027-01-01-deck-grid 6600 VIA_IN_PIN=M1:M2 VIA_PAD_MAX_PLACEMENTS=1000000" \
    --output layout/records/2027-01-01-deck-grid-asap7-n8 --issue 190 --capacity on-demand --pip py7zr \
    --requirements layout/flow/batch-requirements.txt --wait-for-capacity 600
```

`batch-run.json`, `batch-status.json` and `batch-harness.log` are the job's
own records. One job ran; no second job has reproduced the bytes.
