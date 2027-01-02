# layout

Predicted results against ASAP7, a predictive PDK. This block is never fabricated.

**The routed `n8` stream is the January 1 route on the DRC deck's grid.**
[`records/2027-01-01-deck-grid-asap7-n8`](records/2027-01-01-deck-grid-asap7-n8/)
holds the routed GDS, DEF and post-route netlist of one batch-fleet route with
the pinned klt: M4-M7 tracks and PDN straps on the adopted deck's grid,
router via-in-pin on M1-M2, the mapped layers, the via-pad trim run, 0.00025 µm
per database unit. It is the stream attested for item 2 (#190). Its 94
top-level pin names are on the text layers, its tip check counts 24 hits and
its M4 repair leaves 15 targets. No second job has reproduced its bytes.

**The stream before it** was a replay of the December 28 route.
`records/2026-12-28-rerun-asap7-n8` holds that route's GDS,
DEF and post-route netlist, and `records/2026-12-28-repro-asap7-n8` is a second
run on its own instance whose three files are byte for byte the same. Their
DEF supplied the [0.00025 µm stream](records/2027-01-01-finfet-grid-from-def-asap7-n8/)
attested until #190,
a batch-fleet DEF replay with the pinned klt, the mapped layers and the same
via-trim bound as the [0.001 µm replay](records/2026-12-29-nosampler-from-def-asap7-n8/).
A [dispatch-worker replay](records/2026-12-30-worker-grid-from-def-asap7-n8/)
two days earlier wrote the same bytes. The DEF's 94 top-level pin names are
present on the text layers. The tip check counts 8,904 hits and the M4 repair
leaves 44,777 grid targets. The grid is refined at writeout, so both streams
keep the 1 nm rounding of the merge (each record lists its limits). Two
earlier replays of the same DEF are recorded in `records/2026-12-29-from-def-asap7-n8` and
`records/2026-12-29-repro-from-def-asap7-n8`: both died with SIGSEGV while
`merge-def.sh`'s stack sampler was writing a dump, which is why the sampler is
off by default. The earlier finished records,
`records/2026-12-08-asap7-n8` and `records/2026-12-08-rerun-asap7-n8`, were
written without the map. The three
`records/2026-12-07-*` records, `records/2026-12-08-r3-asap7-n8`,
`records/2026-12-10-asap7-n8`, `records/2026-12-23-asap7-n8` and
`records/2026-12-24-asap7-n8` did not
finish and are kept as results in their
own right (a run that does not finish is recorded, not omitted). So is the
merge-only `records/2026-12-25-from-def-asap7-n8`, which stopped in klt's
`power_stack_repair` pass. At a klt that carries the fix for that pass,
`records/2026-12-27-asap7-n8` stopped in the floorplan stage and
`records/2026-12-28-asap7-n8`, which got past it, stopped in klt's
`m4_grid_repair` pass; both are kept the same way. The P&R stage reports use
estimated parasitics. The [post-route STA records](#post-route-sta) evaluate
the predicted clock targets with the December 28 routed DEF and its OpenRCX
extraction; none has run on the January 1 route.
**The stream is not DRC clean**: see [DRC](#drc).

| Path | What |
|---|---|
| `flow/run.sh` | The one command: item 1's gate-level netlist -> routed GDS, via one `klt place-and-route` job. |
| `flow/merge-def.sh` | The DEF-to-GDS merge alone on a committed routed DEF (`klt place-and-route --from-def`, no OpenROAD stage), with its own record `records/<date>-from-def-asap7-n<N>`. Pass a finished route record and the sha256 of its committed `npu_top.def.gz`. Before klt starts, the runner checks the DEF and post-route netlist against the route's `artifact_sha256`. The replay records both verified hashes and the source request's hash. It stages the ASAP7 extraction grid (`output_dbu_um: 0.00025`) and, when supplied, the via-trim bound (`VIA_PAD_MAX_PLACEMENTS`). The record retains the effective request and lists each changed field in `run.json.request_overrides`. |
| `flow/stack-sampler/sitecustomize.py`, `flow/write-merge-record.py`, `flow/record_common.py` | `merge-def.sh`'s Python stack sampler (a `faulthandler` watchdog thread inside klt, which reports while a native call holds the interpreter lock; **off by default** since two 2026-12-29 replays died with SIGSEGV at a dump, armed by a positive `KLT_STACK_INTERVAL_S`), its record writer, and the timing and copy code shared with `write-record.py`. `record_common.py` holds the one copy of the GNU `time -v` decoding: the record steps of `sta-preroute.sh` and `postroute-sdf.sh` call it from their heredocs too, and new SDF records inventory its source hash (`tests/test-record-common.py`). |
| `flow/runner-setup.sh` | Shared synthesis-record validation, append-only guard, environment defaults, `klt` command selection and PDK-root setup. `check_macro_views` regenerates the macro LEF and three placeholder Liberty views in scratch and stops route and STA runners with exit 1 if the bytes differ from the committed views. The STA runners stage the validated views together under `sta-inputs/`. Route, DEF-to-GDS merge and pre-route STA each use one bounded `klt --version` probe for both `tool-versions.txt` and `run.json`. See `tests/test-runner-setup.py` and `tests/test-merge-def.py`. |
| `flow/spef_common.py` | The one copy of the archived OpenRCX SPEF unpack-and-hash code, for the two flows that read a committed `npu_top.spef.gz` back: `postroute-sdf.sh` (from its heredoc) and `sta-postroute.py`. Each caller passes the `*DATE` lines it drops and keeps its own acceptance rule: the SDF export drops every `*DATE` line and asks only that the record's `without *DATE:` digests equal its normalized digest, STA replay drops OpenRCX's own `*DATE` line and also pins the raw first pass. The exporter unpacks the archive once and hands OpenROAD the file it checked; records of both flows inventory the module (`tests/test-postroute-sdf.py`, `tests/test-sta-postroute.py`). |
| `flow/sta-postroute.sh`, `flow/sta-postroute.py`, `flow/sta-postroute-request.json`, `flow/sta-postroute-rcx.tcl` | Multi-corner STA on the routed DEF identified by `DEF_RECORD` and its recorded synthesis input. Set `PERIOD_NS` (default 2.0) and `STA_SPEF` (`extracted`, an extraction record directory, or `none`). Each run reserves `records/<RECORD_DATE>-sta-postroute[-nospef]-asap7-n<N>/`. |
| `flow/make-pdk-root.sh` | Builds the throwaway ASAP7 PDK root (Liberty root of `rtl/synth/make-pdk-root.sh`, plus the cell LEF, tech LEF and GDS; asap7sc7p5t_28 @ `f970bd3`, decision 0001 pin). |
| `flow/prep-netlist.sh`, `flow/prep-netlist.py` | Derive the OpenROAD input from item 1's attested netlist. Yosys removes unused bus slices and aliases, then maps live constants to TIEHIx1/TIELOx1. The Python step rewrites the memory instances for their LEF views. Run the Yosys regression with `python3 -I layout/flow/tests/test-prep-ties.py`. |
| `flow/make-request.py` | Writes the `klt place-and-route` request on the 0.00025 µm output grid required by the ASAP7 FinFET deck. The array size enters only through the synthesis record given to `run.sh`; the PDN is klt's `asap7sc7p5t` preset; the post-route corner sweep covers `RVT_SS`, `RVT_TT` and `RVT_FF` (FF provisional), each with the macro's placeholder Liberty view; the route itself is at `RVT_TT`. The M4-M7 tracks are on the adopted DRC deck's grid (offsets 0.012 µm on M4 and M5, 0.016 µm on M6 and M7), and the core origin is (2.268, 1.08) µm, where the preset's M5 and M6 strap edges are on that grid too (#190); the die is unchanged. Macro origins follow the core origin on a grid the placement site, the row and the track pitches of the macro's pin layers all divide, at the x phase that puts every macro pin on a routing track (`tests/test-make-request.py`). |
| `flow/postroute-sdf.sh`, `flow/postroute-sdf.tcl` | The post-route SS SDF of a committed routed DEF (issue #82): one `openroad` run that reads the DEF and its committed OpenRCX SPEF (`read_spef`), after checking both against their records' hashes, written as record `records/<date>-sta-postroute-n<N>`. Predicted timing against ASAP7; no arc through a memory bank is timed. |
| `flow/gen-macro-lef.py` | Deterministic generator for `macros/npu_sram_bank.lef`. Writes to stdout; parses no arguments. |
| `flow/write-record.py` | Writes the run record: outcome, wall time, peak memory, host and load, and holds the stream: the DEF gzip-compressed (`npu_top.def.gz`), the netlist as written, and the GDS by its size as produced, in Git (`npu_top.gds.gz`) or in the fleet artifact store (see [Where a record holds its GDS](#where-a-record-holds-its-gds)). A run that does **not** finish is recorded too, and `finished` requires klt exit 0, `status: ok` and all three artifacts held. |
| `flow/layout_custody.py`, `flow/local_store.py` | The one place the record writers decide where a GDS is held, and what every reader of a record's GDS goes through: `fetch` (verified bytes of a stored stream), `check-regenerated`, `check-release-asset`, `check-tree` (the hosted check that no over-limit layout is tracked) and `preflight`. `local_store.py` is a loopback stand-in for the artifact broker, for the preflight probe and the tests; it is never a custody store. |
| `flow/batch-drc.sh`, `flow/write-drc-record.py`, `flow/supervise.py`, `flow/batch-drc-requirements.txt` | One flat `klt drc` of a committed stream as a batch-fleet job, with the deck decision 0003 adopts (`--deck-spec` and `--mode` select another deck and hierarchical execution; `flow/klayout-sync/` keeps the deck's mode line through a timeout); writes one tool-scaling record under `tool-scaling/`, finished or not (`tests/test-drc-record.py`). See [DRC](#drc). |
| `tool-scaling/` | Append-only records of DRC runs (`../spec/tool-scaling-record.md`), each with its report. |
| `flow/sample-peak-rss.py` | Samples the peak resident set of the run's process tree (`VmHWM`) beside `/usr/bin/time -v`, which cannot see a process the timeout killed. |
| `flow/proc_scan.py` | The one `/proc` parent-PID scan, shared by `supervise.py` and `sample-peak-rss.py`; each keeps its own traversal. A copy of either script needs it beside it. |
| `flow/bin/openroad` | PATH shim that caps `openroad` at `OPENROAD_THREADS` (this host is shared). Mode `755`; inert without `+x`. |
| `flow/batch-route.sh`, `flow/batch-bin/uvx` | Run the same flow as a `repo-script` batch-fleet job, where one long P&R unit fits. Verifies the installed klt is the pin in `flow/batch-requirements.txt` and refuses any other; with a DEF record and hash as arguments 3 and 4 it runs `merge-def.sh` instead, and argument 5 is that runner's via bound. |
| `flow/tests/` | Regression tests for the steps that used to fail silently or misreport: the netlist prep post-conditions, the record written when `/usr/bin/time` left no output, the macro pins' track alignment, the deck-grid tracks and core origin, and the memory sampler. Run by `.github/workflows/flow-tests.yml`, mostly plain `python3 -I` with the standard library. `tests/test-asap7-map.py` also needs the KLayout Python module: it reads the committed DEF's pins with `flow/asap7.map` and checks that the GDS keeps their names on texttype 251. `tests/test-record-pin-text.py` reads the attested record's `npu_top.gds.gz` back the same way and compares its top-level pin names, on every layer the map gives a `NAME` line, with the source DEF's `PINS`. `tests/test-record-grid.py` compares the masks, polygon counts and labels of a 0.001 µm record and its 0.00025 µm replay. It takes minutes on the routed stream and is run by hand. `tests/test-grid-readback.py` checks on small streams that it refuses a split or moved mask. |
| `flow/smoke/` | Hand-written one-bank netlist for trying the flow on a small case; not a synthesis result. |
| `macros/npu_sram_bank.lef` | Abstract macro view (`MACRO`/`PIN`/`OBS`) for the memory bank: no internal layout and no bitcell, per decision 0002. **Generated; do not hand-edit.** |
| `studies/` | Comparison studies of outside flows. `studies/2026-12-26-arxiv-2612.36377-comparison.md` sets the released 262,144-MAC ASAP7 array (arXiv 2612.36377) against this flow, with a verdict per idea and the two silent-failure checks against `klt`. `studies/sdt-aux2-cell-counts.py` gives the per-master geometry count behind [decision 0008](../spec/decisions/0008-sdt-active-aux-2-library-cells.md). |

## Run it

```
layout/flow/run.sh [SYNTH_RECORD]
```

`SYNTH_RECORD` is a directory under `rtl/synth/records/` named
`<date>-asap7-n<N>`; it defaults to `rtl/synth/records/2026-10-27-asap7-n8`. The
array size `N` is parsed from that name, so the flow takes the size from the
netlist it is given. Step 2 regenerates the macro LEF and fails the run unless
it matches the committed `macros/npu_sram_bank.lef` byte for byte, and does the same
for the three `macros/npu_sram_bank_{ss,tt,ff}.lib` views.

Do not run it on a shared dispatch worker: a full route is a batch-fleet job
(`layout/flow/batch-route.sh`).

### Environment

`run.sh` reads six variables:

| Variable | Default | What |
|---|---|---|
| `PDK_ROOT` | `${TMPDIR:-/tmp}/asap7-npu-pdkroot` | Throwaway ASAP7 PDK root; built by `make-pdk-root.sh` if it has no physical views or no layer map (`asap7/klayout/tech/asap7.map`). |
| `KLT_CACHE_DIR` | `${TMPDIR:-/tmp}/asap7-npu-klt-cache` | Where `klt` writes the merged Liberty. Must be under a path the `openroad` wrapper mounts (`$PWD`, `$PDK_ROOT`, `$TMPDIR`). |
| `KLT` | `klt` | The `klt` command (word-split, so it may carry arguments). A literal absolute path to an existing executable is taken as the command itself and is not split, which is what `batch-route.sh` passes. |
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
are all held (`artifact_sha256` is their sha256). A finished record holds the
DEF and the netlist as `npu_top.def.gz` and `npu_top_postroute.v`, and the GDS
either as `npu_top.gds.gz` or, over the Git per-file limit, in the fleet
artifact store with a manifest in the record
([Where a record holds its GDS](#where-a-record-holds-its-gds)). KLayout
reads a gzip-compressed stream by content. `peak_rss_kib` is the larger of
`/usr/bin/time -v`'s figure and the process-tree sample, because
`/usr/bin/time` cannot account the engine process a timeout kills;
`peak_rss_source` says which it took. A batch job's record also carries the
image's identity (`batch-image.json`) and, in `run.json`, the source commit
it ran. `layout/records/` is committed evidence, like
`rtl/synth/records/`; the flow's scratch directory `layout/flow/work/` is
not committed.

### Where a record holds its GDS

The fleet rule on large generated files (in force since 2027-01-01) holds a
generated file over 5 MB in the fleet artifact store instead of Git. The limit
is read here as 5,000,000 bytes and applies to the GDS **as klt wrote it**:
compressing a stream does not make it committable, and Git LFS is not used.
`flow/layout_custody.py` is the one place both record writers
(`write-record.py` for a route, `write-merge-record.py` for a DEF replay)
decide:

| GDS as produced | The record holds | `artifact_sha256` in `run.json` |
|---|---|---|
| 5,000,000 bytes or fewer | `npu_top.gds.gz`, deterministically compressed, as before | `npu_top.gds.gz`: sha256 of that file |
| more | `npu_top.gds.manifest.json`, `npu_top.gds.verify.json`, `npu_top.gds.summary.json`; the original bytes are in the store | `npu_top.gds`: sha256 of the raw stream |

For a stored stream the writer runs `klt artifact put` with `--name` set to
the path the stream would have had in the tree
(`layout/records/<record>/npu_top.gds`) and then a store-backed
`klt artifact verify` of that entry. The record is `finished` only when that
report has `mode: store`, `status: ok`, one entry and zero failures. Its only
row must report `ok` for the entry's exact name, URI, size and sha256.
The manifest entry carries the name, the raw `sha256` and the
`media_type`; the summary carries the design revision, the tool and PDK pins,
the producing command and the checks. A record directory is one revision, so
every revision has its own manifest and none is rewritten. `layout_custody`
in `run.json` says how the stream is held (`git`, `store` or `none`) with its
size and sha256 as produced.

An upload that is refused, or a verification that does not come back `ok`
from the store, leaves `custody-failure.json` (the commands, exit codes and
output) and neither manifest nor report: the record is `did_not_finish` and
claims no GDS. Its DEF and netlist are still recorded, so `merge-def.sh` can
replay the DEF where the store is reachable. A schema check, a `--local`
verify, the summary, a release asset and a regenerated file do not establish
custody.

The 12 records that track an `npu_top.gds.gz` predate the rule. Each is over
the limit as produced, and each stays in Git as it is, including the stream
attested for item 2. No record is moved or rewritten. This covers the GDS; a
record's DEF and post-route netlist are still tracked files.

**What the store needs.** The artifact verbs run through `KLT_ARTIFACT`
(default: the flow's `klt`) against the broker in `KLT_ARTIFACT_BROKER`, which
fleet identities reach. `klt` names the object's repository from
`KLT_ARTIFACT_REPO`, else the checkout's `origin` remote, which a batch job's
source tarball does not have. They need a `klt` at or after `ea83103c` (the signoff
pin): an older verify report has no mode and no entry URI, and both the writer
and `klt signoff` refuse it. The route pin in `flow/batch-requirements.txt`
(`6d58cf55`) is older, so a route or replay that should hold its stream names
a newer client, for example

```
KLT_ARTIFACT='uvx --from "klayout-tools @ git+https://github.com/2AMLogic/klayout-tools@<signoff pin>" klt' \
  layout/flow/merge-def.sh <DEF_RECORD> <DEF_GZ_SHA256>
```

`batch-route.sh` logs, before the route, whether the job can hold its stream
(`layout_custody.py preflight`: a broker setting, and a probe upload and
verification against a loopback store with the job's client). It warns and
runs the route either way. The probe shows what the client can produce, not
that the fleet broker will accept the upload: `klt artifact preflight`
(klayout-tools #12545, in `klt` after `ea83103c`) asks the broker itself, and
can replace the probe when the artifact client moves.

**Reading a stored stream.** A clean checkout has no bytes. Where the store
is reachable, `python3 -I layout/flow/layout_custody.py fetch
layout/records/<record>/npu_top.gds` runs `klt artifact get` to that path
(ignored by Git) and re-hashes the result against the manifest entry;
`batch-drc.sh`, `flow/tests/test-record-pin-text.py`,
`flow/tests/test-record-grid.py` and `drc-attribution/run-stream.sh` go
through it. A cached `npu_top.gds` under a record still requires that record's
manifest. A matching cache works offline. A missing manifest, missing bytes
or a size or hash mismatch stops the reader before the engine runs.

**Reproducing a stream.** `python3 -I layout/flow/layout_custody.py
check-regenerated layout/records/<record> <regenerated raw GDS>` compares a
regenerated stream with the manifest entry's sha256 for a stored record, and
with the tracked `npu_top.gds.gz` (the deterministic compression of the
regenerated stream) for a Git record. Neither needs the store, and one
changed byte fails either. No committed record carries a rerun claim today.

**In hosted CI.** `flow-tests.yml` runs `layout_custody.py check-tree`. The
12 historical gzip files are exempt only at their original paths with their
original Git blob IDs, even if a stored rerun reproduces their bytes. The
check rejects new oversized streams, GDS fragments and Git LFS across the
repository. It checks the size as produced for raw and gzip-compressed GDS
files, including copies outside `layout/records/`, and requires the manifest,
store-mode `ok` verification and summary for each stored stream. Both the
loopback broker and the directory-backed test client use reserved keys that
the check rejects. `signoff.yml` grades item 2 from committed evidence without
the store ([`manifests/README.md`](../manifests/README.md#a-stream-held-in-the-artifact-store)).

### Publishing a stored layout

This repository is public, so a layout that moves to the store is still
published. No layout is stored yet. The change that commits the first stored
record also does the following; #211 covers the wider release bundle.

1. Publish the GDS as a GitHub release asset, outside Git. It may be
   gzip-compressed. State the sha256 of the **uncompressed** stream in the
   release notes: it is the manifest entry's `sha256`.
2. Download the asset as published and hold it to the manifest entry:

   ```
   python3 -I layout/flow/layout_custody.py check-release-asset \
     layout/records/<record> <downloaded asset>
   ```

3. Commit `layout/records/<record>/npu_top.gds.release.json`,
   `{"url": "<asset download URL>", "sha256": "<uncompressed sha256>"}`.
   `check-tree` holds it to the manifest entry, and the pin readback in
   `flow-tests.yml` downloads that URL, checks it the same way and reads the
   pin names from it, because a hosted runner cannot reach the store.
4. Link the asset from the top-level `README.md` (an inventoried hygiene
   file: re-attest item 10 in the same change) and give any preview that
   renders the layout the asset as its input.

The asset is the public copy, not the custody record. Item 2 still needs the
committed manifest entry and the store-backed `klt artifact verify` report.

### The records so far

| Record | Flow | PDN | Lane | Flow timeout | Outcome |
|---|---|---|---|---|---|
| `records/2026-12-07-asap7-n8` | `e3828f9b` | hand-written straps | on-demand `m6i.4xlarge`, 16 threads | 6600 s | did not finish: iteration 44, 395 violations; 246 macro pin terms off the routing grid |
| `records/2026-12-07-rerun-asap7-n8` | `e3828f9b` | hand-written straps | a second shard of the same tarball | 6600 s | did not finish: iteration 43, 396; the first run's count at every iteration both reach |
| `records/2026-12-07-r2-od-asap7-n8` | `50c469cf` | hand-written straps | on-demand `m6i.4xlarge`, 16 threads | 6840 s | did not finish: iteration 47, 110; no pin term off the grid, the floor still falling |
| `records/2026-12-08-asap7-n8` | `f05774c8` | klt's `asap7sc7p5t` preset | on-demand `m6i.4xlarge`, 16 threads | 6840 s | **finished**: 16:08 wall, 9.8 GiB peak; the detailed router converged in 5 iterations |
| `records/2026-12-08-rerun-asap7-n8` | `f05774c8` | klt's `asap7sc7p5t` preset | a second shard of the same tarball, on-demand `m6i.4xlarge` | 6840 s | **finished**: 15:55 wall, 9.9 GiB peak; GDS, DEF and netlist byte-identical to the record above |
| `records/2026-12-08-r3-asap7-n8` | `17ebb8a0` | klt's `asap7sc7p5t` preset | on-demand `m6i.4xlarge`, 16 threads | 6600 s | did not finish: klt exited 0 with `{}` and no DEF/GDS after the route stage committed (0 route DRC violations); 49:44 wall, 10.0 GiB peak |
| `records/2026-12-10-asap7-n8` | `4aecabc7` | klt's `asap7sc7p5t` preset | on-demand `m6i.4xlarge`, 16 threads, klt pinned to `93d2168f` | 6600 s | did not finish: klt exited 1 in the floorplan stage and OpenROAD's log ends with usage text; 22 s wall, 0.35 GiB peak |
| `records/2026-12-23-asap7-n8` | `3e227f88` | klt's `asap7sc7p5t` preset | on-demand `m6i.4xlarge`, 16 threads, klt pinned to `93d2168f` | 6600 s | did not finish: every OpenROAD stage exited 0 and the route committed (0 violations), then klt's own post-route step ran about 94 min single-threaded to the flow timeout; exit 124 with `{}` and no DEF/GDS. That pin predates klt's via-pad trim change (klayout-tools#9446) |
| `records/2026-12-24-asap7-n8` | `f1ff4a5f` | klt's `asap7sc7p5t` preset | on-demand `m6i.4xlarge`, 16 threads, klt pinned to v0.10.2 (`729b4841`) | 6600 s | did not finish: every OpenROAD stage exited 0 and the route committed (0 violations), then klt's own post-route step ran about 94 min single-threaded to the flow timeout; exit 124 with `{}` and no DEF/GDS, as at the previous pin, so the via-pad trim change is not what stops this block |
| `records/2026-12-25-from-def-asap7-n8` | `9ef897e3` | none: `flow/merge-def.sh`, the DEF-to-GDS merge alone on the DEF of `records/2026-12-08-asap7-n8` | on-demand `m6i.4xlarge`, klt v0.10.2 (`729b4841`) | 6600 s | did not finish: stopped in klt's `power_stack_repair` pass (stack samples; klayout-tools#11180); 1.47 GiB peak, no GDS |
| `records/2026-12-26-sta-postroute-asap7-n8` | klt 0.10.12 (`90e4f507`) | none: `flow/sta-postroute.sh`, `klt sta` on the DEF of `records/2026-12-08-asap7-n8` with an OpenRCX SPEF derived in the record | shared dispatch worker, 2 threads | 600 s | did not finish: stopped in the first corner of `klt sta`'s SPEF name-correlation loop (quadratic; klayout-tools#11351); no report. The SPEF derivation itself finished and reproduces |
| `records/2026-12-26-sta-postroute-nospef-asap7-n8` | klt 0.10.12 (`90e4f507`) | none: the same request without a SPEF, 2.0 ns, propagated clock | shared dispatch worker, 2 threads | 600 s | **finished** (188 s) and **fails**: SS setup -0.627 ns, hold negative at SS, TT and FF on an input-to-bank-macro boundary path |
| `records/2026-12-26-sta-postroute-n8` | OpenROAD `26Q3-1510` | none: `flow/postroute-sdf.sh` on the December 8 DEF | dispatch worker, 2 threads | 1800 s | **finished** (27 s). Historical item 7 attempt. The exporter passed the pF/µm value with fF command units. Estimate, superseded |
| `records/2026-12-26-pf-sta-postroute-n8` | OpenROAD `26Q4-4893` | none: the same DEF, with the route's pF command units | native OpenROAD, 2 threads | 1800 s | **finished** (19.82 s, 1,107,140 KiB peak). The SS SDF has 848 nonzero interconnect entries. [Item 7 verification](../verification/postroute/) stopped before compilation. Estimate, superseded |
| `records/2026-12-26-spef-sta-postroute-n8` | OpenROAD `26Q3-1510` | none: `flow/postroute-sdf.sh`, the December 8 DEF with its committed OpenRCX SPEF | dispatch worker, 2 threads | 1800 s | **finished** (31.89 s). All 184,548 interconnect entries nonzero; predicted SS setup -1.2329 ns, hold +0.0140 ns |
| [1.0 ns STA target](records/2026-12-28-target-sta-postroute-asap7-n8/) | klt `de056307` | December 8 DEF and committed OpenRCX SPEF | native OpenROAD, 2 threads | 1800 s | Finished in 524.95 s. Predicted setup and hold fail at SS, TT and FF. |
| [2.0 ns STA fallback](records/2026-12-28-fallback-sta-postroute-asap7-n8/) | klt `de056307` | Same DEF and SPEF | native OpenROAD, 2 threads | 1800 s | Finished in 470.58 s. Predicted setup fails at SS and TT. Hold fails at every corner. |
| `records/2026-12-27-asap7-n8` | `fefce3b6` | klt's `asap7sc7p5t` preset | on-demand `m6i.4xlarge`, 16 threads, klt pinned to the `main` merge of PR #11208 (`761504d9`, the power-stack repair fix) | 6600 s | did not finish: klt exited 1 in the floorplan stage; OpenROAD ended with `[CRITICAL ORD-2008] unknown master term type` inside klt's macro pin gap probe (klayout-tools#11124, fixed by PR #11135); 42 s wall, 0.65 GiB peak. Never reached the DEF-to-GDS merge, so it says nothing about the power-stack fix |
| [December 28 mapped n8 run](records/2026-12-28-asap7-n8/) | `37ef3e7f` | klt's `asap7sc7p5t` preset | on-demand `m6i.4xlarge`, 16 threads, klt pinned to the `main` merge of klt PR #11135 (`344c97a3`), which contains the power-stack fix | 6600 s | **Did not finish.** OpenROAD produced the DEF and netlist with 0 route DRC violations and completed the three-corner sweep. Six merge passes finished, including `power_stack_repair` in 16 s. The flow timed out in `m4_grid_repair` before GDS write (klayout-tools#11644). Exit 124, 1:50:00 wall, 10.0 GiB peak. The empty final report left no routed deliverables in the record. |
| [December 28 mapped n8 finish](records/2026-12-28-rerun-asap7-n8/) | `a7f76fee` | klt's `asap7sc7p5t` preset | on-demand `m6i.4xlarge`, 16 threads, klt pinned to the `main` merge of klt PR #11660 (`bfd518a9`, the M4 grid repair fix) | 6600 s | **finished**: 27:26 wall, 10.2 GiB peak, 0 route DRC violations, `layer_map.resolution: exact`; `via_pad_trim` skipped by klt's via cap (klayout-tools#11779), `m4_grid_repair` reports `violations` |
| [December 28 mapped n8 reproduction](records/2026-12-28-repro-asap7-n8/) | `a7f76fee` | klt's `asap7sc7p5t` preset | a second job of the same commit, on-demand `m6i.4xlarge` | 6600 s | **finished**: GDS, DEF and netlist byte for byte those of the record above |
| [December 29 via-trimmed DEF replay](records/2026-12-29-from-def-asap7-n8/) | `31b17ea` | none: `flow/merge-def.sh` on the DEF of `records/2026-12-28-rerun-asap7-n8`, with `via_pad_max_placements: 1000000` | on-demand `m6i.4xlarge`, klt pinned to the `main` merge of klt PR #11821 (`6d58cf55`, the via-pad scale fix), stack sampler on | 6600 s | did not finish: klt exited 139 (SIGSEGV) 763 s into `via_pad_trim`, which ran on this block for the first time; every pass before it finished. 23:13 wall, 3.0 GiB peak, no GDS |
| [December 29 via-trimmed DEF replay, second job](records/2026-12-29-repro-from-def-asap7-n8/) | `31b17ea` | the same replay, its own instance | as above, stack sampler on | 6600 s | did not finish: klt exited 139 (SIGSEGV) during `m4_grid_repair`. Last heartbeat at 193 s in the pass, 272 s overall. 345.85 s wall, 1.5 GiB peak. Both jobs died while the sampler's watchdog was writing a dump |
| [December 29 via-trimmed DEF replay, sampler off](records/2026-12-29-nosampler-from-def-asap7-n8/) | `9f4e484` | the same replay, `KLT_STACK_INTERVAL_S=0` | on-demand `m6i.4xlarge`, klt `6d58cf55`, no stack sampler | 6600 s | **finished**: 29:20 wall, 3.3 GiB peak, `layer_map.resolution: exact`, `via_pad_trim` `trimmed` in 1,115 s, `tip_check` `violations` (8,904 left, 7,869 on via pads); the DEF's 94 pin names on 40/251, 50/251 and 60/251. |
| [December 29 mapped target STA](records/2026-12-29-mapped-target-sta-postroute-asap7-n8/) | klt 0.10.15 | December 28 routed DEF, two-pass OpenRCX extraction, 1.0 ns | native OpenROAD, 2 threads | 1800 s/stage | STA finished in 1,264.66 s. Annotation complete. Predicted setup fails at all three corners, hold at FF. |
| [December 29 mapped fallback STA](records/2026-12-29-mapped-fallback-sta-postroute-asap7-n8/) | klt 0.10.15 | Same DEF and SPEF, 2.0 ns | native OpenROAD, 2 threads | 2700 s/stage | STA finished in 984.01 s. Annotation complete. Predicted setup fails at SS and TT, hold at FF. |
| [December 30 FinFET-grid DEF replay](records/2026-12-30-worker-grid-from-def-asap7-n8/) | `72a1f1d` | December 28 DEF, 0.00025 µm DBU, 1,000,000 via-placement cap | shared dispatch worker, `batch-route.sh`, klt `6d58cf55` | 6600 s | **Finished** in 1,014.64 s with 3,452,744 KiB peak RSS. Exact layer map, via trim completed, 94 DEF pin names verified. The fleet replay below wrote the same bytes. |
| [January 1 FinFET-grid DEF replay](records/2027-01-01-finfet-grid-from-def-asap7-n8/) | `e327111` | the same replay: December 28 DEF, 0.00025 µm DBU, 1,000,000 via-placement cap | on-demand `m6i.4xlarge`, klt `6d58cf55`, no stack sampler | 6600 s | **finished**: 29:58 wall, 3.26 GiB peak, `layer_map.resolution: exact`, `via_pad_trim` `trimmed` in 1,144 s, `tip_check` `violations` (8,904 left, 7,869 on via pads); the GDS is byte for byte the worker replay's. Attested for item 2 until #190. |
| [January 1 deck-grid route](records/2027-01-01-deck-grid-asap7-n8/) | `b95c967e` | klt's `asap7sc7p5t` preset, core origin (2.268, 1.08) µm so its M5 and M6 straps are on the deck's grid | on-demand `m6i.4xlarge`, 16 threads, klt `6d58cf55`; M4-M7 tracks on the deck's grid, `VIA_IN_PIN=M1:M2`, `VIA_PAD_MAX_PLACEMENTS=1000000`, 0.00025 µm DBU | 6600 s | **finished**: 30:36 wall, 9.18 GiB peak, 0 route DRC violations after 19 router iterations, `layer_map.resolution: exact`, `via_pad_trim` `trimmed` in 204 s, `tip_check` `violations` (24, all on via pads), `m4_grid_repair` 15 of 525 targets left; 94 DEF pin names verified. **Attested for item 2.** |

The three 2026-12-07 runs each stopped at its own flow timeout inside the
detailed router, which runs up to 64 optimization iterations; each README has
the iteration table, the peak memory and the batch job's identity. What
turned the route is the PDN: the hand-written straps left M5 and M6 one
0.248 um and one 0.288 um gap per pitch for signals, and klt's preset
leaves 4.66 um and 4.70 um. `records/2026-12-08-asap7-n8/README.md` has the
comparison and lists the limits of that stream, which was written without the
layer map. The attested stream is the January 1 route on the deck's grid.
Its [record](records/2027-01-01-deck-grid-asap7-n8/) lists what changed in the
request and what did not close.

### Flat LVS on the FinFET grid (#25)

This run is on the stream attested before #190, not on the January 1
deck-grid route; no LVS has run on that one. The KLayout engine ran the
packaged `asap7` deck of klt 0.10.15 (`1b91a1d1`)
on the FinFET-grid stream (sha256 `5c59c0e7…`, read from the December 30
worker record; the January 1 replay record holds the same bytes) against the
matching December 28 post-route netlist. The run was on the dispatch worker. Both sides were
flattened with stack normalization enabled. The assumed FinFET bulk ties
were NMOS to `VSS` and PMOS to `VDD`. Power connectivity was requested for
both supplies. The SRAM banks have empty reference bodies, so macro pin
connections and interiors remain unverified.

The deck passed its DBU guard and reached `l2n_extract_netlist`. The 3,600 s
limit stopped the run during `device_extraction` at 4,566,704 KiB peak RSS.
klt emitted extraction heartbeats. It produced no comparison report, warning
list or power-connectivity status or reason. Item 4 remains unmet.
[Request, inputs and log](lvs/2026-12-30-finfet-grid/) ·
[Scaling record](tool-scaling/2026-12-30-lvs-8x8-flat-03.json) (corrects the
shape count and host ID of the [second](tool-scaling/2026-12-30-lvs-8x8-flat-02.json),
which corrected the gap link of the [original](tool-scaling/2026-12-30-lvs-8x8-flat-01.json)) ·
[Upstream issue](https://github.com/2AMLogic/klayout-tools/issues/12536).

### Via-in-pin trial (#170)

The router's `route_pin_access` via-in-pin range at M1-M2 was tried once on
the old tracks, with the recommendation to keep it for the next stream. The
January 1 deck-grid route, the attested stream, is that next stream: it was
routed with `VIA_IN_PIN=M1:M2`. The setting is still a run option and not the
request default. The table below is the trial, on the December 28 tracks.

| Predicted, tool results | Current | Via-in-pin |
|---|---|---|
| `tip_check` hits after `via_pad_trim` | 8,904 | 21 |
| V1 landings short of M1 enclosure | 6,594 | 0 |
| `m4_grid_repair` targets left | 44,777 | 49,211 |
| Extracted `RVT_SS` worst setup at 2.0 ns (ns) | -1.151 | -1.160 |

Records: [comparison and limits](records/2026-12-29-via-in-pin-from-def-asap7-n8/),
[route](records/2026-12-29-via-in-pin-bfd518-asap7-n8/),
[control](records/2026-12-29-via-control-bfd518-asap7-n8/),
[STA](records/2026-12-29-via-in-pin-sta-postroute-asap7-n8/). Two route attempts
at klt `6d58cf55` stopped on undriven nets in the prepared netlist (#172):
[with](records/2026-12-29-via-in-pin-asap7-n8/) and
[without](records/2026-12-29-via-control-asap7-n8/) the setting. The
[December 30 preflight](records/2026-12-30-prep-netlist-asap7-n8/) traces all
14 findings and checks the repaired input with the same klt pin.

A full route takes the setting from `VIA_IN_PIN=M1:M2` (`flow/run.sh`, or a
`flow/batch-route.sh` argument).

### The stack sampler

`flow/merge-def.sh` could sample klt's Python stacks with a
`faulthandler.dump_traceback_later` watchdog thread inside the klt process.
The watchdog dumps without taking the interpreter lock, which is what let
`records/2026-12-25-from-def-asap7-n8` say where a 110-minute run was: its main
thread sat in long native KLayout calls, and 219 dumps did no harm. At the
December 29 pin the index-based repairs churn Python frames instead, and two
replays of one DEF died with SIGSEGV at a dump, each cut mid-line, in two
different passes (`records/2026-12-29-from-def-asap7-n8`, 763 s into
`via_pad_trim`; `records/2026-12-29-repro-from-def-asap7-n8`, during
`m4_grid_repair`). The second job's tenth dump followed the last heartbeat.
The exact fault time is unknown. The same replay with the sampler off finished
(`records/2026-12-29-nosampler-from-def-asap7-n8`). The sampler is therefore
off by default; set `KLT_STACK_INTERVAL_S` to a positive number of seconds to
arm it for a pass known to sit in native calls.

### Corner sweep

The request sweeps `RVT_SS`, `RVT_TT` and `RVT_FF` after the route.
`records/2026-12-25-sweep-smoke-asap7-n1` shows the sweep completing at the
pinned klt (`729b4841`) on a one-bank smoke netlist (`flow/smoke/`); it is not
an NPU result. The first `n8` run with the sweep is
`records/2026-12-28-asap7-n8`: the route and the sweep completed there, with
predicted hold slack negative at all three corners. The macro views are
placeholders, and FF is provisional. The `RVT_TT` view is also read by the
route itself, so that route is not comparable run for run with the records
before it, and the sweep adds to its wall time.

### Post-route STA

The runner verifies the compressed DEF against the route's recorded hash.
In extracted mode it reads the ASAP7 RCX rules from the pinned ORFS image.
For a native run, set `STA_RCX_RULES` to a local copy of
`flow/platforms/asap7/rcx_patterns.rules` from ORFS. The runner checks the
same SHA-256 from either source, then runs OpenROAD from PATH twice. STA
starts only when both nonempty SPEFs match after removing the `*DATE` header.
Each attempted extraction pass leaves a log and GNU time report in
`spef-derivation/`. On failure, `run.json`
identifies the stage and exit code. Use a fresh `RECORD_DATE` to retry.

To sweep periods using one extraction, set `STA_SPEF` to its record
directory. Use `./none` or `./extracted` if the directory has the same name
as a mode. Before STA, the runner matches the routed DEF, the bank macro LEF
and the PDK's mapped cell and technology LEFs to their extraction hashes.
It also checks the decompressed SPEF against pass 1 and its digest without
`*DATE` against both passes. The new timing record pins the source archive,
input hashes, tool versions and derivation in `inputs.sha256`.

The first [December 8 DEF extraction](records/2026-12-26-sta-postroute-asap7-n8/)
completed, but STA timed out during name correlation. A later run matched all
80,118 SPEF names and reported four missing design nets. The predicted
[1.0 ns target](records/2026-12-28-target-sta-postroute-asap7-n8/) and
[2.0 ns fallback](records/2026-12-28-fallback-sta-postroute-asap7-n8/)
both failed on that DEF. [Earlier no-SPEF comparison](records/2026-12-26-sta-postroute-nospef-asap7-n8/)

The December 29 STA records use the mapped December 28 DEF that supplied
the attested GDS replay. With `klt` 0.10.15, all 80,338 eligible nets match
and annotation is complete at all three corners. The controller-to-requantizer
path still misses predicted SS setup at both periods.
[1.0 ns target and extraction](records/2026-12-29-mapped-target-sta-postroute-asap7-n8/)
· [2.0 ns fallback](records/2026-12-29-mapped-fallback-sta-postroute-asap7-n8/)

### Artifact paths and the scratch directory

klt at the pinned build returns no artifact paths for a request in a directory
git excludes (klayout-tools#10993), so `.gitignore` ignores the files of
`flow/work/` and not the directory itself (`flow/tests/test-work-dir.py`).
`records/2026-12-25-workdir-smoke-asap7-n1` shows a smoke route recorded
`finished` with its GDS, DEF and netlist.
`records/2027-01-01-deck-grid-asap7-n8` is an n8 route run this way as a
batch-fleet job (`flow/batch-route.sh`, klt `6d58cf55`), also recorded
`finished` with its GDS, DEF and netlist.

## DRC

**Not DRC clean.** The flat `klt drc` run of the stream attested for item 2
finished with 9,679 violations (T1 item 3 `unmet` / `check_failed`). A tool
result against a predictive PDK.

| | |
|---|---|
| Report | [`tool-scaling/2027-01-01-drc-8x8-flat-2.report.json`](tool-scaling/2027-01-01-drc-8x8-flat-2.report.json) |
| Scaling record | [`tool-scaling/2027-01-01-drc-8x8-flat-2.json`](tool-scaling/2027-01-01-drc-8x8-flat-2.json) |
| Stream | `records/2027-01-01-deck-grid-asap7-n8/npu_top.gds.gz`, sha256 `1bfc7ce31ab0eddfdeec49eed57fa421287662e5f68438d0326d222fc9da47a1`, 0.00025 µm per database unit; 24,062,698 flattened polygons, 190 cells |
| Deck | the one decision 0003 adopts, `sha256:08dba3ee047a3ec68b3cd761f982809c62a0d128b8d34ef4e76a28f61221aa6a`, 263 rule categories |
| Writer | klt 0.10.15 (`1b91a1d1`) with KLayout 0.30.12. klt was tested against 0.30.14 and warns that counts may differ. The counts are provisional pending comparison with the ratified writer. [Decision 0007](../spec/decisions/0007-flat-drc-report-writer.md) proposes this writer. |
| Cost | 1,047 s (17:27) wall on one core, 8,216,124 KiB (7.84 GiB) peak, on-demand `m6i.4xlarge`, the only job on its instance |

Per rule: `SDT.ACTIVE.AUX.2` 8,465; `M5.W.3` 928; `M4.W.3` 180; `M4.AUX.2` 60;
`M4.AUX.1` 20; `M1.S.5` 18; `M3.S.2` 6; `M3.S.6` 2. The report lists the first
1,000 violations (`violations_truncated: true`): every marker of six of the
rules, 714 of the `M5.W.3` markers and none of `SDT.ACTIVE.AUX.2`; the counts
are full totals. No waiver, disabled rule or deck edit was used. T1 item 3
stays `unmet`.

**What is left, by cause.** The
[attribution record](drc-attribution/records/2027-01-01-deck-grid-asap7-n8/README.md)
places each rule:

| Rule | Markers | Cause | Next step |
|---|---:|---|---|
| `SDT.ACTIVE.AUX.2` | 8,465 | five shipped library cells, edges times placements | [decision 0008](../spec/decisions/0008-sdt-active-aux-2-library-cells.md) (proposed) |
| `M5.W.3`, `M4.W.3` | 928, 180 | the adopted deck pairs the edges of two different polygons; none of the 1,108 markers is the width of one polygon | [klayout-tools#7226](https://github.com/2AMLogic/klayout-tools/issues/7226), fixed in a later deck than the adopted one |
| `M4.AUX.2`, `M4.AUX.1` | 60, 20 | 15 points where the router stacked a V3 and a V4 off the M4 track | [klayout-tools#12571](https://github.com/2AMLogic/klayout-tools/issues/12571) |
| `M1.S.5` | 18 | via landing pads on one master, `AO21x2_ASAP7_75t_R` | [klayout-tools#12102](https://github.com/2AMLogic/klayout-tools/issues/12102), closed after the batch pin; not tried at a later pin |
| `M3.S.2`, `M3.S.6` | 6, 2 | via landing pads, 7 of the 8 at the memory banks' M3 pin stubs; `M3.S.6` not traced | not filed |

**Against the stream attested before it.** The
[flat run on the replay of the December 28 route](tool-scaling/2027-01-01-drc-8x8-flat-1.json)
([report](tool-scaling/2027-01-01-drc-8x8-flat-1.report.json)), on the same
grid, deck and writer, counted 429,201 violations in 1,129 s (18:49) at
8,207,492 KiB (7.83 GiB) peak, on
`records/2027-01-01-finfet-grid-from-def-asap7-n8/npu_top.gds.gz` (sha256
`5c59c0e7…`, 24,271,766 flattened polygons, 189 cells). Its per-rule counts:
`M4.AUX.2` 179,108; `M4.AUX.1` 179,092; `M5.AUX.1` 24,312; `M5.AUX.2` 16,532;
`SDT.ACTIVE.AUX.2` 8,435; `M1.S.4` 7,487; `M6.AUX.1` 5,120; `M6.AUX.2` 4,888;
`M1.S.2` 1,409; `M5.W.3` 962; `M7.AUX.1` 924; `M7.AUX.2` 924; `M1.S.5` 6;
`M3.S.2` 2. On the January 1 route the `M5`-`M7.AUX.*`, `M1.S.2` and `M1.S.4`
rules count 0 and the two `M4.AUX` rules 80 between them. `M1.S.5`, `M3.S.2`,
`M4.W.3` and `M3.S.6` count more than before. The two routes differ in the
track offsets, the core origin, via-in-pin and the repaired input netlist
together, so no row is the effect of one setting.

**The December 28 route on the 0.001 µm grid.** The
[first flat run](tool-scaling/2026-12-30-drc-8x8-flat-3.json) (its record
corrects [coverage](tool-scaling/2026-12-30-drc-8x8-flat-2.json) of the
[original](tool-scaling/2026-12-30-drc-8x8-flat-1.json);
[report](tool-scaling/2026-12-30-drc-8x8-flat-1.report.json)) checked the same
masks on the 1 nm grid: `records/2026-12-29-nosampler-from-def-asap7-n8/npu_top.gds.gz`,
sha256 `2490914d0f9c3ac9bca346a3a038b1d33660193ea7e6e3e1844d8e526f852a14`, 109
cells, the same deck and writer. It counted 2,369,295 violations in 1,379 s
(22:59) at 10,000,944 KiB (9.54 GiB) peak. Three differences between it and
the same route's replay on the 0.00025 µm grid:

- `GATE.S.3` (1,935,663 at 0.001 µm) and `GATE.S.1` (5,393) count 0 at
  0.00025 µm, as the first attribution record's fine-grid log has them.
- The other 13 rules of that run keep their counts exactly.
- `M5.W.3` counts 962 at 0.00025 µm and 0 at 0.001 µm. The rule measures
  0.25 nm above each even multiple of the track width, so it is empty on the
  coarser grid; its markers are the cross-polygon pairs of the table above.

Each of those 13 rules' cause and next step are in the
[first attribution record](drc-attribution/records/2026-12-30-asap7-n8/README.md)
(#179), made on the 0.001 µm stream of the December 28 route: `M4`-`M7.AUX.*` from our track offsets
and, probably, PDN strap position (their split is not established), `M1`/`M3`
tips from routing, mostly at router pin access (#190), and
`SDT.ACTIVE.AUX.2` from five shipped library cells (#191). Two newer decks did
not finish on the 0.001 µm stream in 6,000 s, flat or hierarchical (see
**Hierarchy** below)
([decision 0009](../spec/decisions/0009-decline-newer-asap7-deck-and-hierarchical-mode.md)
proposes not adopting them); neither was run on the 0.00025 µm stream.

**The 0.001 µm report's markers, and the grid limitation.** All 1,000 markers
listed in that report are `GATE.S.1`, so it gives no location for its other 14
rules, including `GATE.S.3`. In that stream, each marker's vertical midpoint
has a 34 nm gap between two 20 nm gates, which is the specified 54 nm pitch.
With the same writer, deck and KLayout 0.30.12, two such rectangles on the
stream's 1 nm grid give one `GATE.S.1` and two `GATE.S.3` hits; the same
rectangles on a 0.25 nm grid give no gate hits. That run's gate counts
therefore include hits that depend on the database grid. The same geometry on
a 0.25 nm grid gives 0 `GATE.S.1` and 0 `GATE.S.3`, so the grid explains both
totals (attribution record above); the full-deck run on the 0.00025 µm stream
agrees. [Upstream reproducer](https://github.com/2AMLogic/klayout-tools/issues/12232)

**Coverage, quoted from the report's `coverage` block** (the same values in
all three reports):

| Field | Value |
|---|---|
| `deck_layers` | `[]` |
| `layers_checked` | `[]` |
| `layers_in_stream_without_rules` | `[]` |
| `rules_skipped` | `[]` |
| `deck_scope` | `[]` |
| `unmodeled_rules` | `[]` |

The pinned native engine leaves `deck_layers`, `layers_checked` and
`layers_in_stream_without_rules` uncomputed. The report names no manual
chapters in `deck_scope`. Comparing `klt stats --per-layer` and the stream's shape
types with the adopted deck's `input()` pairs identifies these unread layers.

| Layer/datatype | Stream contents outside the deck inputs |
|---|---|
| `100/0` | 658,524 flattened polygons or boxes (658,956 on the stream before) |
| `1/251`, `3/251`, `19/251`, `40/251`, `50/251`, `60/251` | Text only |

The adopted deck declares 67 unimplemented DRM rule IDs in
`NOT_IMPLEMENTED`. The pinned writer recognizes gap metadata for its packaged
deck hash only, so each run's `unmodeled_rules` is empty. The first run's
original scaling record also gave `deck.rules_missing` as `[]`. Its append-only
correction takes the 67 missing IDs from the deck metadata and the empty
`rules_skipped` list from the run report. Both of those records describe the
same execution and cite the same report. Both January 1 records carry the 67
IDs and the empty `rules_skipped` list themselves.
[Deck metadata](flow/asap7-drc-deck.json) ·
[Pinned coverage writer](https://github.com/2AMLogic/klayout-tools/blob/1b91a1d15f443eec46f0f42506c2b3ff4dcd9fcf/src/klayout_tools/drc_klayout_coverage.py#L138-L149) ·
[Adopted deck inputs](https://github.com/2AMLogic/klayout-tools/blob/7ee09483b74867a47a05eb353015c2cf5ca33ef3/src/klayout_tools/decks/asap7.drc#L70-L103) ·
[Declared rule gaps](https://github.com/2AMLogic/klayout-tools/blob/7ee09483b74867a47a05eb353015c2cf5ca33ef3/src/klayout_tools/decks/asap7_rules.py#L578-L635)

**Memory macros are black boxes** (decision 0002). `npu_sram_bank` is in the
stream as an empty cell (0 shapes, 0 instances): neither its interior nor any
geometry of its own is checked. The routing around it is. No DRC result here
says anything about memory internals.

**Hierarchy.** The adopted `08dba3ee…` deck checks the whole layout flat; its
two runs are the only ones with a verdict. The runs below are all on the
0.001 µm stream. Upstream closed the hierarchy gap with a
newer deck (`978720e3…`) that accepts `--deck-var execution_mode=hierarchical`.
Both runs of that deck timed out at 6,000 s
([flat](tool-scaling/2026-12-30-drc-8x8-flat-5.json),
[hierarchical](tool-scaling/2026-12-30-drc-8x8-hierarchical-2.json), whose
[deck stdout](tool-scaling/2026-12-30-drc-8x8-hierarchical-2.deck-stdout.txt)
shows it ran hierarchically), as did both runs of its successor `6368c0a0…`
([flat](tool-scaling/2026-12-30-drc-8x8-flat-4.json),
[hierarchical](tool-scaling/2026-12-30-drc-8x8-hierarchical-1.json)). No run of
either newer deck has a verdict.
[Upstream issue](https://github.com/2AMLogic/klayout-tools/issues/12088) ·
[Implementation](https://github.com/2AMLogic/klayout-tools/pull/12149) ·
[Decision 0009](../spec/decisions/0009-decline-newer-asap7-deck-and-hierarchical-mode.md)

**Re-check the report.** The deck file is not committed. Take
`src/klayout_tools/decks/asap7.drc` from klayout-tools at `7ee09483b748`, then,
with the report writer at `1b91a1d1`:

```
klt drc --check layout/tool-scaling/2027-01-01-drc-8x8-flat-2.report.json --deck-file <asap7.drc>
```

It answers `status: match` for the input and deck hashes. The signoff report
marks this citation's `deck_drift` as `stale`: the pinned grader packages deck
`82a03bff…`. The batch runner downloads and verifies the
adopted deck in a temporary directory for each invocation.

The first run's original record, captured at `11a4fbc7`, contains the batch
machine's hostname in `host.id`. Its command names the time executable and deck paths
used on that run. The correction uses klt's pseudonym for that host, names
the executable as `time` and records exit 3 from the original GNU time
sidecar. A second correction writes the command as `env time`, since a shell
reads a bare `time` as its keyword. New runs use portable commands and scrub machine paths and
hostnames from published sidecars.

**Repeating a run.** `flow/batch-drc.sh` takes the first unused sequence on
the given date. Any existing file for a sequence reserves it, including logs
from an interrupted run. For batch jobs starting from separate copies of the
same checkout, pass distinct `--seq N` values before the date. The runner's
header gives the batch submit command. `TIMEOUT_S` is whole seconds. The
runner probes the engine `klt` will run (`KLT_KLAYOUT_BINARY`, else `PATH`).
With no GDS argument it runs the stream that item 2 attests
(`manifests/attestations/item-2.json`), held to the attested digest. Before
reserving a sequence it hashes the GDS and requires a layout record under
`records/` that publishes that digest and traces to an `ARRAY_N = 8`
synthesis, directly or through the DEF it replayed. An alternate input path
must contain those same bytes. A finished report must also identify that
input digest.
[Current item 2 layout record](records/2027-01-01-deck-grid-asap7-n8/run.json)

**Interrupted runs.** After HUP, INT or TERM the runner still writes the record
(a killed run is `did_not_finish_other`, published as below) and exits with the
signal's status. `flow/supervise.py` kills the whole timed process tree when
the signal reaches it, so klt and the engine do not outlive the record. A
signal to the runner alone lets the run finish. The record is published before
the `klt stats` and `klt cells` size queries. A signal during them leaves
`shape_count` and `cell_count` null. A signal to the supervisor or the process
group also ends GNU time, so
the runner keeps its own elapsed time (`<stem>.elapsed.txt`) and samples the
peak memory of the run every second (`<stem>.peak-rss.txt`); an unfinished
record takes what GNU time lost from these. SIGKILL or a lost host cannot be caught: the files left behind
have no `<stem>.json`, and `tests/test-drc-record.py` rejects them if committed.

**Publishing a failed run.** Collect the batch output, including the
`<stem>.pending.json`, timing and diagnostic files. File the tool gap and
use the filed issue URL to finalize the saved record from the repo root.

```sh
python3 -I layout/flow/write-drc-record.py finalize layout/tool-scaling/<stem>.pending.json --gap-issue <issue-url>
```

The command writes `<stem>.json` with the URL. Commit it with the report or
diagnostic output and any timing log. A completed record requires a GNU time
sidecar with the matching exit status, wall time and positive peak RSS.
Incomplete measurements are retained with the diagnostics in the pending
record. A timeout records the configured seconds.
For an OOM with a confirmed memory ceiling, pass `--memory-limit-gib <GiB>`.
An unknown ceiling is `null`. The record gives host capacity separately in `host.ram_gib`.

**External layout scale test.** The flat and hierarchical batch requests for
the 262,144-MAC release both reached klt's 64 MiB input limit before launch.
The [submission records](tool-scaling/external/) give the client costs for
the original requests and one repeat of each with captured timing and stderr.
[Decision 0010](../spec/decisions/0010-external-layout-scale-records.md)
identifies the input, the deck and the upstream gap.

## Regenerate the macro LEF

```
python3 -I layout/flow/gen-macro-lef.py > layout/macros/npu_sram_bank.lef
```
