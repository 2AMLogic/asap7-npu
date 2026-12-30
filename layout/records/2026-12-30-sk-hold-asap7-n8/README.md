# 8 × 8 route with slow-corner timing repair, December 30 (`sk-hold`)

A predicted result against ASAP7, a predictive PDK. This block is never fabricated.

| | |
|---|---|
| Synthesis record | `2026-12-30-sk` (Sklansky) |
| Request changes | `pdk.corner: RVT_SS`, `setup_margin_ns: 0.4`, `hold_margin_ns: 0.06` |
| Outcome | finished, 0 route DRC violations (router's own check, not the DRC deck) |
| Router-estimate SS slack, setup / hold (ns) | +0.087 / −0.096 |
| Wall / peak RSS | 47:27 / 10,800,488 KiB, `m6i.4xlarge` |

The GDS, DEF, post-route netlist and router input netlist are **not committed**, to keep the
repository small. Their sha256 are in [run.json](run.json) and [inputs.sha256](inputs.sha256),
so `inputs.sha256` does not check clean in this directory. To get them back, rerun the job.
[Batch run](batch-run.json) (source commit) · [Request](request.json) · [Report](report.json)
· [Comparison of the routes](../2026-12-30-sk-sta-postroute-asap7-n8/)
