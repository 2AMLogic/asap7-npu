# 2026-12-08 ASAP7 place-and-route rerun, `ARRAY_N = 8`: finished, identical stream

Append-only record. A tool result against a predictive model, not a measurement.

**Outcome: `finished`, and byte for byte the stream of
`../2026-12-08-asap7-n8`.** This is the reproduction run: the same flow, from
the same source tarball, as a second `repo-script` shard on its own instance,
launched 19 seconds after the first. Its routed GDS, DEF and post-route
netlist have the first record's three sha256 values, so the flow reproduces
the committed stream from a clean extraction of its source.

| | |
|---|---|
| Design | `npu_top`, `ARRAY_N = 8`, from `rtl/synth/records/2026-10-27-asap7-n8/` |
| Flow | `layout/flow/run.sh` at `f05774c8`, batch job `rs-20261208T033150Z-f05774c8-s01`, on-demand `m6i.4xlarge` in `us-east-1f`, 16 vCPU, 16 OpenROAD threads (`batch-run.json`, `batch-status.json`) |
| Tools | `klt 0.9.0`, OpenROAD `26Q4-1310-g98c6045c72`, Yosys 0.68+ |
| Runtime | 15:55 wall (954.53 s) |
| Peak memory | 10,403,856 KiB (9.9 GiB), the process-tree sample (`peak-rss.txt`) |

## What is compared

| File | sha256, this record = `../2026-12-08-asap7-n8` |
|---|---|
| `npu_top.gds.gz` | `4e88946304e7d4d3ace33149dd044273c83ee1fca7c85e33cce098059072aaa6` |
| `npu_top.def.gz` | `5a60d5592403033baf2d89e0c2d4016d4da9f36efb5beb88f7029c9400e9cb87` |
| `npu_top_postroute.v` | `a7ed2b69b8acb5197361731cad4d5522187c1921c87dc43aa925f943a2711d5e` |

`cmp` finds no difference in any of the three, nor in `request.json`,
`npu_top_pnr_in.v`, `renames.json`, `inputs.sha256`, `klt.stderr.txt`,
`tool-versions.txt` and `batch-image.json`. `report.json` differs only in
`engine_logs` (the invocation ids of the transcripts); `tie.ys` only in the
job directory it names (`/var/tmp/eda-job-<job id>/src/...`); the stage
`*.commit.json` in those ids and paths; `stages/npu_top_route_metrics.json`
only in the global router's wall-time fields (every design and timing figure
is the same). `time-v.txt` and `peak-rss.txt` are this run's own.

`klt diff` on the two GDS files (klt `ce6583fe`) reports `equivalent` and
`stream_identical`: the same `stream_sha256`, the same `canonical_hash`
(`02a0dd300e99111e935c253c01e7f9a05ecd0b8cf64907852105ec3b06c15a97`), 107
cells in each, 0 differing.

## The route, as the first record's

The detailed router ran the same five iterations with the same violation
counts (31,391 / 4,900 / 4,331 / 89 / 0), the same wirelength (301,019 um)
and the same predicted slacks (worst setup +0.2425 ns, worst hold +0.0424 ns,
nominal corner). Nothing in the stream differs between the two runs.

The limits of the stream are those listed in
`../2026-12-08-asap7-n8/README.md`.

## Files

As `../2026-12-08-asap7-n8`, including the stream and the batch job's
identity (`batch-image.json`, `batch-run.json`, `batch-status.json`,
`batch-harness.log`).
