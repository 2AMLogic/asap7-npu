# 8 × 8 timing-closure trials, December 30: 2.0 ns still fails

Predicted results against ASAP7, a predictive PDK. This block is never
fabricated. The closest route misses the 2.0 ns fallback by 0.175 ns of SS
setup and at most 0.023 ns of hold. The December 28 route missed SS setup by
1.151 ns. Item 5 gets no STA citation.

## Extracted SPEF, three corners, 2.0 ns

Worst slack in ns, violating endpoints in parentheses. Every run reports
`annotation_complete: true` at each corner, a propagated clock and no
unconstrained inputs, endpoints or unclocked registers.

| Route | Adders | Repair corner, setup / hold margin | SS setup | SS hold | TT setup | TT hold | FF setup | FF hold |
|---|---|---|---:|---:|---:|---:|---:|---:|
| [December 28](../2026-12-29-mapped-fallback-sta-postroute-asap7-n8/) | Yosys default | TT, none | −1.151 (181) | +0.041 | −0.079 (31) | +0.010 | +0.453 | −0.004 (11) |
| [`ssrepair`](../2026-12-30-ssrepair-sta-postroute-asap7-n8/) | Yosys default | SS, 0.4 / 0.02 | −0.352 (60) | +0.025 | +0.443 | +0.014 | +0.824 | −0.002 (7) |
| [`ks`](../2026-12-30-ks-sta-postroute-asap7-n8/) | Kogge-Stone | SS, 0.4 / 0.02 | −0.170 (31) | −0.031 (27) | +0.567 | −0.035 (101) | +0.931 | −0.036 (163) |
| **`sk`** (this record) | Sklansky | SS, 0.4 / 0.02 | **−0.175 (123)** | **−0.013 (1)** | +0.583 | −0.022 (4) | +0.922 | −0.023 (19) |

- Setup: the worst SS path is `u_ctrl/_1999_/QN` to `u_rq/_26879_/D`, in the
  requantizer's round-and-saturate logic. TT and FF meet setup.
- Hold: the worst path is `wb_adr_i[13]` to `u_banks/_1856_/D` at all three
  corners. Both I/O delays are 0 ns, against a propagated clock.
- Raising the hold margin to 0.06 ns ([`ks-hold`](../2026-12-30-ks-hold-asap7-n8/),
  [`sk-hold`](../2026-12-30-sk-hold-asap7-n8/)) left the router-estimate setup unchanged
  and made router-estimate hold worse. No
  extracted STA was run on either.
- All four banks' placeholder Liberty arcs count toward these slacks. They
  are not a memory timing result. `SIMPLE_RVT_FF` has a 0.7 V / 25 °C header
  in the 0.77 V / 0 °C group, so FF is provisional
  ([spec](../../../spec/npu.md#pvt-corners)).

The 1.0 ns target is in the
[target record](../2026-12-30-sk-target-sta-postroute-asap7-n8/).

## What changed, and what did not

The RTL, the timing constraints and the targets are unchanged. Two flow inputs
changed.

- **Synthesis** requests klt's `arithmetic.adders`
  ([Sklansky](../../../rtl/synth/records/2026-12-30-sk-asap7-n8/),
  [Kogge-Stone](../../../rtl/synth/records/2026-12-30-ks-asap7-n8/)). klt
  proved each substituted adder width (9, 10, 13, 32, 34, 50) equivalent to
  `a + b + cin`. **Whole-netlist equivalence to the RTL was not run**, and
  neither was gate-level simulation.
- **Route** sets `pdk.corner: RVT_SS` with repair margins. The default request
  is unchanged.

Items 1 and 2 still cite the October 27 netlist and its stream. A passing
route on a new netlist would need those citations revisited.

## Reproduce

Run STA from the repository root with the tools of the
[December 29 target run](../2026-12-29-mapped-target-sta-postroute-asap7-n8/#reproduce)
(native OpenROAD `26Q4-4893-gc5dfe53e3a`, klt `1b91a1d1`, the same RCX rules).

```sh
DEF_RECORD=layout/records/2026-12-30-sk-asap7-n8 PERIOD_NS=2.0 \
  FLOW_TIMEOUT_S=2700 RECORD_DATE=replay-sk layout/flow/sta-postroute.sh
```

The route is one batch job (klt pin in `flow/batch-requirements.txt`):

```sh
repo-script-submit.py --source-dir . --script layout/flow/batch-route.sh \
  --shard "2026-12-30-sk 6600 REPAIR_CORNER=RVT_SS SETUP_MARGIN_NS=0.4 HOLD_MARGIN_NS=0.02 SYNTH_RECORD=rtl/synth/records/2026-12-30-sk-asap7-n8" \
  --output layout/records/2026-12-30-sk-asap7-n8 --capacity on-demand --pip py7zr \
  --requirements layout/flow/batch-requirements.txt --wait-for-capacity 600
```

Corner stdout logs may be archived with `gzip -n`.
