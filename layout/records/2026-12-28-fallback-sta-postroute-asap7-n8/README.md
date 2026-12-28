# Predicted post-route timing at the 2.0 ns fallback, 8 × 8

The routed design fails the fallback. SS and TT have setup violations,
and all three corners have hold violations. The three-corner STA finished
in 470.58 s with a native peak RSS of 2,002,412 KiB. [Run](run.json) ·
[Request](sta-request.json) · [STA report](sta.json)

| Corner | Predicted worst setup slack (ns) | Setup violations | Predicted worst hold slack (ns) | Hold violations |
|---|---:|---:|---:|---:|
| RVT_SS | −1.23287 | 191 | −0.35264 | 184 |
| RVT_TT | −0.13499 | 31 | −0.24190 | 193 |
| RVT_FF | +0.44410 | 0 | −0.17675 | 257 |

The failing setup path at SS and TT is `u_ctrl/_2269_/QN` to
`u_rq/_28954_/D`. The worst hold path at every corner is `wb_dat_i[28]`
to `u_banks/g_bank_2_u_bank/rw_wdata[28]`. The four banks' placeholder
Liberty arcs count toward the predicted slacks. The `SIMPLE_RVT_FF`
header gives 0.7 V / 25 °C in the 0.77 V / 0 °C group, so the FF result
is provisional. The propagated clock reaches 4,589 sinks, I/O delays
are 0 ns, and each corner reports zero unconstrained endpoints and zero
unclocked registers. [Engine logs](openroad-logs/) · [Spec](../../../spec/npu.md#pvt-corners)

The request differs from the [1.0 ns target](../2026-12-28-target-sta-postroute-asap7-n8/)
only in clock period. Both reports hash the same routed DEF and the same
first-pass OpenRCX SPEF. OpenROAD reads it with zero SPEF reader warnings
and the reported delays change at every corner. All 80,118 SPEF names
match. The two supply nets and two loadless address inputs account for
the four missing design nets out of 80,122. Each corner reports
`annotation_complete: false`. Both the annotation verdict and the negative
slacks preclude an item 5 timing citation. [Input hashes](inputs.sha256) ·
[Two-pass extraction](../2026-12-26-sta-postroute-asap7-n8/spef-derivation/determinism.txt) ·
[Annotation reproducer](https://github.com/2AMLogic/klayout-tools/issues/11618)

## Reproduce

Use the tool installation in the [target run instructions](../2026-12-28-target-sta-postroute-asap7-n8/#reproduce).
The run uses `klt@de0563078388a905fa5c24861a3b482bf8aab764` and
native OpenROAD `26Q4-4893-gc5dfe53e3a`. The executable's SHA-256
matches the target run. Each corner's stdout is archived as `stdout.log.gz`
using `gzip -n`. [Tool versions](tool-versions.txt)

```sh
export KLT=/tmp/klt-npu-sta/bin/klt OPENROAD_THREADS=2 FLOW_TIMEOUT_S=1800
export STA_SPEF=layout/records/2026-12-26-sta-postroute-asap7-n8
PERIOD_NS=2.0 RECORD_DATE=replay-fallback layout/flow/sta-postroute.sh
```
