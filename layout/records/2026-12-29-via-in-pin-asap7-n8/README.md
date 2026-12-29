# 2026-12-29 8 x 8 route attempt, via-in-pin, at klt `6d58cf55`: did not finish

Append-only record. A tool result against a predictive model, not a measurement.

**Outcome: `did_not_finish`.** `klt place-and-route` exited 1 after 9.5 s,
before any OpenROAD stage. The request added `route_pin_access` (M1-M2) and `via_pad_max_placements: 1000000`
to the current route's request (`request.json`).

**Stop point:** klt's open-input check refused the prepared netlist: 14 nets
that cells read and nothing drives (`klt.stderr.txt`, klayout-tools#11674).
It is unrelated to the request's options; `../2026-12-29-via-control-asap7-n8`
stopped the same way. The netlist defect is filed as
[#172](https://github.com/2AMLogic/asap7-npu/issues/172).

| | |
|---|---|
| klt | `6d58cf55ed89ca5180fa3491c66f56496bca5339` |
| OpenROAD | `26Q4-1310-g98c6045c72` on the image (`tool-versions.txt`); not started |
| Source | `bf49bdf4`, batch group `rs-20261229T170229Z-bf49bdf4` |
| Run time / peak memory | 9.5 s / 383,708 KiB |

No route, `via_pad_trim`, `tip_check`, `m4_grid_repair` or timing figures
exist for this run. The routes that did run are
`../2026-12-29-via-in-pin-bfd518-asap7-n8` and its control.
