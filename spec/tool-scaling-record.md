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

## Fields

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `tool-scaling-record/1` |
| `record_id` | string | the file stem |
| `corrects` | string or null | `record_id` this record supersedes |
| `tool` | `"drc"` or `"lvs"` | |
| `array_size` | string | `"8x8"`, `"16x16"`, `"32x32"` or `"64x64"` (larger values are legal record values, not targets). The design record for the measured stream digest establishes the size. |
| `mode` | `"flat"` or `"hierarchical"` | |
| `layout` | object | Repo-relative `path` (null for external layouts), `sha256`, `shape_count` and `cell_count` (from `klt stats` / `klt cells`) |
| `deck` | object | `name`, `content_hash`, `rules_missing` (declared unimplemented IDs), and `rules_skipped` when available (implemented checks the report says were skipped) |
| `klt_version` | string | output of `klt --version` |
| `klayout_version` | string | |
| `host` | object | Pseudonymous `id` from klt, `cpu_cores`, `ram_gib` and concurrent load |
| `command` | string | Shell-quoted invocation with executable names, repo-relative paths and placeholders for external paths |
| `exit_code` | integer, optional | exit of the timed tool (the first flat DRC record carries it in the GNU time log) |
| `wall_seconds` | number or null | elapsed wall clock, when measured |
| `peak_rss_kib` | number or null | maximum resident set size, e.g. from `/usr/bin/time -v`, when measured |
| `outcome` | enum | `finished_clean`, `finished_violations`, `did_not_finish_timeout`, `did_not_finish_oom`, `did_not_finish_other`, `tool_error` |
| `violations` | number or null | count; null when not finished |
| `waivers` | number | waivers applied (0 if none) |
| `limit_hit` | object or null | for a did-not-finish: the `timeout_s` or confirmed memory ceiling that stopped it. Null when the ceiling or cause is unknown |
| `gap_issue` | string or null | URL of the issue filed for a did-not-finish or tool error |
| `report` | string | path of the committed `klt` report |
| `notes` | string | free text; no claim beyond the measured numbers |

A finished record carries the elapsed time and positive peak RSS measured
by its timing sidecar. A did-not-finish record still carries the elapsed time
at the kill and the last observed peak memory, measured outside the timed
process where the timing sidecar lost them; null only when the run ended
before anything could be observed. The scaling records time the tool runs.
Design timing figures are labelled "predicted".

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
