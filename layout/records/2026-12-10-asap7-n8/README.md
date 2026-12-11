# 2026-12-10 ASAP7 place-and-route, `ARRAY_N = 8`, pinned post-route-diagnostics klt: did not finish

Append-only record. A tool result against a predictive model, not a measurement.

**Outcome: `did_not_finish`.** Re-run of `../2026-12-08-r3-asap7-n8/` (issue #105)
with klt pinned to the build containing 2AMLogic/klayout-tools#9498
(`93d2168f5af6d625f405874bfa6d69b51dc568fe`, `klt 0.10.1.dev1301+g93d2168f5af6`),
installed into the job venv from `layout/flow/batch-requirements.txt`. The pin
took effect: `batch-harness.log` shows `batch-route: klt pin 93d2168f...` and
the venv's `klt`.

klt exited 1 after 22 s in the **floorplan** stage, before routing.
`klt.stderr.txt` carries the error message beginning with
`openroad 'floorplan' stage exited with code 1`. klt's stdout (`report.json`)
contains `{}`, as in the r3 run. `openroad-logs/*/stdout.log` ends with usage
text after the OpenROAD `26Q4-1310-g98c6045c72` banner and 16-thread startup
message. The run produced no DEF, GDS or post-route netlist. The record leaves
#105's acceptance criteria open and item 2 still cites the original GDS.

| | |
|---|---|
| Job | `rs-20261210T232634Z-4aecabc7-s00`, on-demand `m6i.4xlarge`, source commit `4aecabc7` |
| Runtime | 22.1 s flow wall, 90 s job; peak 362,724 KiB |

The cause remains unverified because `invocation.json` omits the OpenROAD
argument vector. [klayout-tools#9763](https://github.com/2AMLogic/klayout-tools/issues/9763)
tracks the missing diagnostic.
