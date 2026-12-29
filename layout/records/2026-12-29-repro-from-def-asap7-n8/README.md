# 2026-12-29 ASAP7 DEF-to-GDS replay with the via-pad trim, `ARRAY_N = 8`, second job: did not finish, klt died with SIGSEGV in `m4_grid_repair`

Append-only record. A tool result against a predictive model, not a measurement.

**Outcome: `did_not_finish`.** This is a second batch job of the same commit,
request, DEF and klt pin as `../2026-12-29-from-def-asap7-n8`, launched to
reproduce that replay byte for byte. It was meant as the reproduction of a
finished stream and is kept under the label the job was given. It died the same
way, `Command terminated by signal 11` (klt exit 139, `report.json` is `{}`, no
GDS), during `m4_grid_repair`, which the first job completed in 552.9 s.
The via-pad trim was never reached here.

| | |
|---|---|
| DEF | `../2026-12-28-rerun-asap7-n8/npu_top.def.gz`, sha256 `f0ace984912b38ceffeefbb995838ed9f2decea6001276e29bc0623cbb7624f1` (checked); post-route netlist beside it, sha256 `b1dc65aea27425188f53de706cb6538f8928efe2a93bc2f21d617c76a30840d9` |
| Request | as the first job's: the source record's `request.json` plus `via_pad_max_placements: 1000000` (`run.json` `request_overrides`) |
| Flow | `layout/flow/merge-def.sh` via `batch-route.sh`, source commit `31b17ea`, batch job `rs-20261229T112131Z-31b17ea3-s00`, on-demand `m6i.4xlarge`, the only job on its instance |
| klt | `0.10.16.dev6+g6d58cf55ed89`, pinned to `6d58cf55ed89ca5180fa3491c66f56496bca5339` |
| Runtime | 345.85 s (5:46) wall; 405 s job |
| Peak memory | 1,559,920 KiB (1.49 GiB), `/usr/bin/time -v` |

## The passes, from `klt.stderr.txt`

`def_read` 11.9 s, `library_merge` 0.9 s, `single_pin_nets` 26.9 s,
`merge_checks` 0.1 s, `min_area_repair` 21.6 s, `power_stack_repair` 16.3 s,
then `m4_grid_repair` found 45,333 targets. Its last heartbeat reported
16,093 targets processed at 193 s in the pass and 272 s overall. The progress
file says `in_progress`, `current_pass: m4_grid_repair`, `elapsed_s: 78.2`.
The tenth 30 s stack dump followed that heartbeat. GNU time recorded 345.85 s
for the command. The exact fault time is unknown.

## Where the process was, and what it shares with the first job

The stack sampler took 10 samples. The last four are in `m4_grid_repair`:
`_adds_family_violation`, `_repair_polygon`, `touching`, and the tenth is
`place_and_route_power_stack_index.py`, **cut mid-line**.

That is the signature the first job left: both processes died at the instant
the sampler's watchdog thread was writing a dump, in a different pass each
time. The watchdog (`faulthandler.dump_traceback_later`) walks every thread's
Python frames without taking the interpreter lock, so a dump taken while the
main thread is pushing and popping frames quickly, as the index-based repairs
do, reads a chain that is being changed under it. The earlier
`../2026-12-25-from-def-asap7-n8` run took 219 dumps without harm while its
main thread sat in long native calls.

So two same-input runs died by SIGSEGV at two different points, each with a
dump in progress: the fault is not deterministic in klt's geometry work, and the
sampler is the suspect. The control is `../2026-12-29-nosampler-from-def-asap7-n8`,
the same replay with the sampler off; its README says what it came to.

## What this does not show

- No stream, and no reproduction: there is nothing to compare with the first
  job, which wrote no GDS either.
- This job left item 2 on `../2026-12-28-rerun-asap7-n8`. The later replay
  with the sampler off supplied the stream for #105.

## Files

`request.json`, `inputs.sha256`, `report.json` (`{}`), `run.json`,
`npu_top_from_def_post_route_progress.json`, `klt.stderr.txt`,
`stack-samples.txt`, `time-v.txt`, `peak-rss.txt`, `tool-versions.txt`,
`batch-image.json`, `batch-run.json`, `batch-status.json`, `batch-harness.log`.
