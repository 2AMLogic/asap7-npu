# 2026-12-08 r3 ASAP7 place-and-route, `ARRAY_N = 8`, with the LEF/DEF layer map: did not finish

Append-only record. A tool result against a predictive model, not a measurement.

**Outcome: `did_not_finish`.** This is the re-run of `../2026-12-08-asap7-n8/`
with `layout/flow/asap7.map` installed (issue #105). `klt place-and-route`
(klt 0.9.0, the batch image's) ran the whole OpenROAD chain, the route stage
committed (`stages/npu_top_route.commit.json`: 0 antenna violations, 0 route DRC
violations, worst setup slack 0.2425 ns, predicted), and then klt exited 0
after 49:44 having written `{}` to stdout (`report.json`) and **no** DEF,
GDS or post-route netlist. So `layer_map.resolution`, `min_area_repair` and
`via_pad_trim` are not in any report: #105's third acceptance criterion is
not met by this record, and item 2 is not re-attested from it.

| | |
|---|---|
| Design, cells, macro | as `../2026-12-08-asap7-n8/` (`inputs.sha256` is the same list) |
| Only change | the PDK root now carries `klayout/tech/asap7.map` and `assets.klayout` (`layout/flow/make-pdk-root.sh`); the batch log's `physical views mapped` line is from that script |
| Flow | `layout/flow/run.sh` via `batch-route.sh`, source commit `17ebb8a0` (`run.json`), batch job `rs-105-r3-s00`, on-demand `m6i.4xlarge`, 16 vCPU, 16 OpenROAD threads |
| Runtime | 49:44 wall (2984.15 s, `/usr/bin/time -v`) |
| Peak memory | 10,442,312 KiB (10.0 GiB), process-tree sample (`peak-rss.txt`) |

What this record does not show: whether the map or something else made klt
stop after route. The map is the only input that changed against the
finished record, but one run does not isolate it. The previous record's
stderr carried the "no layer map" warning; this one's does not, which is
consistent with the map being found.
