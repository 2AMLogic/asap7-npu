# 2026-12-27 ASAP7 place-and-route, `ARRAY_N = 8`, at the klt power-stack fix commit: did not finish, in the floorplan stage

Append-only record. A tool result against a predictive model, not a measurement.

**Outcome: `did_not_finish`.** klt exited 1 in the floorplan stage after
41.52 s: OpenROAD ended with `[CRITICAL ORD-2008] unknown master term type`
inside klt's macro pin gap probe. No stage committed, `report.json` is `{}`,
and no DEF, GDS or post-route netlist was written. This is the first run at a
klt that carries the power-stack repair fix (klayout-tools#11180, klt PR
#11208), and it says nothing about that fix: the run never reached the
DEF-to-GDS merge.

The cause is known upstream and fixed: klayout-tools#11124, "macro pin-gap
probe aborts the floorplan stage with ORD-2008", closed by klt PR #11135
(`344c97a39` on `main`, 2026-12-27), which runs the probe in its own OpenROAD
process. `layout/flow/batch-requirements.txt` now pins that commit.

| | |
|---|---|
| Design, cells, macro | as `../2026-12-24-asap7-n8/`: `npu_top_pnr_in.v` and `renames.json` are byte-identical (only the job path in `tie.ys` differs). `request.json` differs where `make-request.py` on main differs from the December 24 one: `pdk.sweep_corners` names `RVT_SS`, `RVT_TT` and `RVT_FF`, and each macro carries its three `lib` views. The PDK root carries `klayout/tech/asap7.map` (`pdk-map` in `tool-versions.txt`) |
| Flow | `layout/flow/run.sh` via `batch-route.sh`, source commit `fefce3b` (`run.json`), batch job `rs-20261227T233318Z-fefce3b6-s00`, on-demand `m6i.4xlarge`, 16 vCPU, 16 OpenROAD threads, flow timeout 6600 s (not reached) |
| klt | `761504d9255acf66d0951f6fcec46a5dc70449e6`, the `main` merge commit of klt PR #11208; installs as `klt 0.10.14.dev81+g761504d9255a` (`batch-harness.log` shows `batch-route: klt pin 761504d9...`). No tagged release contains that commit (v0.10.13 predates it) |
| Other tools | OpenROAD `26Q4-1310-g98c6045c72`, Yosys 0.68+ (`tool-versions.txt`) |
| Image | `ami-0acb2e711dd62cf72`, pin digest `47c3d107...` (`batch-image.json`); the submitter warned that the image is stale against the pin file of the submitting checkout (`expected_pin_digest` in `batch-run.json`), as for the December 23 and 24 records |
| Runtime | 41.52 s flow wall (`/usr/bin/time -v`); 107 s job |
| Peak memory | 685,576 KiB (0.65 GiB), `/usr/bin/time -v`; the process-tree sample read 511,708 KiB (`peak-rss.txt`) |

## What the record shows

- **The pin is the one asked for, and the thread-option fix holds.**
  `batch-route.sh` accepted only the pinned build, `batch-run.json` has
  `requirements_exit_code: 0`, and the floorplan `invocation.json` carries
  `openroad -no_init -exit -threads 1 -metrics ...`: one `-threads`, the
  form of PR #115.
- **The floorplan itself completed before the probe.** `openroad-logs/*/stdout.log`
  carries the rows (573, cut to 1176), the four macros at the request's
  origins, 1146 endcaps, 1128 tapcells and the PDN (`PDN-0500 Runtime: 0.54s`).
  Up to the PDN it is `../2026-12-24-asap7-n8/`'s floorplan log line for line
  (job paths set aside) but for the macro Liberty lines below.
- **The probe ran and then the engine ended.** The next lines are the
  probe's: one `KLT_MACRO_PIN_GAPS` record (north edges of 64 pins, south
  edges of 59, per macro) and eight `KLT_MACRO_GAP_WIRED` lines, each `0`
  wired. The last line is `[CRITICAL ORD-2008] unknown master term type`.
  No `KLT_MACRO_GAPS_FAILED` line follows, so the probe's Tcl `catch` did
  not intercept the exit, which is the failure of klayout-tools#11124.
- **The macro timing inputs changed.** The December 24 request omitted macro
  Liberty views, and OpenROAD reported `ORD-2011` for the missing
  `npu_sram_bank` Liberty cell. The December 27 request supplied placeholder
  SS, TT and FF views for each bank. The floorplan read `npu_sram_bank_tt.lib`
  and logged three duplicate-library warnings (`STA-1140`).
- **The klt pin added the macro pin gap probe.** The December 24 floorplan
  log ends at the PDN. At this pin the probe ran after the PDN and stopped
  the stage before it could commit.

## Why it did not finish

klt's macro pin gap probe (klayout-tools#10486) shares the floorplan
stage's OpenROAD process. On this design the engine exits with
`ORD-2008` during the probe, after the `KLT_MACRO_GAP_WIRED` lines and before
any `KLT_MACRO_GAP` measurement, and `utl::CRITICAL` ends the process rather
than raising a Tcl error. Which term has the unknown type is not identified
here: all 125 pins of `layout/macros/npu_sram_bank.lef` carry a `DIRECTION`.

klayout-tools#11124 was filed for a LEF-only macro on another PDK and closed
by PR #11135 before this run; this record is a second observation, on ASAP7,
with four macros that carry Liberty views. It is the reason the batch pin is
now the merge commit of that PR and not `761504d9`.

## Next

`layout/records/2026-12-28-asap7-n8/` is the same flow at
`344c97a398c820ed6f98eae5a5d647b417f88642`, which contains both changes.

## Files

`request.json`, `npu_top_pnr_in.v`, `renames.json`, `tie.ys` (the flow's
inputs), `inputs.sha256`, `report.json` (`{}`), `klt.stderr.txt` (klt's error
envelope), `run.json`, `tool-versions.txt`, `time-v.txt`, `peak-rss.txt`,
`openroad-logs/` (the floorplan transcript and its `invocation.json`),
`batch-image.json`, `batch-run.json`, `batch-status.json`, `batch-harness.log`.
There is no `stages/`: no stage committed.

No timing figure: no stage reached its commit record, and there is no GDS in
this record.
