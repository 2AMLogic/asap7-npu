# 2026-12-10 ASAP7 place-and-route, `ARRAY_N = 8`, pinned post-route-diagnostics klt: did not finish

Append-only record. A tool result against a predictive model, not a measurement.

**Outcome: `did_not_finish`.** Re-run of `../2026-12-08-r3-asap7-n8/` (issue #105)
with klt pinned to the build containing 2AMLogic/klayout-tools#9498
(`93d2168f5af6d625f405874bfa6d69b51dc568fe`, `klt 0.10.1.dev1301+g93d2168f5af6`),
installed into the job venv from `layout/flow/batch-requirements.txt`. The pin
took effect: `batch-harness.log` shows `batch-route: klt pin 93d2168f...` and
the venv's `klt`.

klt exited 1 after 22 s, in the **floorplan** stage, before any route work:
`report.json` carries `error.message: openroad 'floorplan' stage exited with code 1`.
`openroad-logs/*/stdout.log` is OpenROAD's usage text only (image OpenROAD
`26Q4-1310-g98c6045c72`, 16 threads), i.e. the image's OpenROAD rejected the
command line this klt built. No DEF, GDS or post-route netlist; so none of
#105's acceptance criteria are met by this record and item 2 is not re-attested.

| | |
|---|---|
| Job | `rs-20261210T232634Z-4aecabc7-s00`, on-demand `m6i.4xlarge`, source commit `4aecabc7` |
| Runtime | 22.1 s flow wall, 90 s job; peak 362,724 KiB |

Not established: which argument OpenROAD rejected. `invocation.json` records no
argv, so the cause is not recoverable from this record. It is not known whether
it is a klt/OpenROAD version skew or something in this flow's inputs.
