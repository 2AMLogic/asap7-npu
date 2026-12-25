#!/usr/bin/env python3
"""Regression tests for the macro placement layout/flow/make-request.py writes.

    python3 -I layout/flow/tests/test-make-request.py

Plain asserts, standard library only. Run by .github/workflows/flow-tests.yml.

What is pinned: every macro pin is on a routing track. The first route record
(layout/records/2026-12-07-asap7-n8) placed two of the four macros half an M3
track off the grid -- the site grid (0.054 um) and the M3 pitch (0.036 um) agree
only every third site -- and the router reported all 246 pin terms of those two
macros as off the routing grid (DRT-0418). That is a floorplan-input defect, not
a router limit. The test reads the pins off the committed macro LEF and the
tracks off the request, so a new pin or track pitch is covered without an edit
here.

No tool, PDK or batch-fleet job is involved: the inputs are the committed n8
synthesis record and macro LEF. ASAP7 is a predictive PDK and this block is
never fabricated.

Also pinned, because each is a choice a reader would otherwise undo:

1. The PDN is `request.power.preset`, klt's transcription of the ORFS asap7
   recipe, and not hand-written `straps` (the two are mutually exclusive in
   klt). The straps this file used to write out put M5 and M6 at 0.56 um and
   0.96 um pitch, which left too little of either layer for signals: three
   n8 runs did not finish the route (layout/records/2026-12-07-*). With the
   preset the route converges (layout/records/2026-12-08-asap7-n8).
2. `pdk.sweep_corners` is `[]`: klt 0.9.0, the batch image's, crashes in its
   post-route corner sweep (klayout-tools#6934). It is not left unset.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FLOW = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(FLOW))
MAKE_REQUEST = os.path.join(FLOW, "make-request.py")
SYNTH_RECORD = "rtl/synth/records/2026-10-27-asap7-n8"
MACRO_LEF = "layout/macros/npu_sram_bank.lef"
HALO = 2.0
VERTICAL = {"M1", "M3", "M5", "M7", "M9"}

failures = []


def check(name, cond, detail=""):
    print(f"{'ok  ' if cond else 'FAIL'} {name}" + (f" -- {detail}" if detail else ""))
    if not cond:
        failures.append(name)


def on_grid(value, offset, pitch):
    return abs(((value - offset) % pitch)) < 1e-6 or abs(((value - offset) % pitch) - pitch) < 1e-6


def make_request(renames, script=MAKE_REQUEST):
    """The request make-request.py writes for the n8 record and four macros."""
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "request.json")
        p = subprocess.run([sys.executable, "-I", script, SYNTH_RECORD, MACRO_LEF, renames, out],
                           cwd=REPO, capture_output=True, text=True, timeout=120)
        if p.returncode != 0:
            raise RuntimeError(p.stderr)
        return json.load(open(out))


with tempfile.TemporaryDirectory() as d:
    renames = os.path.join(d, "renames.json")
    json.dump([{"module": "npu_sram_bank", "from": f"\\g_bank[{i}].u_bank", "to": f"g_bank_{i}_u_bank"}
               for i in range(4)], open(renames, "w"))
    req = make_request(renames)

lef = open(os.path.join(REPO, MACRO_LEF), encoding="utf-8").read()
size = re.search(r"SIZE\s+([\d.]+)\s+BY\s+([\d.]+)", lef)
mw, mh = float(size.group(1)), float(size.group(2))
tracks = {t["layer"]: t for t in req["floorplan"]["tracks"]}
core = req["floorplan"]["core_area_um"]

pins = []  # (pin name, layer, centre x, centre y) relative to the macro origin
for m in re.finditer(r"^\s*PIN\s+(\S+)\s*$", lef, re.M):
    body = lef[m.end():lef.index("\n  END " + m.group(1), m.end())]
    layer = None
    for tok in re.findall(r"LAYER\s+(\S+)\s*;|RECT\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*;", body):
        if tok[0]:
            layer = tok[0]
        else:
            pins.append((m.group(1), layer, (float(tok[1]) + float(tok[3])) / 2, (float(tok[2]) + float(tok[4])) / 2))
check("the macro LEF has pins to place", len(pins) > 0, f"{len(pins)} pin rectangles")
check("every pin layer has an explicit track", {p[1] for p in pins} <= set(tracks),
      str({p[1] for p in pins} - set(tracks)))

macros = req["macros"]
power = req["power"]
check("the PDN is klt's asap7 preset, with no hand-written straps beside it",
      power.get("preset") == "asap7sc7p5t" and "straps" not in power, power)
check("the post-route corner sweep is explicitly off", req["pdk"].get("sweep_corners") == [],
      req["pdk"])
check("all four macro instances are placed", len(macros) == 4, [m["instance"] for m in macros])
off_grid = []
for m in macros:
    x, y = m["x_um"], m["y_um"]
    halo = m["halo"]
    check(f"{m['instance']} is on the placement grid (site and row)",
          on_grid(x, 0.0, 0.054) and on_grid(y, 0.0, 0.27), f"x={x} y={y}")
    check(f"{m['instance']} and its halo lie inside the core",
          core[0] <= x - halo and x + mw + halo <= core[2] and core[1] <= y - halo and y + mh + halo <= core[3],
          f"x={x} y={y} core={core}")
    for name, layer, px, py in pins:
        t = tracks[layer]
        if layer in VERTICAL:
            ok = on_grid(x + px, t["x_offset_um"], t["x_pitch_um"])
        else:
            ok = on_grid(y + py, t["y_offset_um"], t["y_pitch_um"])
        if not ok:
            off_grid.append((m["instance"], name, layer))
    check(f"every pin of {m['instance']} is on a routing track",
          not any(o[0] == m["instance"] for o in off_grid),
          f"{sum(o[0] == m['instance'] for o in off_grid)} off-grid pin(s), first {next((o for o in off_grid if o[0] == m['instance']), None)}")

for a in macros:
    for b in macros:
        if a is b:
            continue
        apart = (b["x_um"] >= a["x_um"] + mw + 2 * HALO - 1e-6 or a["x_um"] >= b["x_um"] + mw + 2 * HALO - 1e-6
                 or b["y_um"] >= a["y_um"] + mh + 2 * HALO - 1e-6 or a["y_um"] >= b["y_um"] + mh + 2 * HALO - 1e-6)
        if a["instance"] < b["instance"]:
            check(f"the halos of {a['instance']} and {b['instance']} do not overlap", apart,
                  f"a=({a['x_um']}, {a['y_um']}) b=({b['x_um']}, {b['y_um']})")

print()
if failures:
    sys.exit(f"test-make-request: {len(failures)} check(s) failed: {failures}")
print(f"test-make-request: all checks passed ({len(pins)} pin rectangles x {len(macros)} macros)")
