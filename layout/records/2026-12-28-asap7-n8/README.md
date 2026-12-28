# 2026-12-28 ASAP7 place-and-route, `ARRAY_N = 8`, with the LEF/DEF layer map at the klt pin past the power-stack fix: did not finish, in `m4_grid_repair`

Append-only record. A tool result against a predictive model, not a measurement.

**Outcome: `did_not_finish`.** klt was stopped by the flow timeout: exit 124
after 6600 s, `report.json` is `{}`, and no DEF, GDS or post-route netlist was
written. Every OpenROAD stage exited 0, the route committed with 0 violations,
and the post-route corner sweep ran at its three corners. klt's DEF-to-GDS
merge then finished six of its passes, `power_stack_repair` among them in
16.1 s, and spent the rest of the run in its seventh, `m4_grid_repair`: still
running 5494 s after it started when the timeout ended the flow.

What this run settles, against `../2026-12-27-asap7-n8/` and
`../2026-12-24-asap7-n8/`:

- **The power-stack fix holds on this block.** `power_stack_repair` is the
  pass that held 217 of the 219 stack samples of
  `../2026-12-25-from-def-asap7-n8/` at v0.10.2 and never finished; here it
  took 16.1 s.
- **The floorplan stop of December 27 is gone.** klt's macro pin gap probe
  ran in its own OpenROAD process and returned its measurements, and no
  transcript carries `ORD-2008`.
