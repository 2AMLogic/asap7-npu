#!/usr/bin/env python3
"""make-request.py SYNTH_RECORD MACRO_LEF RENAMES OUT [options] -- write the klt place-and-route request.

Options, each adding one key; with neither the request is the default one:
  --via-in-pin BOTTOM:TOP        route_pin_access via_in_pin_bottom_layer and
                                 via_in_pin_top_layer (klayout-tools#10349)
  --via-pad-max-placements N     via_pad_max_placements (klayout-tools#11779)

The array size enters only through the synthesis record it is given: the netlist
area (record's envelope.json `area_um2`, black boxes excluded) and the macro
instances (RENAMES, from prep-netlist.py). The record also supplies the library
masters to keep out of the block: its synth-request.json `constraints.dont_use`
becomes `library.dont_use`, so place-and-route excludes what technology mapping
excluded. Everything else is a fixed flow input.

Floorplan rule: core area = std-cell area / STD_UTIL + the macro slots (macro
footprint plus HALO on each side); the core is a square of whole rows, the die
is that square plus 2 * MARGIN on each axis, and the core origin (CORE_X,
CORE_Y) is the one that puts the PDN preset's straps on the DRC deck's grid.
Macros are packed left to right, wrapping, in a band centred vertically in the
core to the macro grid. These are flow inputs, not results.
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


parser = argparse.ArgumentParser()
for name in ("record", "lef", "renames", "out"):
    parser.add_argument(name, type=Path)
parser.add_argument("--via-in-pin", type=layer_range)
parser.add_argument("--via-pad-max-placements", type=positive)
args = parser.parse_args()
record, lef, renames, out = args.record, args.lef, args.renames, args.out

STD_UTIL = 0.47          # std-cell area / (core area - macro slots)
HALO = 2.0               # um, keep-out on each side of a macro
ROW = 0.27               # um, one ASAP7 7.5-track row
SITE = 0.054             # um, one placement site
MARGIN = 8 * ROW         # mean die margin: the die is the core side plus 2 * MARGIN
# The core origin, on the site grid in x and the row grid in y. pdngen measures
# the PDN preset's strap offsets from it, and the adopted DRC deck checks M5
# edges against a 24 nm grid and M6 edges against a 32 nm grid (M5.AUX.1,
# M6.AUX.1). klt's asap7sc7p5t preset puts the first M5 edge at core x + 204 nm
# and the first M6 edge at core y + 200 nm (offsets 0.312 and 0.344 um, widths
# 0.216 and 0.288 um; its pitches and strap-pair steps are multiples of the
# grid), so the core x must be 12 mod 24 nm and the core y 24 mod 32 nm: a
# whole number of sites that is 2 mod 4, and of rows that is 4 mod 16. At
# (2.16, 2.16) um, the origin of every route before 2027-01-01, all 109 M5 and
# 58 M6 stripes of layout/records/2026-12-28-rerun-asap7-n8 had off-grid edges
# (issue #190). An even number of sites and of rows keeps the cells on the
# M1-M3 tracks as before. tests/test-make-request.py pins the arithmetic.
CORE_X = 42 * SITE       # um, 2.268
CORE_Y = 4 * ROW         # um, 1.08
CLOCK_PERIOD_NS = 2.0    # the 500 MHz fallback target; a flow input, not a claim
# The clock_tree_synthesis buffer. Every route before 2027-01-02 used BUFx4,
# which is one of the ten masters of the pinned library that carry the
# SDT.ACTIVE.AUX.2 geometry (spec/decisions/0008); klt rejects an exclusion
# list that covers the CTS buffer. BUFx5 is the next drive strength up and has
# no such edge (layout/studies/sdt-aux2-cell-counts.py lists the ten).
CTS_BUFFER = "BUFx5_ASAP7_75t_R"
# The post-route corner sweep: every Liberty corner the PDK root has, by its
# klt-pdk.json name -- RVT_TT from make-pdk-root.sh, RVT_SS and RVT_FF from
# sta-add-corners.sh, which run.sh calls. FF is provisional (the SIMPLE_RVT_FF
# header anomaly, spec/npu.md PVT corners). The route itself is at RVT_TT.
SWEEP_CORNERS = ("RVT_SS", "RVT_TT", "RVT_FF")
# um: explicit tracks, because the tech LEF's M2 OFFSET -0.27 aborts a bare
# make_tracks. M4-M7 are on the adopted DRC deck's grid: its M4-M7 AUX.1 and
# AUX.2 rules want a minimum-width wire centred at 12 mod 48 nm on M4 and M5
# and at 16 mod 64 nm on M6 and M7, which are the offsets klt documents for
# this library (docs/cli/place-and-route.md, "Explicit tracks") and ORFS's
# make_tracks uses. Until 2027-01-01 they were 0.003 on M4 and 0 on M5-M7,
# which put every minimum-width wire of those layers off that grid (#179, #190).
TRACK = {
    "M1": (0.0, 0.036, 0.0, 0.036), "M2": (0.0, 0.036, 0.0, 0.036), "M3": (0.0, 0.036, 0.0, 0.036),
    "M4": (0.012, 0.048, 0.012, 0.048), "M5": (0.012, 0.048, 0.012, 0.048),
    "M6": (0.016, 0.064, 0.016, 0.064), "M7": (0.016, 0.064, 0.016, 0.064),
}


def lcm_um(*pitches):
    out = 1
    for p in pitches:
        out = math.lcm(out, round(p * 1000))
    return out / 1000


# A macro origin repeats on a grid that the site (or the row) and the track
# pitches of the macro's pin layers all divide. Its pins are vertical stubs on
# M3 and stripes on M5, each an integer number of that layer's pitches from the
# origin in x (gen-macro-lef.py), so a pin is on a track when the origin is at
# the layer's track offset modulo its pitch. MACRO_PHASE_X is the one such x
# within GRID_X that is also a whole number of sites from the core origin. On
# the site grid alone a macro lands half an M3 track off and the router reports
# each of its pins as off the routing grid (DRT-0418): record
# 2026-12-07-asap7-n8. With M5 at offset 0.012 a multiple of GRID_X is no
# longer on an M5 track, which is why the phase is computed and not assumed 0.
PIN_LAYERS = ("M3", "M5")
GRID_X = lcm_um(SITE, *(TRACK[layer][1] for layer in PIN_LAYERS))
GRID_Y = lcm_um(ROW, *(TRACK[layer][3] for layer in PIN_LAYERS))
nm = lambda um: round(um * 1000)
phases = [p for p in range(nm(GRID_X))
          if (p - nm(CORE_X)) % nm(SITE) == 0
          and all((p - nm(TRACK[layer][0])) % nm(TRACK[layer][1]) == 0 for layer in PIN_LAYERS)]
if len(phases) != 1:
    sys.exit(f"make-request: no macro x puts the {'/'.join(PIN_LAYERS)} pins on tracks on the site grid "
             f"from core x {CORE_X} um")
MACRO_PHASE_X = phases[0] / 1000

env = json.loads((record / "envelope.json").read_text())
std_area = env["area_um2"]
# Synthesis alone does not stop the resizer or CTS from inserting a master, and
# an exclusion here does not remove one the netlist already has, so the list
# has one home, the synthesis record's request, and both tools read it.
dont_use = (json.loads((record / "synth-request.json").read_text()).get("constraints") or {}).get("dont_use") or []
if (not isinstance(dont_use, list) or not all(isinstance(c, str) and c for c in dont_use)
        or len(set(dont_use)) != len(dont_use)):
    sys.exit(f"make-request: {record}/synth-request.json constraints.dont_use must be a list of distinct cell names")
if CTS_BUFFER in dont_use:
    sys.exit(f"make-request: the CTS buffer {CTS_BUFFER} is in the synthesis record's dont_use list")
size = re.search(r"SIZE\s+([\d.]+)\s+BY\s+([\d.]+)", lef.read_text())
mw, mh = float(size.group(1)), float(size.group(2))
macros = json.loads(renames.read_text())
n = len(macros)
slot_w, slot_h = mw + 2 * HALO, mh + 2 * HALO
# x0, y0: the first macro's origin from the core origin, at least HALO in.
first_x = nm(MACRO_PHASE_X) + math.ceil((nm(CORE_X + HALO) - nm(MACRO_PHASE_X)) / nm(GRID_X)) * nm(GRID_X)
x0, y0 = (first_x - nm(CORE_X)) / 1000, math.ceil(HALO / GRID_Y) * GRID_Y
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
core = [r3(CORE_X), r3(CORE_Y), r3(CORE_X + side), r3(CORE_Y + side)]
if not (0 < CORE_X < 2 * MARGIN and 0 < CORE_Y < 2 * MARGIN):
    sys.exit(f"make-request: core origin ({CORE_X}, {CORE_Y}) um leaves no die margin")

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
        "x_um": r3(CORE_X + x0 + c * step_w),
        "y_um": r3(CORE_Y + band_y + y0 + r * step_h),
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
    "output_dbu_um": 0.00025,  # grid required by the ASAP7 FinFET extraction deck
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
        "cts_buffer": CTS_BUFFER,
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
if dont_use:
    req["library"]["dont_use"] = dont_use
if args.via_in_pin:
    bottom, top = args.via_in_pin
    req["route_pin_access"] = {"via_in_pin_bottom_layer": bottom, "via_in_pin_top_layer": top}
if args.via_pad_max_placements:
    req["via_pad_max_placements"] = args.via_pad_max_placements
out.write_text(json.dumps(req, indent=2) + "\n")
print(f"core {side:.2f} um square, die {die[2]} um, {n} macros in {rows_needed} row(s)")
