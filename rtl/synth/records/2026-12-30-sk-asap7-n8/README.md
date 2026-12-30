# 2026-12-30 ASAP7 synthesis, `ARRAY_N = 8`, Sklansky adders

Append-only record. A tool result against a predictive model, not a measurement.
A timing-closure trial (#81). Item 1 still cites the October 27 record.

| | |
|---|---|
| Sources | unchanged ([request](synth-request.json)) |
| Mapping | `arithmetic.adders: sklansky` and `clock_period_ns: 1.0` give ABC the spec's 1 GHz target (`-D 1000` ps in [the Yosys script](synth_npu_top.ys)) |
| Result | 75,887 instances; area 7,335.93 um^2 (black-boxed banks excluded) |
| Adder proofs | widths 9, 10, 13, 32, 34, 50 each `equivalent` ([envelope](envelope.json)) |
| Not run | whole-netlist equivalence; gate-level simulation |
| Runtime, peak memory | [time-v.txt](time-v.txt); the host was heavily loaded |

The run used a copy of the request one directory down, with `../` on each
source, so the envelope's `request_sha256` and paths differ from the committed
`synth-request.json`. The recorded `.ys` script has its host paths replaced.
