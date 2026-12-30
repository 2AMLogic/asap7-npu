# Predicted post-route STA at the 1.0 ns target, Sklansky route

Fails at all three corners. A predicted result against ASAP7, a predictive
PDK. Route: [`sk`](../2026-12-30-sk-asap7-n8/run.json). The SPEF is the
verified first pass of the
[2.0 ns record](../2026-12-30-sk-sta-postroute-asap7-n8/), so the two requests
differ only in period. Every corner is fully annotated, with a propagated clock
and complete constraints.

| Corner | Worst setup slack (ns) | Setup violations | Worst hold slack (ns) | Hold violations |
|---|---:|---:|---:|---:|
| RVT_SS | −1.175 | 2,806 | −0.013 | 1 |
| RVT_TT | −0.417 | 1,110 | −0.022 | 4 |
| RVT_FF (provisional) | −0.078 | 125 | −0.023 | 19 |

The bank placeholder Liberty arcs count toward these slacks.

```sh
DEF_RECORD=layout/records/2026-12-30-sk-asap7-n8 PERIOD_NS=1.0 \
  STA_SPEF=layout/records/2026-12-30-sk-sta-postroute-asap7-n8 \
  FLOW_TIMEOUT_S=2700 RECORD_DATE=replay-sk-target layout/flow/sta-postroute.sh
```
