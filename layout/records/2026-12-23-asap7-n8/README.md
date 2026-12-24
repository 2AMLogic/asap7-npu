# 2026-12-23 ASAP7 place-and-route, `ARRAY_N = 8`, with the LEF/DEF layer map and the pinned klt: did not finish

Append-only record. A tool result against a predictive model, not a measurement.

**Outcome: `did_not_finish`.** This is the corrected re-run of
`../2026-12-10-asap7-n8/` (issue #105): the same source flow, klt pinned to
`93d2168f5af6d625f405874bfa6d69b51dc568fe`
(`klt 0.10.1.dev1301+g93d2168f5af6`, from `layout/flow/batch-requirements.txt`)
and the thread-option fix of PR #115 in the shim. The fix took: every
OpenROAD stage exited 0 and the route stage committed with 0 violations, the
first time this flow got past floorplan with the map installed and klt pinned.
klt then ran its own post-route step for the rest of the flow timeout and was
stopped by it: exit 124 after 1:50:00, `report.json` is `{}`, and **no** DEF,
GDS or post-route netlist was written. So `layer_map.resolution`,
`min_area_repair` and `via_pad_trim` are in no report, item 2 is not
re-attested from this record, and #105's first two acceptance criteria stay
open.

| | |
|---|---|
| Design, cells, macro | as `../2026-12-08-asap7-n8/`: `inputs.sha256` and `request.json` are byte-identical to it; the PDK root adds `klayout/tech/asap7.map` (`pdk-map` in `tool-versions.txt`) |
| Flow | `layout/flow/run.sh` via `batch-route.sh`, source commit `3e227f88` (`run.json`), batch job `rs-20261223T230949Z-3e227f88-s00`, on-demand `m6i.4xlarge`, 16 vCPU, 16 OpenROAD threads, flow timeout 6600 s |
| Tools | `klt 0.10.1.dev1301+g93d2168f5af6` (the pin; `batch-harness.log` shows `batch-route: klt pin 93d2168f...`), OpenROAD `26Q4-1310-g98c6045c72`, Yosys 0.68+ (`tool-versions.txt`) |
| Image | `ami-0acb2e711dd62cf72`, pin digest `47c3d107...` (`batch-image.json`) |
| Runtime | 6600.0 s flow wall (`/usr/bin/time -v`, the flow timeout), 6664 s job; the OpenROAD chain took about 16 min (`../2026-12-08-asap7-n8`, same inputs), so klt's own post-route step ran for about 94 min |
| Peak memory | 10,409,252 KiB (9.9 GiB), process-tree sample (`peak-rss.txt`); `/usr/bin/time -v` reports 10,407,660 KiB |

## What the record shows

- **The thread-option failure is gone.** `openroad-logs/*/invocation.json`
  records all four invocations with `returncode: 0`, and no transcript ends in
  usage text.
- **The route is the finished record's route.** `stages/npu_top_route.commit.json`:
  the detailed router converged in 5 iterations (31,391, 4,900, 4,331, 89, 0
  violations; 11:30 elapsed, 2:35:40 CPU), 80,291 nets routed, 0 unrouted,
  0 route DRC violations, 0 antenna violations, wirelength 301,019 um. Same
  figures as `../2026-12-08-asap7-n8`.
- **The layer map was resolved.** `klt.stderr.txt` has no "no KLayout LEF/DEF
  layer map was resolved" warning, which `../2026-12-08-asap7-n8/klt.stderr.txt`
  carries. What it carries instead are five KLayout DEF-reader warnings --
  no mapping for purpose `OUTLINE`, for `LABEL` on M4, M5 and M6, and for
  purpose `BLOCKAGE` in `npu_top.def` -- so the routed DEF was being read
  through the map when klt was stopped.
- **klt's post-route step did not finish.** `run.json` has
  `load_avg_after: 1.00 1.00 1.00`: one runnable thread for at least the last
  15 minutes of a step OpenROAD has already left (`time-v.txt`: 16,032 s user
  CPU against 6600 s wall). The step wrote nothing to stdout and nothing
  further to stderr before the timeout.

## Why it did not finish

Not instrumented by this record: `report.json` is `{}`, so klt does not name
the step it was in. The pin is the best evidence. `93d2168f` is dated
2026-12-08T15:26Z; klt PR #9681 (`1aba2cf5781b`, merged 2026-12-10T09:42Z),
which klayout-tools#9446 describes as the change for "via_pad_trim tests every
via placement against the whole merged metal region, so a large block's
DEF->GDS merge cannot finish", is not an ancestor of it (checked with
`git merge-base --is-ancestor` on 2026-12-24), while klt PR #9475
(`6299b57e58a1`, the ASAP7 minimum-area repair of klayout-tools#9447) is.
With no map, via-pad trim is skipped for want of an M1 routed-net layer
(`../2026-12-08-asap7-n8/report.json`, `via_pad_trim`); with the map it runs.
That is consistent with all three mapped runs (`../2026-12-08-r3-asap7-n8`,
which klt 0.9.0 ended after 49:44 with `{}`, and this one) and with nothing
in the unmapped ones, but one run at one pin does not isolate it: a run at a
pin that contains PR #9681 is the test.

The `LABEL`, `OUTLINE` and `BLOCKAGE` purposes are not in
`layout/flow/asap7.map`; whether they matter to LVS (#25) is not known here.

## Files

`request.json`, `npu_top_pnr_in.v`, `renames.json`, `tie.ys` (the flow's
inputs), `inputs.sha256`, `report.json` (`{}`), `run.json`,
`tool-versions.txt`, `time-v.txt`, `peak-rss.txt`, `klt.stderr.txt`, `stages/`
(the commit and metrics records of floorplan, place, CTS and route),
`openroad-logs/` (the four OpenROAD transcripts and `invocation.json` records,
which at this pin still carry no argv, klayout-tools#9763),
`batch-image.json`, `batch-run.json`, `batch-status.json`, `batch-harness.log`.

Predicted timing, a tool result only, from the route stage's commit record at
the 2.0 ns flow input with estimate-only parasitics: 0 setup and 0 hold
violations, worst setup slack +0.2425 ns, worst hold slack +0.0424 ns, clock
skew 0.019 ns. Nominal corner only, and not a signed-off stream: there is no
GDS in this record.
