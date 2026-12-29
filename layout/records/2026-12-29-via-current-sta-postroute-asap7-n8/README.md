# 2026-12-29 extracted-parasitics STA of the current routed DEF, 2.0 ns

Append-only record. A tool result against a predictive model, not a measurement.
Every timing figure is predicted.

**Outcome: `finished`.** `flow/sta-postroute.sh` on the routed DEF of
`../2026-12-28-rerun-asap7-n8`: OpenRCX extraction run twice (equal apart from the date line), then
`klt sta` at a 2.0 ns period, klt `6d58cf55`, OpenROAD `26Q3-1510-g6cb3f2b704`
on a shared dispatch worker (`tool-versions.txt`). 1,549.6 s for the STA stage.
`run.json` `host_peak_rss_kib` excludes the container's memory.

The baseline for the via-in-pin comparison (#170); the numbers are in
`../2026-12-29-via-in-pin-sta-postroute-asap7-n8/README.md`.
