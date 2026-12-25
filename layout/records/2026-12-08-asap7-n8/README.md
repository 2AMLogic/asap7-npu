# 2026-12-08 ASAP7 place-and-route, `ARRAY_N = 8`: finished

Append-only record. A tool result against a predictive model, not a measurement.

**Outcome: `finished`.** `klt place-and-route` exited 0 with `status: ok`, the
detailed router converged (0 violations by its own check), and the routed GDS,
DEF and post-route netlist are in this record. This is the block's first routed
stream: the three 2026-12-07 records all stopped in the detailed router.

| | |
|---|---|
| Design | `npu_top`, `ARRAY_N = 8`, from `rtl/synth/records/2026-10-27-asap7-n8/` |
| Cells | `asap7sc7p5t_28` @ `f970bd3` (Liberty normalised as in item 1); abstract macro `layout/macros/npu_sram_bank.lef`, 4 instances |
| Flow | `layout/flow/run.sh` at `f05774c8`, as a `repo-script` job on the batch fleet: image `ami-08688417b66e0c74d` (`batch-image.json`), on-demand `m6i.4xlarge`, 16 vCPU, 16 OpenROAD threads |
| Tools | `klt 0.9.0`, OpenROAD `26Q4-1310-g98c6045c72`, Yosys 0.68+ (`tool-versions.txt`) |
| Runtime | 16:08 wall (967.67 s, `/usr/bin/time -v`), of which the detailed router ran 11:41 |
| Peak memory | 10,299,208 KiB (9.8 GiB), the process-tree sample (`peak-rss.txt`); see "Peak memory" |
| Host | batch job `rs-20261208T033150Z-f05774c8-s00`, the only job on its instance (`batch-run.json`, `batch-status.json`) |

## The stream

| File | Committed as | Raw size | sha256 of the committed file |
|---|---|---|---|
| GDS | `npu_top.gds.gz` | 141,635,136 bytes | `4e88946304e7d4d3ace33149dd044273c83ee1fca7c85e33cce098059072aaa6` |
| DEF | `npu_top.def.gz` | 132,534,425 bytes | `5a60d5592403033baf2d89e0c2d4016d4da9f36efb5beb88f7029c9400e9cb87` |
| Post-route netlist | `npu_top_postroute.v` | 339,818 lines | `a7ed2b69b8acb5197361731cad4d5522187c1921c87dc43aa925f943a2711d5e` |

The GDS and the DEF are gzip-compressed because each is over GitHub's 100 MB
per-file limit raw; KLayout reads a compressed stream by content
(`gunzip -c` also works). `klt stats` on the GDS (klt `ce6583fe`, 2026-12-08):
top cell `npu_top`, dbu 0.001 um, bounding box 159.03 um square, 709,115
polygons (24,070,592 flattened). The DEF: `COMPONENTS 660539`, `PINS 94`,
`NETS 80291`, `SPECIALNETS 2` (VDD, VSS). The netlist keeps `npu_top` as its
module and instantiates the four `npu_sram_bank` macros.

## What changed against the 2026-12-07 records

Three things, the first two in `request.json` (diff it against
`../2026-12-07-r2-od-asap7-n8/request.json`; the netlist, the macro LEF and
the rest of the request are byte-identical, `inputs.sha256`):

1. **The PDN is klt's `asap7sc7p5t` preset**, its transcription of the ORFS
   asap7 recipe: M5 straps 0.216 um wide every 5.4 um and M6 straps 0.288 um
   wide every 5.376 um, with the via stacks between M2, M5 and M6. The
   hand-written straps the request carried before put a VDD/VSS pair every
   0.56 um on M5 and every 0.96 um on M6, which left those layers one
   0.248 um and one 0.288 um gap per pitch for signals. The global router's
   per-layer resource for M5 rose from 454,183 to 680,908 and for M6 from
   224,195 to 559,366, and the detailed router, which was still at 110
   violations in its 48th iteration after 109 minutes
   (`../2026-12-07-r2-od-asap7-n8`), now converges in five iterations in
   11.7 minutes. The PDN itself grades `complete` in `report.json`
   (`power.placed.status`): 3,480 tap cells, 3,480 endcaps, 576,386 fillers,
   VDD and VSS on M1/M2 followpins with M5 and M6 straps.
2. **`pdk.sweep_corners: []`**: the post-route corner sweep is off. klt 0.9.0
   crashes in it (signal 11 in `report_check_types -max_slew -violators`)
   after a route has converged: klayout-tools#6934, closed 2026-11-22 and
   fixed in 0.10.0, which the batch image does not carry. Not reproduced
   here: this record starts from a request without the sweep.
