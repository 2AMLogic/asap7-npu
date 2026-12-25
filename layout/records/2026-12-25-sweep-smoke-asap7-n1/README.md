# Post-route corner sweep, small routed case (issue #134)

Predicted results against ASAP7, a predictive PDK. This block is never
fabricated. This is **not** an NPU result: the design is the hand-written
`layout/flow/smoke/2026-12-25-asap7-n1` netlist, one `npu_sram_bank` and a few
flops. The `n1` in the name only satisfies `run.sh`'s record naming.

## What it shows

klt's post-route corner sweep runs to completion at the pinned klt:
`klayout-tools` `729b48415455543d2bc2fc8c4d4f29a757c20177` (tag v0.10.2), with
the macro's Liberty view read at each corner
(`stages/npu_top_route_corner*_metrics.json`, `report.json` `corners[]`,
`openroad-logs/`).

| Corner | Predicted setup slack (ns) | Predicted hold slack (ns) | Max-transition violations |
|---|---|---|---|
| `RVT_SS` | 1.12284 | 0.07380 | 8 |
| `RVT_TT` | 1.38544 | 0.04888 | 0 |
| `RVT_FF` (provisional) | 1.54563 | 0.03433 | 0 |

No timing claim follows from these. Paths through the bank use placeholder arcs
(`gen-macro-lib.py`), parasitics are estimated, and FF is provisional (the
`SIMPLE_RVT_FF` header anomaly, `spec/npu.md` PVT corners).

## Why `run.json` says `did_not_finish`

klt exited 0 with `status: ok` and `stage_reached: route`, but `report.json`
has no GDS, DEF or netlist path, so none was copied here. klt at this pin
reports a run's outputs as `external`, with no path, when the request is in a
git-ignored directory, and `run.sh` writes it to `layout/flow/work/`
(klayout-tools#10993). The sweep is unaffected. The outcome is left as the
runner wrote it.

## How it was run

On a shared dispatch host, not the batch image (OpenROAD
`26Q3-1510-g6cb3f2b704`, 2 threads, klt installed from the pin into a venv):

```
KLT=<venv>/bin/klt RECORD_DATE=2026-12-25-sweep-smoke FLOW_TIMEOUT_S=500 \
  layout/flow/run.sh layout/flow/smoke/2026-12-25-asap7-n1
```
