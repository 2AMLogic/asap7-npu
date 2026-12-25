# 2026-12-07 ASAP7 place-and-route, `ARRAY_N = 8`: did not finish

Append-only record. A tool result against a predictive model, not a measurement.

**Outcome: `did_not_finish`.** The flow stopped at its own 6600 s timeout
(`klt` exit 124) in the `route` stage, with the detailed router in its 45th
optimization iteration and 395 DRC violations left. No GDS, DEF or post-route
netlist exists for this run. The second shard of the same submission,
`../2026-12-07-rerun-asap7-n8/`, is an independent clean-clone rerun that
stopped at the same point with the same violation counts.

| | |
|---|---|
| Design | `npu_top`, `ARRAY_N = 8`, from `rtl/synth/records/2026-10-27-asap7-n8/` |
| Cells | `asap7sc7p5t_28` @ `f970bd3` (Liberty normalised as in item 1); abstract macro `layout/macros/npu_sram_bank.lef`, 4 instances |
| Flow | `layout/flow/run.sh` at `e3828f9b`, as a `repo-script` job on the batch fleet: image `ami-08688417b66e0c74d` (`batch-image.json`), on-demand `m6i.4xlarge`, 16 vCPU, 16 OpenROAD threads |
| Tools | `klt 0.9.0`, OpenROAD `26Q4-1310-g98c6045c72`, Yosys 0.68+ |
| Runtime | 1:50:00 wall (the flow's timeout). Floorplan, place and CTS finished; the detailed router ran 105.3 min of it |
| Peak memory | 12,130.95 MB as the tool reports it, in the route stage (`DRT-0267`); see "Peak memory" |
| Host | batch job `rs-20261207T171042Z-e3828f9b-s00`, the only job on its instance (`batch-run.json`, `batch-status.json`) |

## Where it stopped

The route stage's transcript is
`openroad-logs/a0f5b9bf4c244457aa29c45f210a481f/stdout.log`. Global routing
converged (no overflow after five extra iterations, 9 s). The detailed router
then ran 45 of its 64 optimization iterations before the timeout:

| Iteration | 0 | 1 | 2 | 3 | 8 | 12 | 16 | 24 | 32 | 43 | 44 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| DRC violations | 49,974 | 16,608 | 14,317 | 4,083 | 1,777 | 583 | 389 | 279 | 236 | 396 | 395 |

Each iteration prints its own `elapsed time` and `cpu time` (`DRT-0267`); summed
over the 45 they are 105.3 min elapsed and 536.5 min of CPU, about 5 cores of
the 16 requested: the first four iterations ran on 10 to 14, the rest on 2 to
3. The transcript ends mid-iteration where the timeout killed the process. The
batch harness's `cpu_busy_fraction` of 0.31 over the whole job agrees.

**Macro pins off the routing grid.** The transcript reports 246 pin terms "has
no pins on routing grid" (`DRT-0418`): every pin of `g_bank_0` and `g_bank_2`.
`make-request.py` at this commit put macro origins on the placement-site grid
(0.054 um), which agrees with the M3 track pitch (0.036 um) only every third
site, so two of the four macros sat half an M3 track off. The next record runs
with macro origins on a grid both pitches divide
(`layout/flow/tests/test-make-request.py`).

## Peak memory

`run.json` says `peak_rss_kib: 1237768`. That is `/usr/bin/time -v`'s figure
and it is **not** this run's peak memory: `/usr/bin/time` accounts a child only
when its parent reaps it, and the route-stage OpenROAD process was killed with
its parent. Its own transcript reports `memory = 10563.48 (MB), peak =
12130.95 (MB)` at its last iteration, the figure in the table. `run.sh` now
samples the process tree's `VmHWM` beside `/usr/bin/time`
(`layout/flow/sample-peak-rss.py`) and `run.json` names the source it took in
`peak_rss_source`.

## Files

`request.json`, `npu_top_pnr_in.v`, `renames.json`, `tie.ys` (the flow's
inputs), `inputs.sha256`, `tool-versions.txt`, `time-v.txt`, `klt.stderr.txt`
(empty), `report.json` (`{}`: `klt` wrote no report), `stages/` (the commit and
metrics records of floorplan, place and CTS), `openroad-logs/` (the four
OpenROAD transcripts; the route stage's has no `invocation.json` because it was
killed), `batch-image.json`, `batch-run.json`, `batch-status.json`,
`batch-harness.log`.

Predicted timing at the end of CTS, a tool result only: setup WNS -0.010 ns at
the 2.0 ns flow input (`stages/npu_top_cts_metrics.json`).
