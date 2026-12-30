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
2. `pdk.sweep_corners` names the corners to sweep, every name is one the PDK
   root's `klt-pdk.json` has, and every macro instance has a Liberty view for
   each. klt refuses a `lib` map that misses a swept corner, but accepts a
   macro with no `lib` at all and leaves it untimed. The descriptor here is
   built by the real sta-add-corners.sh over empty stand-in Liberty archives,
   on the RVT_TT group rtl/synth/make-pdk-root.sh writes. Negative controls
   show the check fails on a missing view and on an unknown corner name.
"""
import copy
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


def make_request(renames, *options, script=MAKE_REQUEST):
    """The request make-request.py writes for the n8 record and four macros."""
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "request.json")
        p = subprocess.run([sys.executable, "-I", script, SYNTH_RECORD, MACRO_LEF, renames, out, *options],
                           cwd=REPO, capture_output=True, text=True, timeout=120)
        if p.returncode != 0:
            raise RuntimeError(p.stderr)
        return json.load(open(out))


def descriptor_corners():
    """The corner names in the klt-pdk.json the flow builds. No PDK: the TT name
    is read off the script that writes the descriptor, and sta-add-corners.sh
    runs for real with a stub `uvx` that "extracts" a cell-less Liberty file."""
    synth_root = open(os.path.join(REPO, "rtl/synth/make-pdk-root.sh"), encoding="utf-8").read()
    base = re.findall(r'"liberty": \{"asap7sc7p5t_28": \{"(\w+)": libs\}\}', synth_root)
    assert len(base) == 1, "rtl/synth/make-pdk-root.sh no longer writes one corner group this test can read"
    with tempfile.TemporaryDirectory() as d:
        root = os.path.join(d, "root")
        nldm = os.path.join(root + ".src", "cells", "LIB", "NLDM")
        os.makedirs(nldm)
        os.makedirs(os.path.join(root, "asap7", "asap7sc7p5t_28", "lib"))
        for corner in ("SS", "FF"):
            for group in ("AO", "SIMPLE"):
                open(os.path.join(nldm, f"asap7sc7p5t_{group}_RVT_{corner}_x.lib.7z"), "w").close()
        descriptor = os.path.join(root, "asap7", "klt-pdk.json")
        with open(descriptor, "w") as f:
            json.dump({"liberty": {"asap7sc7p5t_28": {base[0]: []}}}, f)
        uvx = os.path.join(d, "bin", "uvx")
        os.makedirs(os.path.dirname(uvx))
        with open(uvx, "w") as f:
            f.write('#!/bin/bash\nz="${@: -2:1}"; printf \'library (x) {\\n  cell (A) {}\\n}\\n\' '
                    '>"${@: -1}/$(basename "$z" .7z)"\n')
        os.chmod(uvx, 0o755)
        subprocess.run(["bash", os.path.join(FLOW, "sta-add-corners.sh"), root], check=True, capture_output=True,
                       env={**os.environ, "PATH": os.path.dirname(uvx) + os.pathsep + os.environ["PATH"]},
                       timeout=120)
        return set(json.load(open(descriptor))["liberty"]["asap7sc7p5t_28"])


def sweep_problems(req, corners):
    """What is wrong with the request's corner sweep, against the descriptor's
    corner names. Empty when the sweep is sound."""
    swept = req["pdk"].get("sweep_corners")
    if not swept:
        return ["no corner is swept"]
    problems = [f"corner {c} is not in the descriptor"
                for c in [req["pdk"]["corner"], *swept] if c not in corners]
    for m in req["macros"]:
        for c in swept:
            view = m.get("lib", {}).get(c)
            # relative to the request, which run.sh writes to layout/flow/work/
            path = view and os.path.normpath(os.path.join(FLOW, "work", view))
            if not path or not os.path.isfile(path):
                problems.append(f"{m['instance']} has no view at {c}")
            elif not path.endswith(f"_{c.rsplit('_', 1)[1].lower()}.lib"):
                problems.append(f"{m['instance']} reads another corner's view at {c}: {view}")
    return problems


with tempfile.TemporaryDirectory() as d:
    renames = os.path.join(d, "renames.json")
    json.dump([{"module": "npu_sram_bank", "from": f"\\g_bank[{i}].u_bank", "to": f"g_bank_{i}_u_bank"}
               for i in range(4)], open(renames, "w"))
    req = make_request(renames)
    opted = make_request(renames, "--via-in-pin", "M1:M2", "--via-pad-max-placements", "1000000")
    pin_only = make_request(renames, "--via-in-pin", "M1:M2")
    repair = make_request(renames, "--repair-corner", "RVT_SS", "--setup-margin-ns", "0.4",
                          "--hold-margin-ns", "0")
    refused = []
    for bad in (["--via-in-pin", "M1"], ["--via-in-pin", ":M2"], ["--via-pad-max-placements", "0"],
                ["--repair-corner", "RVT_XX"], ["--setup-margin-ns", "-1"], ["--hold-margin-ns", "nan"]):
        try:
            make_request(renames, *bad)
        except RuntimeError:
            refused.append(bad)

field = {"via_in_pin_bottom_layer": "M1", "via_in_pin_top_layer": "M2"}
check("the default request has neither opt-in key",
      "route_pin_access" not in req and "via_pad_max_placements" not in req)
check("--via-in-pin adds only route_pin_access", pin_only == {**req, "route_pin_access": field})
check("both options add only their two keys",
      opted == {**req, "route_pin_access": field, "via_pad_max_placements": 1000000})
check("malformed option values are refused", len(refused) == 6, refused)
check("the repair options change only pdk.corner and the two margins",
      repair == {**req, "pdk": {**req["pdk"], "corner": "RVT_SS"},
                 "constraints": {**req["constraints"], "setup_margin_ns": 0.4, "hold_margin_ns": 0.0}})
# The default is the request the current route was run with.
with open(os.path.join(REPO, "layout/records/2026-12-28-rerun-asap7-n8/request.json"), encoding="utf-8") as f:
    check("the default request is the December 28 route's", req == json.load(f))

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
corners = descriptor_corners()
problems = sweep_problems(req, corners)
check("the sweep names descriptor corners, each with a view of every macro", not problems,
      problems or req["pdk"]["sweep_corners"])
for corner in req["pdk"].get("sweep_corners") or []:
    broken = copy.deepcopy(req)
    del broken["macros"][-1]["lib"][corner]
    check(f"negative control: a macro with no view at {corner} is caught", sweep_problems(broken, corners))
    check(f"negative control: {corner} absent from the descriptor is caught",
          sweep_problems(req, corners - {corner}))
broken = copy.deepcopy(req)
del broken["macros"][0]["lib"]
check("negative control: a macro with no lib at all is caught", sweep_problems(broken, corners))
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
