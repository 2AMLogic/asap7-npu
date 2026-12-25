# 2026-12-07 ASAP7 place-and-route, `ARRAY_N = 8`, macros on the routing grid: did not finish

Append-only record. A tool result against a predictive model, not a measurement.

**Outcome: `did_not_finish`.** The flow stopped at its own 6840 s timeout
(`klt` exit 124) in the `route` stage, with the detailed router in its 48th
optimization iteration and 110 DRC violations left. No GDS, DEF or post-route
netlist exists for this run.

This is the run `../2026-12-07-asap7-n8/README.md` announces: the same flow
with the macro origins moved onto the routing grid. Two things it set out to
show are shown; the routed stream is not among them.

| | |
|---|---|
| Design | `npu_top`, `ARRAY_N = 8`, from `rtl/synth/records/2026-10-27-asap7-n8/` |
| Cells | `asap7sc7p5t_28` @ `f970bd3` (Liberty normalised as in item 1); abstract macro `layout/macros/npu_sram_bank.lef`, 4 instances |
| Flow | `layout/flow/run.sh` at `50c469cf`, as a `repo-script` job on the batch fleet: image `ami-08688417b66e0c74d` (`batch-image.json`), on-demand `m6i.4xlarge`, 16 vCPU, 16 OpenROAD threads |
| Tools | `klt 0.9.0`, OpenROAD `26Q4-1310-g98c6045c72`, Yosys 0.68+ |
| Runtime | 1:54:00 wall (the flow's timeout). Floorplan, place and CTS finished; the detailed router ran 109.2 min of it |
| Peak memory | 12,427,668 KiB, the process-tree sample (`peak-rss.txt`); see "Peak memory" |
| Host | batch job `rs-20261207T201352Z-50c469cf-s00`, the only job on its instance (`batch-run.json`, `batch-status.json`) |

## What changed against `2026-12-07-asap7-n8`

Only the four macro origins in `request.json`: `make-request.py` at this
commit puts them on a grid the placement site, the row and the track pitches of
the pin layers all divide (`y_um` 54.54 -> 54.0 for all four; `x_um` 4.158,
38.124, 72.09, 106.056 -> 4.32, 38.88, 73.44, 108.0). The netlist, the macro
LEF and everything else in the request are byte-identical (`inputs.sha256`).

**Every macro pin is on the routing grid.** The route transcript has no
`DRT-0418` line; the earlier one had 246, every pin of `g_bank_0` and
`g_bank_2`.

**The violation floor is falling, not flat.** The detailed router resets its
costs every eight iterations, which throws the count back up; the minimum
reached before each reset is the measure of progress. In
`2026-12-07-asap7-n8` it sat at 279, 236 and 245 after the third, fourth and
fifth cycle. Here:

| Cycle ends at iteration | 24 | 32 | 40 | 47 (cut by the timeout, still falling) |
|---|---|---|---|---|
| Violations at its end | 274 | 155 | 145 | 110 |

The earlier floor had stopped falling after its fourth cycle; this one has
not. That is what removing a class of violations the router cannot clear looks
like, but only a run that reaches its last iteration says whether the pins
were the whole of it. The run also needs more than the 48 iterations 6840 s
bought: the router runs up to 64 before it stops on its own, and this one was
still descending.

## Where it stopped

The route stage's transcript is
`openroad-logs/e18911e9099e44308d2d72f4e22de3ff/stdout.log`. Global routing
converged (no overflow after five extra iterations, 9 s). The detailed router
then ran 48 of its 64 optimization iterations before the timeout:

| Iteration | 0 | 1 | 2 | 3 | 8 | 12 | 16 | 24 | 32 | 40 | 44 | 47 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DRC violations | 51,887 | 15,702 | 13,547 | 3,645 | 1,413 | 610 | 368 | 274 | 155 | 145 | 142 | 110 |

Each iteration prints its own `elapsed time` and `cpu time` (`DRT-0267`);
summed over the 48 they are 109.2 min elapsed and 512.2 min of CPU, about 4.7
cores of the 16 requested: the first four iterations ran on 10 to 14,
iterations 4 to 8 on 3 to 6, and the rest mostly on 1.3 to 3 (about 5 on the
first iteration after each reset), and iteration 44 alone took 14.6 min. The
transcript
ends mid-iteration where the timeout killed the process. The batch harness's
`cpu_busy_fraction` of 0.29 over the whole job agrees.

## Why 6840 s, and what has the longer budget

The `heavy` profile's job cap is 7200 s, and `batch-route.sh` takes the flow
timeout as its argument so that boot, setup and collection fit under it; 6840 s
is that cap less the margin. This job was submitted on-demand as the hedge
against a Spot reclaim of the two `heavylong` shards of the same source
tarball, whose flow timeout is 27000 s and which are the runs that can hold
the full 64 iterations. They are jobs `rs-20261207T201124Z-50c469cf-s00` and
`-s01`; their records are separate.

## Peak memory

`run.json` says `peak_rss_kib: 12427668`, from the process-tree `VmHWM`
sampler (`layout/flow/sample-peak-rss.py`, named in `peak_rss_source`). It is
the first record that carries the engine's memory: `/usr/bin/time -v` here
reports 1,235,632 KiB, the `klt` client alone, because the route-stage
OpenROAD process was killed with its parent and never reaped. The engine's own
transcript reports `peak = 12134.93 (MB)` at its last iterations; the sample
is higher because it covers the whole tree.

## Files

`request.json`, `npu_top_pnr_in.v`, `renames.json`, `tie.ys` (the flow's
inputs), `inputs.sha256`, `tool-versions.txt`, `time-v.txt`, `peak-rss.txt`,
`klt.stderr.txt` (empty), `report.json` (`{}`: `klt` wrote no report),
`stages/` (the commit and metrics records of floorplan, place and CTS),
`openroad-logs/` (the four OpenROAD transcripts; the route stage's has no
`invocation.json` because it was killed), `batch-image.json`, `batch-run.json`,
`batch-status.json`, `batch-harness.log`.

Predicted timing at the end of CTS, a tool result only: setup WNS -0.027 ns
and TNS -0.390 ns at the 2.0 ns flow input, nominal hold slack +0.001 ns
(`stages/npu_top_cts.commit.json`).
