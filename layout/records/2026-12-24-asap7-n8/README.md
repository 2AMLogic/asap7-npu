# 2026-12-24 ASAP7 place-and-route, `ARRAY_N = 8`, with the LEF/DEF layer map and klt v0.10.2: did not finish

Append-only record. A tool result against a predictive model, not a measurement.

**Outcome: `did_not_finish`.** This is the re-run of `../2026-12-23-asap7-n8/`
at the klt pin that record asked for: v0.10.2
(`729b48415455543d2bc2fc8c4d4f29a757c20177`, `layout/flow/batch-requirements.txt`),
which contains klt PR #9681, the change for klayout-tools#9446. The outcome is
the same as at the previous pin: every OpenROAD stage exited 0 and the route
stage committed with 0 violations, then klt's own post-route step ran
single-threaded until the flow timeout stopped it. Exit 124 after 1:50:00,
`report.json` is `{}`, and **no** DEF, GDS or post-route netlist was written.
So `layer_map.resolution`, `min_area_repair` and `via_pad_trim` are in no
report, item 2 is not re-attested from this record, and all three acceptance
criteria of issue #105 stay open.

What this run settles: the via-pad trim change was not what stood between this
flow and a stream. With it in the pin, the post-route step still did not
finish, so the cause is not that change's absence and is still not isolated.

| | |
|---|---|
| Design, cells, macro | as `../2026-12-08-asap7-n8/`: `request.json`, `npu_top_pnr_in.v`, `renames.json` and `inputs.sha256` are byte-identical to `../2026-12-23-asap7-n8/` (only the job path in `tie.ys` differs); the PDK root carries `klayout/tech/asap7.map` (`pdk-map` in `tool-versions.txt`) |
| Flow | `layout/flow/run.sh` via `batch-route.sh`, source commit `f1ff4a5f` (`run.json`), batch job `rs-20261224T020403Z-f1ff4a5f-s00`, on-demand `m6i.4xlarge`, 16 vCPU, 16 OpenROAD threads, flow timeout 6600 s |
| Tools | `klt 0.10.2` (the pin; `batch-harness.log` shows `batch-route: klt pin 729b4841...`), OpenROAD `26Q4-1310-g98c6045c72`, Yosys 0.68+ (`tool-versions.txt`) |
| Image | `ami-0acb2e711dd62cf72`, pin digest `47c3d107...` (`batch-image.json`); the submitter warned that the image is stale against the pin file of the submitting checkout (`expected_pin_digest` in `batch-run.json`), as it was for `../2026-12-23-asap7-n8/` |
| Runtime | 6600.0 s flow wall (`/usr/bin/time -v`, the flow timeout), 6662 s job; the OpenROAD chain took about 16 min, so klt's own post-route step ran for about 94 min |
| Peak memory | 10,353,616 KiB (9.9 GiB), process-tree sample (`peak-rss.txt`); `/usr/bin/time -v` reports 10,352,124 KiB |

## What the record shows

- **The pin is the one asked for.** `batch-harness.log`: `klt pin
  729b48415455543d2bc2fc8c4d4f29a757c20177 (...venv/bin/klt); klt 0.10.2`,
  and `batch-route.sh` refuses any other build. `batch-run.json` has
  `requirements_exit_code: 0`.
- **The thread-option failure stays fixed, on the tool's own record.** At
  this pin each `openroad-logs/*/invocation.json` carries the argv (klt PR
  #9768): `openroad -no_init -exit -threads 1 -metrics ...`, one `-threads`,
  and `returncode: 0` for floorplan, place, CTS and route.
- **The route is the finished record's route.** `stages/npu_top_route_metrics.json`:
  the detailed router converged in 5 iterations (31,391, 4,900, 4,331, 89, 0
  violations), 80,291 nets in the route (`route__net`), 0 unrouted, 0 route DRC violations,
  wirelength 301,019 um. The floorplan, place and CTS metrics files are
  byte-identical to `../2026-12-23-asap7-n8/`.
- **The layer map was resolved, and the DEF was being read through it.**
  `klt.stderr.txt` is byte-identical to `../2026-12-23-asap7-n8/`: no "no
  KLayout LEF/DEF layer map was resolved" warning, and five KLayout
  DEF-reader warnings instead -- no mapping for purpose `OUTLINE`, for
  `LABEL` on M4, M5 and M6, and for purpose `BLOCKAGE` in `npu_top.def`.
- **klt's post-route step did not finish.** `report.json` is `{}`, so klt
  names no step. `run.json` has `load_avg_after: 1.00 1.00 1.00`: one
  runnable thread for at least the last 15 minutes of a step OpenROAD has
  already left (`time-v.txt`: 15,844 s user CPU against 6600 s wall).

## Why it did not finish

Not isolated by this record. `../2026-12-23-asap7-n8/` stopped at a pin
without klt PR #9681 and named that difference as consistent with its
timeout. This run has PR #9681 and times out the same way, at the same wall
time, within 1 % of the same peak memory, with the same stderr. So the
via-pad trim is not the only pass of the post-route step that does not finish
on this block, or the slow step is elsewhere (the DEF-to-GDS merge itself, or
the minimum-area repair of klt PR #9475). Nothing in the outputs tells the
passes apart: the step writes no progress line and no timing, and a timeout
leaves no report to name the stage reached.

The `LABEL`, `OUTLINE` and `BLOCKAGE` purposes are not in
`layout/flow/asap7.map`; whether they matter to LVS (#25) is not known here.

## Next

The step can be run on its own at this pin: `klt place-and-route
<request.json> --from-def <routed DEF>` runs only the DEF-to-GDS merge and
its merge-time repair passes, with no OpenROAD stage. A batch job that runs
it on the committed routed DEF (`../2026-12-08-asap7-n8/npu_top.def.gz`,
gunzipped) would take the 16-minute OpenROAD chain out of every attempt and
is the shortest path to isolating the pass that does not finish.

## Files

`request.json`, `npu_top_pnr_in.v`, `renames.json`, `tie.ys` (the flow's
inputs), `inputs.sha256`, `report.json` (`{}`), `run.json`,
`tool-versions.txt`, `time-v.txt`, `peak-rss.txt`, `klt.stderr.txt`, `stages/`
(the commit and metrics records of floorplan, place, CTS and route),
`openroad-logs/` (the four OpenROAD transcripts and `invocation.json` records,
with argv at this pin), `batch-image.json`, `batch-run.json`,
`batch-status.json`, `batch-harness.log`.

Predicted timing, a tool result only, from the route stage's commit record at
the 2.0 ns flow input with estimate-only parasitics: 0 setup and 0 hold
violations. Nominal corner only, and not a signed-off stream: there is no
GDS in this record.
