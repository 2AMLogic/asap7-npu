# 8 × 8 LVS on the January 1 deck-grid route

The [request](request.json) reads the compressed GDS attested for item 2
at `685cf6f` and the post-route Verilog from the [same route](../../records/2027-01-01-deck-grid-asap7-n8/).
[Input digests](inputs.sha256) cover both files, the request, both CDL
files and the macro LEF. All figures describe a tool run against the
predictive ASAP7 model.

## Timeout during netlist cleanup

The [scaling record](../../tool-scaling/2027-01-01-lvs-8x8-flat-1.json)
covers one run on a shared dispatch worker from 23:25 UTC on January 1 to
01:55 UTC on January 2. The 9,000 s limit returned [124](flat/exit-code.txt).
The supervisor recorded [9,001.95 s](flat/elapsed.txt) including teardown
and the external sampler observed [4,449,000 KiB](flat/peak-rss.txt) peak
RSS. klt emitted no JSON report, comparison, warning list or power verdict.

The [transcript](flat/stderr.txt) shows reference conversion in 12.5 s,
GDS read in 2.8 s and native connectivity extraction in 4,043.9 s.
Device combination and pin promotion followed. The trace reached
[`netlist.purge()`](https://github.com/2AMLogic/klayout-tools/blob/377a371962bfb448fdf6ff67c444ed79983102dc/src/klayout_tools/extract_netlist_cleanup.py#L132-L134)
at +4,186.607 s. The line after that call never appeared. The last
heartbeat reported 8,976 s on the extraction timer.
[Upstream finding](https://github.com/2AMLogic/klayout-tools/issues/12536#issuecomment-8296239675)

The [worker samples](flat/worker.txt) start partway through connectivity
extraction. The worker accumulated just 16.63 CPU seconds in the first
1,200 s sampled, with 2.1–2.9 million KiB swapped out. During cleanup,
from 00:36:55 through 01:51:56 UTC, it accumulated 3,489.68 CPU seconds in
4,501 s. The shared host affected wall time, and cleanup also consumed
substantial CPU time. These observations do not locate a bottleneck
inside KLayout's native call.

## Comparison requested

KLayout 0.30.14 through the signoff workflow's klt 0.10.16 runs the packaged
`asap7` FinFET deck. This run tests the item 4 path with the assumed NMOS
bulk tie to `VSS` and PMOS bulk tie to `VDD` from decision 0003. It does
not change the tool pin or acceptance criteria in the ratified spec.

The gate-level reference has 81,017 standard-cell instances. The RVT CDL
supplies the terminal order and transistor bodies for all 91 masters.
Of these, 13 masters (3,056 instances) occur in the pin's
[`KNOWN_UNSUPPORTED_ASAP7_CELLS`](https://github.com/2AMLogic/klayout-tools/blob/377a371962bfb448fdf6ff67c444ed79983102dc/src/klayout_tools/lvs_known_limits.py#L26).
The request enables `normalize_stacks` for equivalent series and parallel
stack representations, flattening on both sides, and power connectivity
for `VDD` and `VSS`.

Four more instances use the [empty bank declaration](../2026-12-30-finfet-grid/npu_sram_bank.cdl).
It lists the 125 terminals in [LEF order](../../macros/npu_sram_bank.lef).
Reference flattening drops empty instances. klt 0.10.16 refuses
`layout.abstract_cells` on this deck, so the pin comparison described in
proposed decision 0002 is unavailable. Neither macro pin connections nor
interiors are verified. [klayout-tools#12082](https://github.com/2AMLogic/klayout-tools/issues/12082)

The [offline check](../../flow/tests/test-lvs-record.py) groups GDS masters
by stripping a terminal `$VAR` and digits for counting only. All 81,021
reference instances are accounted for by master and multiplicity. The
remaining GDS placements are 782,976 vias, 574,026 fillers and 3,480 taps.
This inventory checks the input pairing. It says nothing about connectivity
and makes no change to the GDS or reference fed to klt.

## Hierarchy

`flat` names the requested **comparison**. The FinFET extractor constructs
a [recursive LayoutToNetlist](https://github.com/2AMLogic/klayout-tools/blob/377a371962bfb448fdf6ff67c444ed79983102dc/src/klayout_tools/extract_finfet.py#L860-L894).
With stack normalization enabled, klt applies
[`flatten_layout` and `flatten_reference`](https://github.com/2AMLogic/klayout-tools/blob/377a371962bfb448fdf6ff67c444ed79983102dc/src/klayout_tools/lvs_layout_stage.py#L426-L469)
after extraction. Disabling both retains hierarchy for the comparison
but runs the same extraction. The separate [`layout.hierarchical` mode](https://github.com/2AMLogic/klayout-tools/blob/377a371962bfb448fdf6ff67c444ed79983102dc/src/klayout_tools/extract_hierarchical_preflight.py#L140-L144)
accepts only the curated sky130 deck. No second run was launched.
Both comparison modes remain outstanding.

## Repeat

Use a scratch checkout on Linux. Run from the repository root with uv,
GNU timeout and curl. The vendor CDL comes from
[`asap7sc7p5t_28` at `f970bd3c`](https://github.com/The-OpenROAD-Project/asap7sc7p5t_28/blob/f970bd3c3292b79ae4d022a3ec80533534614066/CDL/LVS/asap7sc7p5t_28_R.cdl).
The runner verifies all six hashes before launch and requires a fresh
output directory.

```sh
case_dir=layout/lvs/2027-01-01-deck-grid
uv venv --python 3.12 .venv
. .venv/bin/activate
uv pip install 'klayout-tools @ git+https://github.com/2AMLogic/klayout-tools@377a371962bfb448fdf6ff67c444ed79983102dc' klayout==0.30.14
curl -fsSL -o "$case_dir/asap7sc7p5t_28_R.cdl" \
  https://raw.githubusercontent.com/The-OpenROAD-Project/asap7sc7p5t_28/f970bd3c3292b79ae4d022a3ec80533534614066/CDL/LVS/asap7sc7p5t_28_R.cdl
"$case_dir/run.sh" .klt-lvs-repeat
```

[run.sh](run.sh) times one invocation of the klt CLI. The external
[supervisor](../../flow/supervise.py) records monotonic wall seconds
and reaps descendants. The [sampler](../../flow/sample-peak-rss.py)
reads the largest single-process `VmHWM` in the process tree every second,
including children the timed process might never reap. The
[trace wrapper](trace-klt.py) uses CPython's `sys.monitoring` to log
the first visit to selected source lines in the installed extractor.
A `trace +` time starts just before CLI entry. klt's own extraction timer
starts after reference conversion. A line records entry to the indicated operation.

The optional [worker samples](flat/worker.txt) were collected separately
every five minutes from the klt extraction child. For a repeat, identify
the active extraction PID and use `/proc/<pid>/stat` fields 3, 12 and
14 + 15 (state, major faults, user + system ticks divided by
`getconf CLK_TCK`), `VmRSS` and `VmSwap` from `/proc/<pid>/status` and the
first field of `/proc/loadavg`. The peak RSS figure comes from the
one-second sampler that ran from launch.
