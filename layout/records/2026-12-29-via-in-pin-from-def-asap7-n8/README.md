# 2026-12-29 via-in-pin route, DEF-to-GDS with the via-pad trim, `ARRAY_N = 8`: finished

Append-only record. A tool result against a predictive model, not a measurement.

**Outcome: `finished`. Recommendation: keep the setting** (#170) for the next
stream. With the router's via-in-pin range at M1-M2, `tip_check` goes from
8,904 hits to 21 and the V1 landings short of M1 enclosure from 6,594 to 0, at
the cost of 4,434 more M4 grid targets left and a slower route. This record
does not adopt it as the flow default and does not replace the attested stream.

This is the replay (`flow/merge-def.sh`) of
`../2026-12-29-via-in-pin-bfd518-asap7-n8`, made and graded the same way as the
current stream, `../2026-12-29-nosampler-from-def-asap7-n8`.

| | this record | `2026-12-29-nosampler-from-def` |
|---|---|---|
| Routed DEF (committed sha256) | `b321202e...` | `f0ace984...` |
| Route klt / replay klt | `bfd518a9` / `6d58cf55ed89ca5180fa3491c66f56496bca5339` | same / same |
| OpenROAD (route) | `26Q4-1310-g98c6045c72` | same |
| Request | the current route's plus `route_pin_access`, `via_pad_max_placements: 1000000` | the current route's plus `via_pad_max_placements: 1000000` |
| Replay wall time | 882.65 s | 1,759.79 s |
| Replay peak memory (KiB) | 2,896,232 | 3,455,408 |
| `via_pad_trim` pass time | 205.3 s | 1,115.5 s |
| Source / job | `c69e094d`, `rs-20261229T180743Z-c69e094d-s00` | `9f4e484` |

**Not confounded.** Both sides use the same klt for the route and for the
replay. The control `../2026-12-29-via-control-bfd518-asap7-n8`, routed on the
same image as the new route without the key, reproduces the current DEF and
post-route netlist byte for byte. The differences below come from the key.

## `tip_check`

Both report `violations`. No rule appears that was not already there. Router
fill accounts for 0 hits on both sides.

| Rule | Threshold | Current: total | on via pads | on router fill | Via-in-pin: total | on via pads | on router fill |
|---|---|---|---|---|---|---|---|
| `M1.S.2` | 25 nm | 1,409 | 376 | 0 | 0 | 0 | 0 |
| `M1.S.4` | 31 nm | 7,487 | 7,487 | 0 | 0 | 0 | 0 |
| `M1.S.5` | 31 nm | 6 | 4 | 0 | **18** | **18** | 0 |
| `M3.S.2` | 25 nm | 2 | 2 | 0 | **3** | **3** | 0 |
| **Total** | | **8,904** | **7,869** | 0 | **21** | **21** | 0 |

`M1.S.5` and `M3.S.2` are slightly worse.

## `via_pad_trim`

| Field | Current | Via-in-pin |
|---|---|---|
| `status` | `trimmed` | `trimmed` |
| `cells_touched` | 3 | 3 |
| `pads_trimmed` / `pads_shrunk` / `pads_left` | 6 / 0 / 5 | 6 / 0 / 5 |
| `m1_v1_enclosures_repaired` | 202,701 | 0 |
| `m1_v1_enclosures_remaining` | 6,594 | **0** |
| `m1_landing_pairs_extended` | 512 | 0 |
| `m1_landing_pad_wire_pairs_extended` | 1,215 | 0 |
| `m1_landing_wire_tips_retracted` | 0 | 0 |

The pass found no V1 landing to extend. Both routes place the same V1 via
master, `VIA12`. These counts are the pass's own; they were not checked
independently.

## Other passes and the router

| | Current | Via-in-pin |
|---|---|---|
| `m4_grid_repair` targets | 45,333 | 49,756 |
| repaired / patches | 556 / 1,112 | 545 / 1,090 |
| **left** | 44,777 | **49,211** |
| `power_stack_repair` patches | 14,690 | 14,690 |
| `min_area_repair` | `clean` | `clean` |
| Router's final violation count | 0 | 0 |
| Route iterations | 5 | 13 |
| Route wall time (s) | 1,645.83 | 2,277.52 |
| Wirelength (um) / vias | 298,855 / 741,673 | 299,992 / 742,985 |

## Predicted timing

Extracted parasitics (OpenRCX), 2.0 ns, both sides run alike:
`../2026-12-29-via-in-pin-sta-postroute-asap7-n8` against
`../2026-12-29-via-current-sta-postroute-asap7-n8`. The numbers are in the
former's README.

## Limits

- One finished run of each; no repeat of the via-in-pin route.
- `tip_check` covers the tip rules only. The packaged deck (#24) and LVS
  (#25) were not run on this stream.
- The netlist has the undriven nets of #172, on both sides.
- The pin-name check (`flow/tests/test-record-pin-text.py`) passes on this GDS.