3. The record keeps the GDS and the DEF compressed, as above. The compression
   is deterministic (no mtime, no file name in the gzip header).

## The route

The route stage's transcript is
`openroad-logs/2c8f37b2984541b5b3a9f28f8b0e7142/stdout.log`. Global routing
ended with no overflow on any layer after its extra iterations, in 4 s (the
fullest layer is M2 at 27.29 %). The detailed router then ran five of its 64
optimization iterations:

| Iteration | 0 | 1 | 2 | 3 | 4 |
|---|---|---|---|---|---|
| DRC violations | 31,391 | 4,900 | 4,331 | 89 | 0 |
| Elapsed (`DRT-0267`) | 3:23 | 3:30 | 2:59 | 1:30 | 0:16 |
| CPU | 48:53 | 48:04 | 40:57 | 19:22 | 0:33 |

For the whole stage: 11:41 elapsed and 2:37:52 of CPU, about 13.5 cores of
the 16 requested. `stages/npu_top_route_metrics.json`: 80,291 nets routed and
0 unrouted, wirelength 301,019 um, 741,208 single-cut vias, 0 antenna
violations. No macro pin is off the routing grid (no `DRT-0418` line), as in
`../2026-12-07-r2-od-asap7-n8`.

## Reproduction

`../2026-12-08-rerun-asap7-n8` is the same flow run again from the same
source tarball on a second instance. Its GDS, DEF and post-route netlist are
byte for byte this record's (the same three sha256 values). `klt diff` between
the two GDS files (klt `ce6583fe`) reports `equivalent` and `stream_identical`:
the same `stream_sha256`, the same `canonical_hash`
(`02a0dd300e99111e935c253c01e7f9a05ecd0b8cf64907852105ec3b06c15a97`), 107
cells in each and 0 differing.

## Peak memory

`run.json` says `peak_rss_kib: 10299208`, from the process-tree `VmHWM`
sampler (`layout/flow/sample-peak-rss.py`, named in `peak_rss_source`). The
run finished, so `/usr/bin/time -v` also reaped the engine and reports
10,297,568 KiB; the engine's own transcript reports `peak = 10056.22 (MB)`.
The three agree within 0.2 %.

## Limits of this stream, for #24, #25 and #26

- **No KLayout LEF/DEF layer map.** The PDK root `layout/flow/make-pdk-root.sh`
  builds carries none, so klt wrote the routing layers and vias with KLayout's
  sequential default layer numbers, which may overlap the PDK's device layers;
  `report.json` says `layer_map.resolution: none` and its second warning says
  DRC results on this GDS are unreliable. klt's minimum-area repair and
  via-pad trim did not run for the same reason (`min_area_repair` and
  `via_pad_trim` both `status: skipped`). A DRC record needs a layer map in
  the PDK root and a re-run of this flow.
- **No post-route corner sweep** (`corners: []`): the across-corners worst
  setup and hold slack are null. Drop `sweep_corners: []` once the batch
  image's klt is 0.10.0 or later.
- **No path through the memory banks is timed**: `macros[].lib` is null.
- **Antenna repair did not run** (`antenna_diode: null`); the check ran.
- 157 single-pin nets whose one pin klt could not resolve to a DEF name
  (`def_net_names.unresolved_single_pin_nets`, the `act_*` bits), which an
  LVS run has to account for.
- No metal density fill, and density rules are not evaluated.

## Files

`npu_top.gds.gz`, `npu_top.def.gz`, `npu_top_postroute.v` (the stream),
`request.json`, `npu_top_pnr_in.v`, `renames.json`, `tie.ys` (the flow's
inputs), `inputs.sha256`, `report.json`, `run.json`, `tool-versions.txt`,
`time-v.txt`, `peak-rss.txt`, `klt.stderr.txt` (the two warnings above),
`stages/` (the commit and metrics records of floorplan, place, CTS and route),
`openroad-logs/` (the four OpenROAD transcripts), `batch-image.json`,
`batch-run.json`, `batch-status.json`, `batch-harness.log`.

Predicted timing, a tool result only, at the 2.0 ns flow input with
estimate-only parasitics: after CTS 23 setup violations, worst slack -0.027 ns
(`stages/npu_top_cts_metrics.json`); after routing 0 setup and 0 hold
violations, worst setup slack +0.2425 ns, worst hold slack +0.0424 ns, clock
skew 0.019 ns (`stages/npu_top_route_metrics.json`). Nominal corner only.
