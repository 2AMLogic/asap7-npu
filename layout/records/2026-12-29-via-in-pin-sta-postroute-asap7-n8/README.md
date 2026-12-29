# 2026-12-29 extracted-parasitics STA of the via-in-pin routed DEF, 2.0 ns

Append-only record. A tool result against a predictive model, not a measurement.
Every timing figure is predicted.

**Outcome: `finished`.** `flow/sta-postroute.sh` on the routed DEF of
`../2026-12-29-via-in-pin-bfd518-asap7-n8`: OpenRCX extraction run twice (equal apart from the date line), then
`klt sta` at a 2.0 ns period, klt `6d58cf55`, OpenROAD `26Q3-1510-g6cb3f2b704`
on a shared dispatch worker (`tool-versions.txt`). 1,355.56 s for the STA stage.
`run.json` `host_peak_rss_kib` excludes the container's memory.

## Against the current DEF

Same runner, parasitics method (OpenRCX on each DEF), period, corners, klt and
engine. Current is `../2026-12-29-via-current-sta-postroute-asap7-n8`. Slacks and
totals in ns, predicted.

| Corner | Worst setup: current / via-in-pin | Setup TNS | Setup violations | Worst hold: current / via-in-pin | Hold TNS | Hold violations |
|---|---|---|---|---|---|---|
| `RVT_SS` | -1.15085 / -1.15964 | -89.83 / -93.44 | 181 / 187 | +0.04053 / +0.03112 | 0 / 0 | 0 / 0 |
| `RVT_TT` | -0.07939 / -0.08673 | -1.72 / -1.83 | 31 / 31 | +0.00990 / +0.00401 | 0 / 0 | 0 / 0 |
| `RVT_FF` (provisional) | +0.45304 / +0.44906 | 0 / 0 | 0 / 0 | -0.00365 / -0.00717 | -0.021 / -0.014 | 11 / 2 |

The via-in-pin route is slightly worse in worst slack at every corner (`RVT_SS`
setup by 9 ps). No target is claimed met. The memory banks use placeholder
Liberty views. These figures are not comparable with the routes' own
estimate-only timing.
