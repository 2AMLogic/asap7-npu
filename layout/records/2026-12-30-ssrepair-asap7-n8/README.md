# 8 × 8 route with slow-corner timing repair, December 30 (`ssrepair`)

A predicted result against ASAP7, a predictive PDK. This block is never fabricated.

| | |
|---|---|
| Synthesis record | `2026-10-27` (Yosys default adders) |
| Request changes | `pdk.corner: RVT_SS`, `setup_margin_ns: 0.4`, `hold_margin_ns: 0.02` |
| Outcome | finished, 0 route DRC violations (router's own check, not the DRC deck) |
| Router-estimate SS slack, setup / hold (ns) | −0.061 / −0.091 |
| Wall / peak RSS | 29:24 / 10,561,132 KiB, `m6i.4xlarge` |

The prepared netlist is committed. Run `sha256sum -c inputs.sha256` here to
verify all route inputs. [run.json](run.json) pins the GDS, DEF and post-route
netlist. [Restore the DEF for STA](../2026-12-30-sk-sta-postroute-asap7-n8/#restore-the-two-comparison-defs).
[Batch run](batch-run.json) (source commit) · [Request](request.json) · [Report](report.json)
· [Comparison of the routes](../2026-12-30-sk-sta-postroute-asap7-n8/)
