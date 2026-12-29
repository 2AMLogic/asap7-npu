# Predicted post-route timing at 2.0 ns on the mapped 8 × 8 route

The mapped December 28 route fails the 2.0 ns fallback. SS and TT miss
setup, and provisional FF misses hold. The three-corner STA finished in
984.01 s with a native peak RSS of 2,261,284 KiB.
[Route](../2026-12-28-rerun-asap7-n8/run.json) · [Run](run.json)
· [Request](sta-request.json) · [STA report](sta.json)

| Corner | Predicted worst setup slack (ns) | Setup violations | Predicted worst hold slack (ns) | Hold violations |
|---|---:|---:|---:|---:|
| RVT_SS | −1.15085 | 181 | +0.04053 | 0 |
| RVT_TT | −0.07939 | 31 | +0.00990 | 0 |
| RVT_FF | +0.45304 | 0 | −0.00365 | 11 |

The worst setup path at SS and TT is `u_ctrl/_2269_/QN` to
`u_rq/_28958_/D`. At SS, the data arrives at 3.595875 ns against a
2.445025 ns requirement. The worst FF hold path is `wb_sel_i[0]` to
`u_host/_3555_/D`. Both I/O delays are 0 ns. All four banks' placeholder
Liberty arcs count toward these predicted slacks. The `SIMPLE_RVT_FF`
header gives 0.7 V / 25 °C in the 0.77 V / 0 °C group, so FF remains
provisional. [Engine logs](openroad-logs/) · [Spec](../../../spec/npu.md#pvt-corners)

The STA requests differ only in clock period. The fallback used the
target's verified first-pass SPEF and the same DEF, LEFs and Liberty views.
All three corners report `annotation_complete: true` for 80,338 eligible
nets, a propagated clock at 4,589 sinks and zero unconstrained inputs,
unconstrained endpoints or unclocked registers.
[Two-pass extraction](../2026-12-29-mapped-target-sta-postroute-asap7-n8/spef-derivation/determinism.txt)
· [Input hashes](inputs.sha256) · [Tool versions](tool-versions.txt)

Item 5 still has only the passing functional citation. Timing closure
requires improving setup on the controller-to-requantizer path and
hold at FF. A fresh route also depends on correcting the prepared netlist.
The input check at the batch pin (`6d58cf55`) reports 14 undriven nets in
the netlist used for this route, including `a_lo[13]` in the host.
[Prepared netlist](../2026-12-28-rerun-asap7-n8/npu_top_pnr_in.v)
· [Netlist-preparation issue](https://github.com/2AMLogic/asap7-npu/issues/172)

## Reproduce

Use the native OpenROAD build and pinned `KLT` installation from the
[target run](../2026-12-29-mapped-target-sta-postroute-asap7-n8/#reproduce).
From the repository root, replay its committed extraction on the same DEF.

```sh
export DEF_RECORD=layout/records/2026-12-28-rerun-asap7-n8
export STA_SPEF=layout/records/2026-12-29-mapped-target-sta-postroute-asap7-n8
OPENROAD_THREADS=2 FLOW_TIMEOUT_S=2700 PERIOD_NS=2.0 RECORD_DATE=replay-mapped-fallback \
  layout/flow/sta-postroute.sh
```

The corner stdout logs in this record are archived with `gzip -n`.
