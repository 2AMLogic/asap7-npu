# 2026-12-29 ASAP7 DEF-to-GDS replay with the via-pad trim, `ARRAY_N = 8`: did not finish, klt died with SIGSEGV in `via_pad_trim`

Append-only record. A tool result against a predictive model, not a measurement.

**Outcome: `did_not_finish`.** `klt place-and-route <request> --from-def <DEF>`
on the committed routed DEF of `../2026-12-28-rerun-asap7-n8/`, at a klt that
carries the fix for klayout-tools#11779 and with `via_pad_max_placements:
1000000` in the request, ran the via-pad trim for the first time on this block
and **crashed 763 s into it**: `/usr/bin/time` reports `Command terminated by
signal 11`, klt exited 139, `report.json` is `{}` and there is no GDS.

| | |
|---|---|
| DEF | `../2026-12-28-rerun-asap7-n8/npu_top.def.gz`, sha256 `f0ace984912b38ceffeefbb995838ed9f2decea6001276e29bc0623cbb7624f1` (checked against the argument before klt ran); unpacked `e9319afc01be0cb705f3373d412d3ce5df1e1bb720309ff0a629fc362076d4d8`. Post-route netlist beside it `../2026-12-28-rerun-asap7-n8/npu_top_postroute.v`, sha256 `b1dc65aea27425188f53de706cb6538f8928efe2a93bc2f21d617c76a30840d9` |
| Request | that record's `request.json` (sha256 `ae86f9715a6dd1a24a637f3fb424750fdf7bcfa89a7dc7678c42fb3367196476`) plus one key, `via_pad_max_placements: 1000000` (`run.json` `request_overrides`); the staged copy is `request.json` here |
| Flow | `layout/flow/merge-def.sh` via `batch-route.sh`, source commit `31b17ea`, batch job `rs-20261229T111358Z-31b17ea3-s00`, on-demand `m6i.4xlarge`, 16 vCPU, the only job on its instance |
| klt | `0.10.16.dev6+g6d58cf55ed89`, pinned to `6d58cf55ed89ca5180fa3491c66f56496bca5339`, the `main` merge of klt PR #11821; the installed build was verified against the pin by `batch-route.sh` |
| Layer map | `layout/flow/asap7.map` as of #164 (sha256 `df90dde4...`, `tool-versions.txt`); KLayout's reader ignored no `LABEL` purpose this time (only `OUTLINE` and `BLOCKAGE`, `klt.stderr.txt`) |
| Runtime | 1392.93 s (23:13) wall; 1506 s job |
| Peak memory | 3,173,840 KiB (3.03 GiB), process-tree sample (`peak-rss.txt`); `/usr/bin/time -v` reports 3,173,356 KiB |

## The passes, from `klt.stderr.txt`

| Pass | Time | Result |
|---|---|---|
| `def_read` | 11.8 s | |
| `library_merge` | 0.9 s | |
| `single_pin_nets` | 26.7 s | |
| `merge_checks` | 0.1 s | |
| `min_area_repair` | 20.4 s | ran to the end |
| `power_stack_repair` | 15.7 s | |
| `m4_grid_repair` | 552.9 s | 45,333 targets |
| `via_pad_trim` | **763 s, then SIGSEGV** | never reported; `report.json` is `{}` |
| `gds_write` | not reached | |

klt wrote its progress file (`npu_top_from_def_post_route_progress.json`,
copied by the runner) with `status: in_progress`, `current_pass:
via_pad_trim`, `elapsed_s: 629.0`.

## Where the process was

The stack sampler (`layout/flow/stack-sampler/sitecustomize.py`, every 30 s)
took 43 samples; sample *k* is about 30*k* s after klt started. Samples 22 to
43 are in the trim, all under `_repair_placed_m1`:

| Samples | Approx. time | Where |
|---|---|---|
| 22 | 11 min | `repair_m1_landing_pairs` > `_repair_m1_pairs` |
| 23-42 (11 samples) | | `repair_m1_landing_pairs` > `_repair_m1_pairs` > `_landing_edges` |
| 24-36 (2 samples) | | `repair_m1_landing_pairs` > `_repair_m1_pairs` > `_repair_pair` > `_try_extensions` |
| 25-41 (3 samples) | | `repair_m1_v1_enclosures` > `_extension` > `_m1_spacing_clear` |
| 25-40 (6 samples) | | `repair_m1_v1_enclosures` > `_extension` and its callees |
| 43 | 21.5 min | `repair_m1_landing_pairs` > `_repair_m1_pairs` > `_landing_edges`, **cut mid-line** |

So the trim was iterating its M1 landing-pair repair and its V1 enclosure
repair (`_repair_placed_m1` loops over the two) when it died; the last full
sample and the cut one are in `_landing_edges`
(`place_and_route_via_tip_repair.py:34`, the index of placed `VIA_*` pads).

Two things in the log say the end was not ordinary. klt's own heartbeat
thread, which logs every 30 s, went silent for 90 s before the end: `via_pad_trim
still running (659s in stage)` is followed by `(749s in stage)` and nothing
more, and the process died 14 s later. And the sampler's 43rd dump, the one
that started at about 1290 s, stops part way through a line; the dumps due at
1320 s, 1350 s and 1380 s are not in the file at all. A dump writes straight to
the file descriptor and does not take the interpreter lock, so a healthy one
completes in about a millisecond whatever the main thread is doing.

**What this record does not say** is whether the fault was in klt's pass (a
KLayout native call under `_landing_edges` or the whole-layer M1 edge classes
that precede it) or in the sampling watchdog itself, which was writing at the
moment the process died. The second job, `../2026-12-29-repro-from-def-asap7-n8`,
died the same way with a dump in progress, 194 s into `m4_grid_repair`, a pass
this job completed: two runs of one input, two different points, each at a
dump. That makes the sampler the suspect and klt's geometry work the less likely
cause. The control is `../2026-12-29-nosampler-from-def-asap7-n8`, the same
replay with the sampler off; its README says what it came to.

## What this does not show

- No stream. The item 2 attestation keeps citing `../2026-12-28-rerun-asap7-n8`.
- It does not satisfy issue #105: `via_pad_trim` has no `status` here, and the
  residual counts (`tip_check`, M4 grid) are not reported for this run.
- The time the trim would have needed on this block is unknown; it was still
  running at 763 s. klt PR #11821's synthetic 782,076-placement layout took
  3,173 s for the whole pass.
- The peak memory is the whole klt process (no OpenROAD ran); it is not the
  trim's own figure.

## Files

`request.json` (the staged one), `inputs.sha256`, `report.json` (`{}`),
`run.json`, `npu_top_from_def_post_route_progress.json`, `klt.stderr.txt`,
`stack-samples.txt`, `time-v.txt`, `peak-rss.txt`, `tool-versions.txt`,
`batch-image.json`, `batch-run.json`, `batch-status.json`, `batch-harness.log`.

To repeat it:

```
layout/flow/batch-route.sh 2026-12-29 6600 layout/records/2026-12-28-rerun-asap7-n8 \
    f0ace984912b38ceffeefbb995838ed9f2decea6001276e29bc0623cbb7624f1 1000000
```
