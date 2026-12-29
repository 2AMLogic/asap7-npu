# Predicted post-route timing at 1.0 ns on the mapped 8 × 8 route

All three corners miss the 1.0 ns setup target. RVT_FF also has 11 hold
violations. STA used the December 28 routed DEF that supplied the
December 29 item 2 GDS replay. [Route](../2026-12-28-rerun-asap7-n8/run.json)
· [Item 2 replay](../2026-12-29-nosampler-from-def-asap7-n8/run.json)
· [Request](sta-request.json) · [STA report](sta.json)

| Corner | Predicted worst setup slack (ns) | Setup violations | Predicted worst hold slack (ns) | Hold violations |
|---|---:|---:|---:|---:|
| RVT_SS | −2.15085 | 3,038 | +0.04053 | 0 |
| RVT_TT | −1.07939 | 987 | +0.00990 | 0 |
| RVT_FF | −0.54696 | 207 | −0.00365 | 11 |

At SS and TT the worst setup path is `u_ctrl/_2269_/QN` to
`u_rq/_28958_/D`. At FF it is `u_ctrl/_2265_/QN` to `u_rq/_28969_/D`.
The worst failing hold path at FF is `wb_sel_i[0]` to `u_host/_3555_/D`.
All four banks' placeholder Liberty arcs count toward timing. The four
other FF libraries specify 0.77 V and 0 °C while the `SIMPLE_RVT_FF` header
specifies 0.7 V and 25 °C, so FF remains provisional.
[Engine logs](openroad-logs/) · [Corner specification](../../../spec/npu.md#pvt-corners)

## Extraction and constraints

OpenRCX extracted the DEF twice with the pinned ASAP7 rules. With the
`*DATE` header removed both SPEFs hash to
`654e2da9d07647a610c53078e2d18c5b817ec80d1759a9917523c25327f04412`.
The archived first pass supplies the same single interconnect corner
(MinMax0) to all three Liberty corners. Its full hash and the decompressed
DEF hash match the STA report. [Two-pass extraction](spef-derivation/determinism.txt)
· [Input hashes](inputs.sha256)

At each corner `klt` reports `annotation_complete: true`. All 80,338
eligible design nets match the SPEF. The tool exempts 175 nets and
classifies the 875 fully unannotated drivers as 873 floating and two
loadless inputs. The SPEF reader reports zero warnings, zero drivers are
partially annotated, and the reported path delays change after annotation.
The workflow pin includes the [annotation fix](https://github.com/2AMLogic/klayout-tools/pull/11640).

The propagated clock reaches 4,589 sinks. Input and output delays are
0 ns, with zero unconstrained inputs, unconstrained endpoints and
unclocked registers at every corner. The timed STA stage took 1,264.66 s
with a native peak RSS of 2,239,224 KiB. The two extraction stages took
30.22 s and 33.55 s. Extraction and corner stdout logs are archived with `gzip -n`.
[Stage record](run.json) · [2.0 ns fallback](../2026-12-29-mapped-fallback-sta-postroute-asap7-n8/)

## Reproduce

Use native OpenROAD `26Q4-4893-gc5dfe53e3a` on PATH, GNU time, uv and the
signoff workflow's `klt` pin. The OpenROAD executable and the fifteen standard-cell
Liberty files are identified by SHA-256 in [tool-versions.txt](tool-versions.txt).
[OpenROAD release](https://github.com/The-OpenROAD-Project/OpenROAD/releases/tag/26Q4-4893-gc5dfe53e3a)

From the repository root, choose a fresh record label. This run used a local
copy of the ORFS extraction rules with the runner's required SHA-256.
The runner can also read the rules from its pinned ORFS image.

```sh
tools_dir="$(mktemp -d)"
uv venv "$tools_dir/venv"
uv pip install --python "$tools_dir/venv/bin/python" \
  'klayout-tools @ git+https://github.com/2AMLogic/klayout-tools@1b91a1d15f443eec46f0f42506c2b3ff4dcd9fcf'
export KLT="$tools_dir/venv/bin/klt" OPENROAD_THREADS=2 FLOW_TIMEOUT_S=1800
export STA_RCX_RULES="$tools_dir/rcx_patterns.rules"
curl -fsSL -o "$STA_RCX_RULES" \
  https://raw.githubusercontent.com/The-OpenROAD-Project/OpenROAD-flow-scripts/212c7863c3d53f70d26ed1d7169f9dee997a4cd4/flow/platforms/asap7/rcx_patterns.rules
export DEF_RECORD=layout/records/2026-12-28-rerun-asap7-n8
STA_SPEF=extracted PERIOD_NS=1.0 RECORD_DATE=replay-mapped-target layout/flow/sta-postroute.sh
```
