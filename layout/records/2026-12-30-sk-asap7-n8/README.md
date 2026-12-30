# 8 × 8 route with slow-corner timing repair, December 30 (`sk`)

A predicted result against ASAP7, a predictive PDK. This block is never fabricated.

| | |
|---|---|
| Synthesis record | `2026-12-30-sk` (Sklansky) |
| Request changes | `pdk.corner: RVT_SS`, `setup_margin_ns: 0.4`, `hold_margin_ns: 0.02` |
| Outcome | finished, 0 route DRC violations (router's own check, not the DRC deck) |
| Router-estimate SS slack, setup / hold (ns) | +0.087 / −0.031 |
| Wall / peak RSS | 48:21 / 10,580,416 KiB, `m6i.4xlarge` |

The GDS, DEF and netlists are committed.
[Batch run](batch-run.json) (source commit) · [Request](request.json) · [Report](report.json)
· [Comparison of the routes](../2026-12-30-sk-sta-postroute-asap7-n8/)
