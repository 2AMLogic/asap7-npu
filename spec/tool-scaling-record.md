# Tool-scaling record format

**Status: proposed.** This file defines a format only. No runs are recorded
here.

The question this repo answers is how `klt` DRC and LVS behave on a very large,
very regular layout. Every DRC and LVS run is recorded, at every array size, as
evidence in its own right. A run that does not finish is a result: record it
and file the gap. Records are **append-only**; a wrong record is corrected by a
new record that references it, never edited.

## Where

`layout/tool-scaling/<YYYY-MM-DD>-<tool>-<N>x<N>-<mode>-<seq>.json`, one file per
run, committed with the run's report. A correction takes a fresh sequence,
sets `corrects` to the superseded record ID, and cites the original run's
report and sidecars. Count the execution once in a sweep.

External layouts use `layout/tool-scaling/external/<YYYY-MM-DD>-<tool>-<source>-<mode>-<seq>.json`.
The source slug identifies the release in filenames. The digest and source fields
below identify its bytes. Only this block's records enter the array-size sweep.
[Decision 0010](decisions/0010-external-layout-scale-records.md)

## Fields

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `tool-scaling-record/1` |
| `record_id` | string | the file stem |
| `corrects` | string or null | `record_id` this record supersedes |
| `tool` | `"drc"` or `"lvs"` | |
| `array_size` | string or null | `"8x8"`, `"16x16"`, `"32x32"` or `"64x64"` (larger values are legal record values, not targets). The design record for the measured stream digest establishes the size. Use null for another design. |
| `mode` | `"flat"` or `"hierarchical"` | |
| `executed_mode` | string or null, optional | Mode confirmed by the engine. Null for a pre-launch refusal. |
| `layout` | object | Repo-relative `path` (null for external layouts), `sha256`, `shape_count` and `cell_count`. Cite the count source and convention when using a stream study in place of `klt stats` / `klt cells`. |
| `layout.external` | object, external layouts only | Source `repo` URL, release tag (`release`), full tag `commit`, release `asset` filename and `licence`. Give `licence_commit` when the licence is recorded at a different revision. `layout.sha256` covers the exact downloaded asset, including compression. |
| `deck` | object | `name`, `content_hash`, `rules_missing` (declared unimplemented IDs), and `rules_skipped` when available (implemented checks the report says were skipped) |
| `klt_version` | string or null | Output of `klt --version` on the execution host |
| `klayout_version` | string or null | KLayout version on the execution host |
| `host` | object or null | Pseudonymous `id` from klt, `cpu_cores`, `ram_gib` and concurrent load |
| `command` | string | Shell-quoted invocation with executable names, repo-relative paths and placeholders for external paths |
| `exit_code` | integer, optional | exit of the timed tool (the first flat DRC record carries it in the GNU time log) |
| `wall_seconds` | number or null | elapsed wall clock, when measured |
| `peak_rss_kib` | number or null | maximum resident set size, e.g. from `/usr/bin/time -v`, when measured |
| `outcome` | enum | `finished_clean`, `finished_violations`, `did_not_finish_timeout`, `did_not_finish_oom`, `did_not_finish_other`, `tool_error`, `not_started` (submission refused before the tool ran on a worker) |
| `violations` | number or null | count; null when not finished |
| `waivers` | number | waivers applied (0 if none) |
| `limit_hit` | object or null | The confirmed limit that stopped the attempt. Use `timeout_s` or `ram_gib` for a worker run and `batch_input_cap_bytes` for a batch packaging refusal. Null when the ceiling or cause is unknown. |
| `gap_issue` | string or null | URL of the issue filed for a refusal, unfinished run or tool error |
| `report` | string | Path of the committed report or diagnostic |
| `submission` | object, optional | Submit-client versions and measurements for a pre-launch refusal, as described below |
| `notes` | string | free text; no claim beyond the measured numbers |

A finished record carries the elapsed time and positive peak RSS measured
by its timing sidecar. A did-not-finish record still carries the elapsed time
at the kill and the last observed peak memory, measured outside the timed
process where the timing sidecar lost them; null only when the run ended
before anything could be observed. The scaling records time the tool runs.
Design timing figures are labelled "predicted".

For a pre-launch refusal, `mode` is the request and `executed_mode` is null.
Set worker `host`, tool versions, wall time, peak RSS and `violations` to
null. Put the client's versions, exit code, wall seconds and externally
measured peak RSS (KiB) in `submission`. Record the command and link the
filed gap in `gap_issue`. For `batch_input_too_large`, set
`limit_hit.batch_input_cap_bytes` to the ceiling reported by the client.
The deck hash identifies the selected file. A `deck.spec` path may supply
its declared `rules_missing` list when no checks executed.

Commit the measurement harness and its sidecars with the refusal. Point
`submission.measurement` to the timing capture and `report` to the client's
stderr. For the external DRC requests,
[`measure-drc-submission.py`](../layout/flow/measure-drc-submission.py) writes
`<record_id>.time.json` with the command, input sizes and hashes, versions,
exit code, elapsed nanoseconds and peak RSS. It saves the original stderr
bytes in `<record_id>.stderr.txt`. Divide `elapsed_ns` by 1,000,000,000 for
`submission.wall_seconds`.

The two original submissions in [decision 0010](decisions/0010-external-layout-scale-records.md)
predate `batch_input_cap_bytes` and retain a null `limit_hit`. The
[flat](../layout/tool-scaling/external/2026-12-31-drc-chip-v1p1-flat-1.report.json)
and [hierarchical](../layout/tool-scaling/external/2026-12-31-drc-chip-v1p1-hierarchical-1.report.json)
summaries give the 67,108,864-byte cap in `stderr.error.message` and replace
the scratch path with `<batch-root>`. The repeats preserve the raw stderr,
including the scratch path, so readers can check the exact client output.

An external run whose input the worker fetches itself keeps a `.worker.json`
sidecar with the submit command, job ID, verified asset and deck digests,
tool versions and host. Its `.batch-run.json`, timing and log sidecars sit
beside it. `layout/flow/write-external-drc-record.py` derives the record's
outcome and measurements from them.

## Sweep

Each of these is run, flat and hierarchical, for both DRC and LVS:

| Array size | Role |
|---|---|
| 8 x 8 (`ARRAY_N = 8`) | ratified size (decision 0005, `65d9e28`) |

Larger sizes (16 x 16, 32 x 32, 64 x 64) are not targets, fallbacks or
stretches: `spec/npu.md` "Array size" sets none. They are legal `array_size`
values so that a record can be written if a larger size is added by a new
decision record; until then none is swept.

A size that is not reached because an earlier size did not finish gets a
`did_not_finish_*` record at the earlier size and a note in the later one; it
is not silently omitted. Additional intermediate sizes may be added to locate
where a run stops finishing; they follow the same format.

## Rules

- Measure peak memory from outside the tool (`/usr/bin/time -v` or equivalent), not from the tool's own report.
- This host class is shared; keep runs modest, note the load, and do not run a grid in parallel by hand.
- Never present a tool-scaling figure as a measurement of silicon: ASAP7 is a predictive PDK and the block is never fabricated.
