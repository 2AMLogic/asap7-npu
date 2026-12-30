#!/usr/bin/env python3
"""make-request.py SYNTH_RECORD MACRO_LEF RENAMES OUT [options] -- write the klt place-and-route request.

Options, each adding one key; with none the request is the default one:
  --via-in-pin BOTTOM:TOP        route_pin_access via_in_pin_bottom_layer and
                                 via_in_pin_top_layer (klayout-tools#10349)
  --via-pad-max-placements N     via_pad_max_placements (klayout-tools#11779)
  --repair-corner NAME           pdk.corner: the one Liberty corner place, CTS and
                                 route see, so timing repair targets it (default
                                 RVT_TT; one of SWEEP_CORNERS)
  --setup-margin-ns X            constraints.setup_margin_ns (klayout-tools#8464)
  --hold-margin-ns X             constraints.hold_margin_ns

The array size enters only through the synthesis record it is given: the netlist
area (record's envelope.json `area_um2`, black boxes excluded) and the macro
instances (RENAMES, from prep-netlist.py). Everything else is a fixed flow input.

Floorplan rule: core area = std-cell area / STD_UTIL + the macro slots (macro
footprint plus HALO on each side); the core is a square of whole rows, the die
adds a margin of whole rows. Macros are packed left to right, wrapping, in a band
centred vertically in the core to the macro grid. These are flow inputs, not
results.
"""
import argparse
import json
import math
import re
import sys
from pathlib import Path

def layer_range(text):
    bottom, sep, top = text.partition(":")
    if not (bottom and sep and top) or ":" in top:
        raise argparse.ArgumentTypeError(f"want BOTTOM:TOP, got {text!r}")
    return bottom, top


def positive(text):
    if not re.fullmatch(r"[1-9][0-9]*", text):
        raise argparse.ArgumentTypeError(f"want a positive integer, got {text!r}")
    return int(text)


def margin(text):
    value = float(text)
    if not (math.isfinite(value) and value >= 0):
        raise argparse.ArgumentTypeError(f"want a finite number >= 0, got {text!r}")
    return value


parser = argparse.ArgumentParser()
for name in ("record", "lef", "renames", "out"):
    parser.add_argument(name, type=Path)
parser.add_argument("--via-in-pin", type=layer_range)
parser.add_argument("--via-pad-max-placements", type=positive)
parser.add_argument("--repair-corner", choices=("RVT_SS", "RVT_TT", "RVT_FF"))
parser.add_argument("--setup-margin-ns", type=margin)
parser.add_argument("--hold-margin-ns", type=margin)
args = parser.parse_args()
record, lef, renames, out = args.record, args.lef, args.renames, args.out

STD_UTIL = 0.47          # std-cell area / (core area - macro slots)
HALO = 2.0               # um, keep-out on each side of a macro
ROW = 0.27               # um, one ASAP7 7.5-track row
SITE = 0.054             # um, one placement site
MARGIN = 8 * ROW         # die margin around the core
CLOCK_PERIOD_NS = 2.0    # the 500 MHz fallback target; a flow input, not a claim
# The post-route corner sweep: every Liberty corner the PDK root has, by its
# klt-pdk.json name -- RVT_TT from make-pdk-root.sh, RVT_SS and RVT_FF from
# sta-add-corners.sh, which run.sh calls. FF is provisional (the SIMPLE_RVT_FF
# header anomaly, spec/npu.md PVT corners). The route itself is at RVT_TT.
SWEEP_CORNERS = ("RVT_SS", "RVT_TT", "RVT_FF")
TRACK = {  # um: explicit tracks, because the tech LEF's M2 OFFSET -0.27 aborts a bare make_tracks
    "M1": (0.0, 0.036, 0.0, 0.036), "M2": (0.0, 0.036, 0.0, 0.036), "M3": (0.0, 0.036, 0.0, 0.036),
    "M4": (0.003, 0.048, 0.003, 0.048), "M5": (0.0, 0.048, 0.0, 0.048),
    "M6": (0.0, 0.064, 0.0, 0.064), "M7": (0.0, 0.064, 0.0, 0.064),
}


def lcm_um(*pitches):
    out = 1
    for p in pitches:
        out = math.lcm(out, round(p * 1000))
    return out / 1000


# A macro origin is a multiple of a grid that the site (or the row) and the track
# pitches of the macro's pin layers both divide, so every pin, an integer number
# of pitches from the origin, is on a track. On the site grid alone a macro lands
# half an M3 track off and the router reports each of its pins as off the routing
# grid (DRT-0418): record 2026-12-07-asap7-n8.
GRID_X = lcm_um(SITE, TRACK["M3"][1], TRACK["M5"][1])
GRID_Y = lcm_um(ROW, TRACK["M3"][3], TRACK["M5"][3])

env = json.loads((record / "envelope.json").read_text())
std_area = env["area_um2"]
size = re.search(r"SIZE\s+([\d.]+)\s+BY\s+([\d.]+)", lef.read_text())
mw, mh = float(size.group(1)), float(size.group(2))
macros = json.loads(renames.read_text())
n = len(macros)
slot_w, slot_h = mw + 2 * HALO, mh + 2 * HALO
x0, y0 = math.ceil(HALO / GRID_X) * GRID_X, math.ceil(HALO / GRID_Y) * GRID_Y
step_w, step_h = (math.ceil((x0 + mw + HALO) / GRID_X) * GRID_X,
                  math.ceil((y0 + mh + HALO) / GRID_Y) * GRID_Y)

