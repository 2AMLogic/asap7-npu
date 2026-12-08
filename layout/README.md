# layout

Predicted results against ASAP7, a predictive PDK. This block is never fabricated.

**No routed record exists yet.** This directory holds the place-and-route flow,
the abstract memory macro view and `records/`, the records of the `n8` route
runs, all of which stopped in the detailed router before producing a stream.
Producing the routed stream and attesting it for T1 item 2 is
[#23](https://github.com/2AMLogic/asap7-npu/issues/23). Each record is a result
in its own right (a run that does not finish is recorded, not omitted); the
flow is not a result, and no timing figure is claimed.

| Path | What |
|---|---|
| `flow/run.sh` | The one command: item 1's gate-level netlist -> routed GDS, via one `klt place-and-route` job. |
| `flow/make-pdk-root.sh` | Builds the throwaway ASAP7 PDK root (Liberty root of `rtl/synth/make-pdk-root.sh`, plus the cell LEF, tech LEF and GDS; asap7sc7p5t_28 @ `f970bd3`, decision 0001 pin). |
| `flow/prep-netlist.sh`, `flow/prep-netlist.py` | Derive the netlist OpenROAD reads from item 1's attested netlist, which is **not** modified: Yosys `hilomap` onto TIEHIx1/TIELOx1 tie cells, then the macro parameter blocks and escaped names. |
| `flow/make-request.py` | Writes the `klt place-and-route` request. The array size enters only through the synthesis record given to `run.sh`. Macro origins sit on a grid the placement site, the row and the track pitches of the macro's pin layers all divide, so every macro pin is on a routing track (`tests/test-make-request.py`). |
| `flow/gen-macro-lef.py` | Deterministic generator for `macros/npu_sram_bank.lef`. Writes to stdout; parses no arguments. |
| `flow/write-record.py` | Writes the run record: outcome, wall time, peak memory, host and load. A run that does **not** finish is recorded too, and `finished` requires klt exit 0, `status: ok` and all three artifacts copied into the record. |
| `flow/sample-peak-rss.py` | Samples the peak resident set of the run's process tree (`VmHWM`) beside `/usr/bin/time -v`, which cannot see a process the timeout killed. |
| `flow/bin/openroad` | PATH shim that caps `openroad` at `OPENROAD_THREADS` (this host is shared). Mode `755`; inert without `+x`. |
| `flow/batch-route.sh`, `flow/batch-bin/uvx` | Run the same flow as a `repo-script` batch-fleet job, where one long P&R unit fits. |
| `flow/tests/` | Regression tests for the steps that used to fail silently or misreport: the netlist prep post-conditions, the record written when `/usr/bin/time` left no output, the macro pins' track alignment and the memory sampler. Plain `python3 -I`, standard library only; run by `.github/workflows/flow-tests.yml`. |
| `macros/npu_sram_bank.lef` | Abstract macro view (`MACRO`/`PIN`/`OBS`) for the memory bank: no internal layout and no bitcell, per decision 0002. **Generated; do not hand-edit.** |

## Run it

```
layout/flow/run.sh [SYNTH_RECORD]
```

`SYNTH_RECORD` is a directory under `rtl/synth/records/` named
`<date>-asap7-n<N>`; it defaults to `rtl/synth/records/2026-10-27-asap7-n8`. The
array size `N` is parsed from that name, so the flow takes the size from the
netlist it is given. Step 2 regenerates the macro LEF and fails the run unless
it matches the committed `macros/npu_sram_bank.lef` byte for byte.

Do not run it on a shared dispatch worker: a full route is a batch-fleet job
(`layout/flow/batch-route.sh`).

### Environment

`run.sh` reads six variables:

| Variable | Default | What |
|---|---|---|
| `PDK_ROOT` | `${TMPDIR:-/tmp}/asap7-npu-pdkroot` | Throwaway ASAP7 PDK root; built by `make-pdk-root.sh` if it has no physical views. |
| `KLT_CACHE_DIR` | `${TMPDIR:-/tmp}/asap7-npu-klt-cache` | Where `klt` writes the merged Liberty. Must be under a path the `openroad` wrapper mounts (`$PWD`, `$PDK_ROOT`, `$TMPDIR`). |
| `KLT` | `klt` | The `klt` command (word-split, so it may carry arguments). |
| `RECORD_DATE` | today, UTC | Record date label. |
| `FLOW_TIMEOUT_S` | `7200` | Stop the run after this many seconds. |
| `OPENROAD_THREADS` | `2` | Thread cap applied by `flow/bin/openroad`. The default is the shared-worker cap; `batch-route.sh` raises it to the instance's core count. |

### Records

Records are written to `layout/records/<RECORD_DATE>-asap7-n<N>/` and are
**append-only**: `run.sh` refuses an existing directory and asks for a new
`RECORD_DATE`. Each record carries the request, the input hashes, the tool
versions, `/usr/bin/time -v` output, the OpenROAD transcripts and per-stage
records `klt` left (`openroad-logs/`, `stages/`) and `run.json`, whose
`outcome` is `finished` only when the routed GDS, DEF and post-route netlist
are all in the record. `peak_rss_kib` is the larger of `/usr/bin/time -v`'s
figure and the process-tree sample, because `/usr/bin/time` cannot account the
engine process a timeout kills; `peak_rss_source` says which it took. A batch
job's record also carries the image's identity (`batch-image.json`) and, in
`run.json`, the source commit it ran.
`layout/records/` is committed evidence, like `rtl/synth/records/`; the flow's
scratch directory `layout/flow/work/` is not committed.

### The records so far

All three are `did_not_finish`: each stopped at its own flow timeout inside the
detailed router, which runs up to 64 optimization iterations. Each README has
the iteration table, the peak memory and the batch job's identity.

| Record | Flow | Lane | Flow timeout | Router stopped at |
|---|---|---|---|---|
| `records/2026-12-07-asap7-n8` | `e3828f9b` | on-demand `m6i.4xlarge`, 16 threads | 6600 s | iteration 44, 395 violations; 246 macro pin terms off the routing grid |
| `records/2026-12-07-rerun-asap7-n8` | `e3828f9b` | a second shard of the same tarball | 6600 s | iteration 43, 396; the first run's count at every iteration both reach |
| `records/2026-12-07-r2-od-asap7-n8` | `50c469cf` | on-demand `m6i.4xlarge`, 16 threads | 6840 s | iteration 47, 110; no pin term off the grid, the floor still falling |

## Regenerate the macro LEF

```
python3 -I layout/flow/gen-macro-lef.py > layout/macros/npu_sram_bank.lef
```
