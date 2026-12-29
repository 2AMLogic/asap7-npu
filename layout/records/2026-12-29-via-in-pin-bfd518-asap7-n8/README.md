# 2026-12-29 8 x 8 route with router via-in-pin (M1-M2): finished

Append-only record. A tool result against a predictive model, not a measurement.

**Outcome: `finished`.** `request.json` differs from
`../2026-12-28-rerun-asap7-n8/request.json` by one key:

```json
"route_pin_access": {"via_in_pin_bottom_layer": "M1", "via_in_pin_top_layer": "M2"}
```

| | this route | current route (`2026-12-28-rerun`) | control (`2026-12-29-via-control-bfd518`) |
|---|---|---|---|
| klt | `bfd518a9` | `bfd518a9` | `bfd518a9` |
| OpenROAD | `26Q4-1310-g98c6045c72` | same | same |
| Wall time | 2,277.52 s | 1,645.83 s | 1,667.9 s |
| Peak memory (KiB) | 10,410,616 | 10,645,844 | 10,485,200 |
| Router violations by iteration | 47,133, 10,919, 10,039, 2,029, 668, 320, 178, 105, 50, 16, 9, 9, **0** (13) | 33,296, 5,180, 4,170, 114, **0** (5) | as current |
| Wirelength (um) | 299,992 | 298,855 | 298,855 |
| Vias | 742,985 | 741,673 | 741,673 |

The source commit is `7f9331a9`: the flow of this change with
`flow/batch-requirements.txt` held at `bfd518a9` for these two runs (the next
commit reverts it). `bfd518a9` is the current route's klt and carries
`route_pin_access`; the later pin refuses the netlist
(`../2026-12-29-via-in-pin-asap7-n8`, #172). This route therefore reads a netlist
with 14 undriven nets, as the current route did.

`via_pad_trim` is `skipped` here (783,385 placements over the default cap).
It is run by replaying this DEF:
`../2026-12-29-via-in-pin-from-def-asap7-n8`, which holds the comparison and
the recommendation. `report.json` `m4_grid_repair`: 545 of 49,756 targets
repaired, 49,211 left.

The in-route predicted timing equals the current route's at all three
corners. It uses estimate-only parasitics and the post-route netlist is byte
for byte the same, so it does not see the routed wires; the comparison that
does is `../2026-12-29-via-in-pin-sta-postroute-asap7-n8`.