core_area = std_area / STD_UTIL + n * slot_w * slot_h
side = math.ceil(math.sqrt(core_area) / ROW) * ROW
while True:
    per_row = max(1, int(side // slot_w))
    rows_needed = math.ceil(n / per_row)
    if rows_needed * step_h <= side and x0 + (min(n, per_row) - 1) * step_w + mw + HALO <= side:
        break
    side += ROW
r3 = lambda v: round(v, 3)
die = [0, 0, r3(side + 2 * MARGIN), r3(side + 2 * MARGIN)]
core = [r3(MARGIN), r3(MARGIN), r3(MARGIN + side), r3(MARGIN + side)]

band_y = round((side - rows_needed * step_h) / 2 / GRID_Y) * GRID_Y
placed = []
for i, m in enumerate(macros):
    r, c = divmod(i, per_row)
    placed.append({
        "instance": "u_banks/" + m["to"],  # flattened path: instance of npu_banks u_banks
        "lef": "../../macros/" + lef.name,
        # One view per swept corner, and the RVT_TT one is also read by every
        # stage of the route. They are PLACEHOLDERS (gen-macro-lib.py): the
        # macro was never characterised, so no slack through it is a memory
        # timing result. Without them klt leaves the bank an untimed black box.
        "lib": {c: f"../../macros/{lef.stem}_{c.rsplit('_', 1)[1].lower()}.lib" for c in SWEEP_CORNERS},
        "x_um": r3(MARGIN + x0 + c * step_w),
        "y_um": r3(MARGIN + band_y + y0 + r * step_h),
        "orientation": "R0",
        "halo": HALO,
    })

tracks = [
    {"layer": layer, "x_offset_um": xo, "x_pitch_um": xp, "y_offset_um": yo, "y_pitch_um": yp}
    for layer, (xo, xp, yo, yp) in TRACK.items()
]
req = {
    "schema": "klt.place_and_route.request/1",
    "engine": "openroad",
    "netlist": "npu_top_pnr.v",
    "hdl_toplevel": "npu_top",
    "pdk": {"cell_library": "asap7sc7p5t_28", "corner": "RVT_TT", "sweep_corners": list(SWEEP_CORNERS)},
    "floorplan": {"method": "explicit", "die_area_um": die, "core_area_um": core,
                  "site": "asap7sc7p5t", "tracks": tracks},
    "io": {"layer_h": "M4", "layer_v": "M5"},
    "macros": placed,
    "power": {
        "power_net": "VDD", "ground_net": "VSS",
        # klt's transcription of ORFS's asap7 PDN: M5 and M6 straps about
        # 5.4 um apart, with the via stacks between the layers. The straps
        # written out here before (M5 every 0.56 um, M6 every 0.96 um) left
        # those layers one 0.248 um and one 0.288 um gap per pitch for
        # signals, and none of the three 2026-12-07 records finished the
        # route. With the preset it converges in a few iterations (the
        # 2026-12-08 records).
        "preset": "asap7sc7p5t",
    },
    "library": {
        "cts_buffer": "BUFx4_ASAP7_75t_R",
        "power_pins": [{"net_role": "power", "pattern": "VDD", "primary": True},
                       {"net_role": "ground", "pattern": "VSS", "primary": True}],
        # placeholders, not extracted values: the tech LEF carries no RC. Predicted-timing only.
        "wire_rc": {"resistance_ohm_per_um": 0.0242, "capacitance_pf_per_um": 0.00016579},
        "route_layers": {"low": "M2", "high": "M7"},
        "antenna_diode": None,
        "tapcell": {"master": "TAPCELL_ASAP7_75t_R", "endcap": "TAPCELL_ASAP7_75t_R", "distance_um": 25},
        "filler": ["FILLERxp5_ASAP7_75t_R"],
    },
    "constraints": {"clock_port": "clk", "clock_period_ns": CLOCK_PERIOD_NS,
                    "input_delay_ns": 0, "output_delay_ns": 0},
    "seed": 1,
    "target_stage": "route",
    "portable_paths": True,
}
if args.via_in_pin:
    bottom, top = args.via_in_pin
    req["route_pin_access"] = {"via_in_pin_bottom_layer": bottom, "via_in_pin_top_layer": top}
if args.via_pad_max_placements:
    req["via_pad_max_placements"] = args.via_pad_max_placements
if args.repair_corner:
    req["pdk"]["corner"] = args.repair_corner
if args.setup_margin_ns is not None:
    req["constraints"]["setup_margin_ns"] = args.setup_margin_ns
if args.hold_margin_ns is not None:
    req["constraints"]["hold_margin_ns"] = args.hold_margin_ns
out.write_text(json.dumps(req, indent=2) + "\n")
print(f"core {side:.2f} um square, die {die[2]} um, {n} macros in {rows_needed} row(s)")
