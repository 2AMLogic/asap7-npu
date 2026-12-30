# 8 × 8 route-input preflight, December 30

The batch pin's open-input check passed on the output of `prep-netlist.sh`.
OpenROAD completed the requested floorplan and bound the four SRAM instances.
The [floorplan result](floorplan-result.json) lists the klt report's status,
stage, engines, input digest and macro bindings.

## Connectivity under `npu_top`

| Netlist | SHA-256 | Open input pins | Undriven nets | Unchecked cell types |
|---|---|---:|---:|---:|
| October 27 synthesis | `ec783d565f0c770890e83c698d34d9edf00ee472269ad954fd5380cf7724330c` | 0 | 12 | 0 |
| Archived route input | `511b5cdfa01450794e9e565c2d3205cbe8ffdae5bf1ac1680fb2c03cda65037b` | 0 | 14 | 0 |
| Old prep, reproduced locally | `6fc47af9ec2fcbba3214f8de953839ae8efd305c9afc71a7a8914b46b0afb14d` | 0 | 14 | 0 |
| Repaired route input | `750e53a93c35d81ee3c49812f1eb6960044a4f559a6291cf2d58fcea96d911d0` | 0 | 0 | 0 |
| December 8 post-route | `a7ed2b69b8acb5197361731cad4d5522187c1921c87dc43aa925f943a2711d5e` | 0 | 0 | 0 |
| December 28 post-route | `b1dc65aea27425188f53de706cb6538f8928efe2a93bc2f21d617c76a30840d9` | 0 | 0 | 0 |

All scans used klt `0.10.16.dev6+g6d58cf55ed89` and the same pin directions
from 212 RVT LEF masters (ASAP7 cells commit `f970bd3c`, LEF SHA-256
`43b68456f51949b5aeb7295b7ab8444e8c36d25c600e9bc6c3ee9d9aeb13ca0b`)
and the committed SRAM LEF
(`e976057143f5c2c20b5b4f7d4262e42b2e1d057d2be9b420cd0432b1f36384cc`).
Both local preparations used Yosys `0.67+post` (`b8e7da6f40`). The old
output differs from the archived Yosys `0.68+` (`a5af9d690`) output only
in the generated version comment.

## Where the 14 reported bits go

Yosys `write_json` resolves continuous assignments to bit IDs. In each module
of the archived input, intersecting the IDs below with every cell input and
module output gives zero consumers. The table includes all aliases of each
reported bit, including the higher bits of the same bus.

| Module and reported bits | Aliases and source value |
|---|---|
| `npu_requant`, bit 31 of `_14465_`, `_14469_`, `_14473_`, `_14477_` | Each undriven bit is copied to bits 48:32 of its own bus. |
| `npu_requant`, bit 36 of `_14466_`, `_14470_`, `_14474_`, `_14478_` | Each undriven bit is copied to bits 48:37 of its own bus. Bit 0 in the same assignments has a separate driver. |
| `npu_requant`, bit 47 of `p_q[0]` through `p_q[3]` | Each undriven bit is copied to bits 49:48 of its own bus. All twelve requantizer sign extensions are already present at synthesis. |
| Parameterized `npu_host`, `a_lo[13]` | Synthesis zero-extends `a_lo`, `b_lo`, `o_lo` and `off14`. The archived input copies the floating bit to `b_lo[13]`, `o_lo[13]` and `off14[13:12]`. |
| `npu_top`, `j[0]` | Synthesis assigns `j = 32'd4`. The archived input copies bit 0 to bits 31:3 and 1. Bit 2, the original one, also has zero consumers. |

The old cleanup removed tie cells whose only loads were unused named aliases
but kept reads of those aliases. Splitting internal buses at driver boundaries
lets cleanup discard unused slices even on a bus with live lower bits.
`hilomap` then maps the remaining constants. For example, the controller's
live `err_code[3]` output is driven by the `L` pin of `TIELOx1_ASAP7_75t_R`.

As a cross-check, the synthesis, archived and repaired netlists were each
read with the standard-cell Liberty and SRAM port definitions. Comparing
the seven hierarchical module definitions by instance and pin, resolving
aliases to their driving module inputs or cell outputs, gives identical
drivers for all 64,000 cell-input bits and 2,974 module-output bits. This
comparison counts each module definition once, treats the tie outputs as
their Liberty constants, and applies the four existing bank instance renames.
All 25,487 other cell instances match by name and type across the three files.

## Archived routes and item 2

The finished December 8 route and rerun and the December 28 repro and rerun
share the archived input above. The two December 29 `bfd518` via-in-pin and
control routes also used it and share the December 28 post-route netlist.
The [item 2 replay](../2026-12-29-nosampler-from-def-asap7-n8/run.json) used
the December 28 rerun's DEF and post-route netlist. All 14 findings terminate
in unused aliases before routing. This evidence supports retaining the
archived records and the item 2 stream. A fresh timing-closure route remains
tracked in [#81](https://github.com/2AMLogic/asap7-npu/issues/81).

## Reproduce

Run from the repository root with an absolute scratch `PDK_ROOT`, Yosys,
OpenROAD and the klt from `layout/flow/batch-requirements.txt`.

```sh
layout/flow/make-pdk-root.sh "$PDK_ROOT"
layout/flow/sta-add-corners.sh "$PDK_ROOT"
rec=rtl/synth/records/2026-10-27-asap7-n8
work=layout/flow/work
layout/flow/prep-netlist.sh "$rec/npu_top_synth.v" "$PDK_ROOT" "$work"
python3 -I layout/flow/make-request.py "$rec" layout/macros/npu_sram_bank.lef \
    "$work/renames.json" "$work/request.json"
jq '.target_stage = "floorplan"' "$work/request.json" > "$work/floorplan.json"
klt place-and-route "$work/floorplan.json" --pdk asap7 --pdk-root "$PDK_ROOT" --threads 2 --format json
```

To inspect all three scanner counts, run this with the pinned klt's Python.
Pass any of the archived netlists in place of the prepared one.

```sh
python - "$PDK_ROOT" "$work/npu_top_pnr.v" <<'PY'
import sys
from pathlib import Path
from klayout_tools.netlist_connectivity_scan import lef_pin_directions, scan_open_inputs

cell = Path(sys.argv[1]) / "asap7/asap7sc7p5t_28/views/asap7sc7p5t_28_R.lef"
pins = lef_pin_directions(str(cell))
pins.update(lef_pin_directions("layout/macros/npu_sram_bank.lef"))
result = scan_open_inputs(Path(sys.argv[2]).read_text(), pin_directions=pins, top="npu_top")
print({key: len(findings) for key, findings in result.items()})
PY
```
