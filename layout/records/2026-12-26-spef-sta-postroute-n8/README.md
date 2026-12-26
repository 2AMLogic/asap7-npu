# 2026-12-26 post-route SS SDF from the routed SPEF, `ARRAY_N = 8`: finished

Append-only record. A tool result against a predictive model, not a
measurement.

`layout/flow/postroute-sdf.sh` read the December 8 routed DEF and the OpenRCX
SPEF committed in
[the STA record](../2026-12-26-sta-postroute-asap7-n8/) into OpenROAD
`26Q3-1510` (`read_spef`, no parasitic estimate) at RVT_SS, 0.63 V / 100 °C,
with a 2.0 ns propagated clock and zero I/O delays. Before the run it checked
the DEF and netlist against the route's `run.json`, and the SPEF against its
record's hash and source DEF. [run.json](run.json) and
[inputs.sha256](inputs.sha256) hold the digests.

Wall time 31.89 s, 2 threads. The 31.0 MiB in `run.json` is the host-side RSS
of the Docker wrapper; the containerized engine's peak is unmeasured.

## Annotation coverage

| | |
|---|---|
| Drivers left unannotated by `read_spef` | 864 unannotated, 0 partially (`openroad.log`) |
| `INTERCONNECT` entries | 184,548, all nonzero |
| `IOPATH` entries / `TIMINGCHECK` sections | 352,421 / 4,585 |
| `INTERCONNECT` entries touching the four banks | 876, all nonzero, including all four clock pins |
| Internal bank `IOPATH` arcs | none: the banks have no Liberty view |

Which drivers make up the 864 has not been examined.

## Predicted timing at SS (`npu_top_ss.rpt`)

Worst setup slack −1.2329 ns (TNS −96.46 ns), worst hold slack +0.0140 ns,
setup clock skew 0.06 ns. No path through a bank is timed. The predicted clock
in `spec/npu.md` is unchanged and not claimed at any size.

## Earlier estimates

The [first](../2026-12-26-sta-postroute-n8/) and
[second](../2026-12-26-pf-sta-postroute-n8/) exports dropped the routing and
estimated wire delays by global route. Nearly all of those delays are zero.