- **The pass that does not finish is now `m4_grid_repair`**, named by klt's
  own progress lines. It is filed upstream as
  [klayout-tools#11644](https://github.com/2AMLogic/klayout-tools/issues/11644).

So all three acceptance criteria of issue #105 stay open, item 2 is still the
December 8 GDS, and `via_pad_trim`, `dbu_refine` and `gds_write` have still
never been reached on this block.

| | |
|---|---|
| Design, cells, macro | as `../2026-12-27-asap7-n8/`: `request.json`, `npu_top_pnr_in.v`, `renames.json` and `inputs.sha256` are byte-identical (only the job path in `tie.ys` differs). The PDK root carries `klayout/tech/asap7.map` (`pdk-map` in `tool-versions.txt`) |
| Flow | `layout/flow/run.sh` via `batch-route.sh`, source commit `37ef3e7f` (`run.json`), batch job `rs-20261228T011139Z-37ef3e7f-s00`, on-demand `m6i.4xlarge`, 16 vCPU, 16 OpenROAD threads, flow timeout 6600 s (reached) |
| klt | `344c97a398c820ed6f98eae5a5d647b417f88642`, the `main` merge commit of klt PR #11135 (klayout-tools#11124), which contains `761504d9` (klt PR #11208, klayout-tools#11180); installs as `klt 0.10.14.dev852+g344c97a398c8` (`batch-harness.log`). No tagged release contains it (v0.10.13 predates it) |
| Other tools | OpenROAD `26Q4-1310-g98c6045c72`, Yosys 0.68+ (`tool-versions.txt`) |
| Image | `ami-0acb2e711dd62cf72`, pin digest `47c3d107...` (`batch-image.json`); the submitter warned that the image is stale against the pin file of the submitting checkout (`expected_pin_digest` in `batch-run.json`), as for every record since December 23 |
| Runtime | 6600.0 s flow wall (`/usr/bin/time -v`, the flow timeout); 6666 s job. The OpenROAD chain took about 17 min, so the merge ran about 92 min, all but its first 79 s in `m4_grid_repair` |
| Peak memory | 10,531,112 KiB (10.0 GiB), the process-tree sample (`peak-rss.txt`); `/usr/bin/time -v` reports 10,529,736 KiB |

## The merge, pass by pass

`klt.stderr.txt` carries one `started` and one `finished in` line per pass
(klayout-tools#10927), and a `still running` heartbeat every 30 s for a pass
that outlives one. Seconds are from the start of the merge.

| Pass | Started | Took |
|---|---|---|
| `def_read` | 0 s | 12.0 s |
| `library_merge` | 12 s | 0.9 s |
| `single_pin_nets` | 13 s | 28.8 s |
| `merge_checks` | 42 s | 0.1 s |
| `min_area_repair` | 42 s | 20.8 s |
| `power_stack_repair` | 63 s | 16.1 s |
| `m4_grid_repair` | 79 s | at least 5494 s; running at the timeout |
| `via_pad_trim`, `dbu_refine`, `gds_write` | not reached | |

The last line is `m4_grid_repair still running (5494s in stage, 5572s total)`.
With a heartbeat every 30 s, the merge began between 1000 s and 1030 s into
the flow, and `m4_grid_repair` held it for about 5500 s of the 6600 s.

## What the record shows

- **The pin is the one asked for.** `batch-harness.log`: `batch-route: klt
  pin 344c97a398c820ed6f98eae5a5d647b417f88642 (...venv/bin/klt); klt
  0.10.14.dev852+g344c97a398c8`, and `batch-route.sh` refuses any other
  build. `batch-run.json` has `requirements_exit_code: 0`.
- **The macro pin gap probe no longer ends the floorplan stage.** It ran as
  its own OpenROAD process (`openroad-logs/7bb2438d...`, script
  `pnr_npu_top_floorplan_macro_gaps.tcl`, `returncode: 0`): the eight
  `KLT_MACRO_GAP_WIRED` lines that preceded December 27's `ORD-2008` are
  followed there by four `KLT_MACRO_GAP` measurements, and no transcript
  contains `ORD-2008`. `stages/npu_top_floorplan.commit.json` has
  `macro_pin_tracks.status: measured` with 0 pins off their tracks.
- **Each of the nine OpenROAD invocations carries one `-threads` and
  `returncode: 0`**: floorplan, the gap probe, place, CTS, route, the
  three-corner sweep and its aggregate (`openroad-logs/*/invocation.json`).
- **The route converged.** `openroad-logs/805e872b.../stdout.log`: the
  detailed router ran five of its 64 optimization iterations.

  | Iteration | 0 | 1 | 2 | 3 | 4 |
  |---|---|---|---|---|---|
  | DRC violations | 33,296 | 5,180 | 4,170 | 114 | 0 |

  `stages/npu_top_route_metrics.json`: 80,511 nets in the route, 0 route DRC
  violations, wirelength 298,855 um, 741,673 single-cut vias, 0 antenna
  violations; detailed routing 11:27 elapsed (`DRT-0267`), the stage 738 s
  (`DRT-0501`).
- **The layer map was resolved and the DEF read through it.** `klt.stderr.txt`
  has no "no KLayout LEF/DEF layer map was resolved" warning, and the same
  five KLayout DEF-reader warnings as `../2026-12-24-asap7-n8/` (no mapping
  for purpose `OUTLINE`, for `LABEL` on M4, M5 and M6, and for
  `BLOCKAGE`). `min_area_repair` ran as a pass, where `../2026-12-08-asap7-n8/`,
  written without a map, reports it `skipped` (its klt has no
  `power_stack_repair` at all). The statuses of both, and
  `layer_map.resolution`, are in no report: the one that would carry them
  was never written.
- **`m4_grid_repair` did not finish.** 183 heartbeat lines, the last at 5494 s
  in the pass. `run.json` has `load_avg_after: 1.00 1.00 1.00`: one runnable
  thread for at least the last 15 minutes, after `time-v.txt` shows 16,148 s
  of user CPU over 6600 s of wall.

## The corner sweep, for the first time on `n8`

The request sweeps `RVT_SS`, `RVT_TT` and `RVT_FF` after the route
(`../2026-12-08-asap7-n8/` had `sweep_corners: []`). It completed here, in
`stages/npu_top_route_corner_*_metrics.json` and the `corners` block of
`stages/npu_top_route.commit.json`:

| Corner | Worst setup slack (ns) | Worst hold slack (ns) | Max-transition violations |
|---|---|---|---|
| `RVT_TT` | +0.2396 | -0.0889 | 0 |
| `RVT_SS` | -0.6281 | -0.1257 | 640 |
| `RVT_FF` | +0.6729 | -0.0659 | 0 |

Across the corners: worst setup -0.62807 ns, worst hold -0.12566 ns, 76 hold
violations. These are the flow's own predicted figures at the 2.0 ns input
with estimated parasitics and placeholder macro views: a tool result, not an
item 5 record, and no path through a memory bank is timed.

## Why it did not finish

`m4_grid_repair` is klt's repair of the router's off-grid M4 (klt PR #7817,
`place_and_route_m4_grid.py`). Read at `344c97a3`, where it was last changed
on 2026-12-06, it has the shape klayout-tools#11180 described for
`repair_power_stack`: `others = m4 - poly_region` against the whole merged
layer for each target, `m4.interacting(context).merged()` for each candidate
band, `m4 = (m4 + patch).merged()` for each repaired target, and a Region
boolean per x-slab for every merged M4 polygon, targets or not.

Not isolated by this record: the run carries no stack samples, so which of
those holds the pass, and how many targets the scan found, are not known
here. Filed upstream as
[klayout-tools#11644](https://github.com/2AMLogic/klayout-tools/issues/11644),
with the pass timings above and no reproducer.

## Next

Per issue #105: once klayout-tools#11644 is closed, move
`layout/flow/batch-requirements.txt` to a commit that contains its fix and
run once more. The OpenROAD chain and the merge's first six passes took about
20 min at this pin; the passes after `m4_grid_repair` have not run on this
block, so whether they fit in the rest of the timeout is not yet shown.

## Files

`request.json`, `npu_top_pnr_in.v`, `renames.json`, `tie.ys` (the flow's
inputs), `inputs.sha256`, `report.json` (`{}`), `klt.stderr.txt` (the merge's
progress lines and the DEF-reader warnings), `run.json`, `tool-versions.txt`,
`time-v.txt`, `peak-rss.txt`, `stages/` (the commit and metrics records of
floorplan, place, CTS and route, with the three corner and the aggregate
metrics), `openroad-logs/` (nine transcripts, each with its
`invocation.json`), `batch-image.json`, `batch-run.json`,
`batch-status.json`, `batch-harness.log`. There is no stream: no GDS, DEF or
post-route netlist was written.
