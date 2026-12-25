# 2026-12-25 ASAP7 DEF-to-GDS merge alone, `ARRAY_N = 8`: did not finish, in `power_stack_repair`

Append-only record. A tool result against a predictive model, not a measurement.

**Outcome: `did_not_finish`.** `klt place-and-route <request> --from-def <DEF>`
on the committed routed DEF of `../2026-12-08-asap7-n8/`, with no OpenROAD
stage, was stopped by the 6600 s timeout (exit 124). `report.json` is `{}` and
there is no GDS, so `layer_map.resolution`, `min_area_repair` and
`via_pad_trim` are in no report.

**The pass that was running is `power_stack_repair`**
(`repair_power_stack` in klt's `place_and_route_power_stack.py`). Reported
upstream as klayout-tools#11180, with a small reproducer, and noted on
klayout-tools#10927.

| | |
|---|---|
| DEF | `../2026-12-08-asap7-n8/npu_top.def.gz`, sha256 `5a60d5592403033baf2d89e0c2d4016d4da9f36efb5beb88f7029c9400e9cb87`; unpacked `662f35f7c8695b339093f9f9971d8f9a402222e9c35d84236fd9c4c554d6524f`. That DEF was routed with klt 0.9.0 |
| Request | that record's `request.json`, unchanged (`inputs.sha256`) |
| Flow | `layout/flow/merge-def.sh` via `batch-route.sh`, source commit `9ef897e3` (`run.json`), batch job `rs-20261225T103001Z-9ef897e3-s00`, on-demand `m6i.4xlarge` |
| klt | `0.10.2`, commit `729b48415455543d2bc2fc8c4d4f29a757c20177`; PDK view and map hashes in `tool-versions.txt` |
| Runtime | 6600.0 s wall (the timeout), 6662 s job |
| Peak memory | 1,537,496 KiB (1.47 GiB), `/usr/bin/time -v` |

## Sampling method

A `faulthandler.dump_traceback_later` watchdog thread inside the klt process
(`layout/flow/stack-sampler/sitecustomize.py`), every 30 s. It does not take
the interpreter lock, so it reports during long native KLayout calls. Sample
*k* is taken about 30*k* s after klt starts. `stack-samples.txt` holds all 219
dumps (install prefix removed); `run.json` `samples.runs` is the same as a
run-length summary. A sample says where the process was at that instant, so a
pass shorter than the interval can be missed, and durations are good to about
30 s.

## Where the time went

| Samples | Approx. time | Where |
|---|---|---|
| 1 | 0.5 min | `stamp_single_pin_def_net_names` |
| 2 | 1 min | `repair_min_area` |
| 3-80 | 1.5-40 min | `repair_power_stack` > `_repair_m4_enclosure` |
| 81-219 | 40.5-110 min | `repair_power_stack` > `_repair_m3_stubs` (running when stopped) |

So `_repair_m4_enclosure` finished after about 39 min, and `_repair_m3_stubs`
had not finished after about 70 min more. How far it was from finishing is not
known. `m4_grid_repair`, `via_pad_trim` and the GDS write were never reached,
so this record says nothing about how long they take.

In the source at the pin, both sampled functions operate on a whole layer
region once per target (`m4 - landing`, `m3 - stub`, `interacting` over the
layer). The reproducer in klayout-tools#11180 shows about quadratic growth.
That explains the samples; no fixed klt has been run on this DEF to confirm
that nothing else is slow.

## What this does not show

- It does not show that the full flow finishes, and does not satisfy issue
  #105. There is no stream here.
- The full-flow records `../2026-12-23-asap7-n8/` and
  `../2026-12-24-asap7-n8/` stopped in the same klt step on their own routes.
  That they were in the same pass is an inference: they were not sampled.
  Their 9.9 GiB peak is for the whole process tree including OpenROAD, and
  this run of the merge alone peaked far lower.

## Files

`request.json`, `inputs.sha256`, `report.json` (`{}`), `run.json`,
`stack-samples.txt`, `klt.stderr.txt` (DEF-reader warnings only),
`time-v.txt`, `peak-rss.txt`, `tool-versions.txt`, `batch-image.json`,
`batch-run.json`, `batch-status.json`, `batch-harness.log`.

To repeat it:

```
layout/flow/merge-def.sh layout/records/2026-12-08-asap7-n8 \
    5a60d5592403033baf2d89e0c2d4016d4da9f36efb5beb88f7029c9400e9cb87
```
