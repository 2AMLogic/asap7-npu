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
2. The M4-M7 tracks and the core origin are the ones the adopted DRC deck's
   grid rules accept (issue #190). The deck's `M4`-`M7.AUX.1` rules put every
   across-track edge on a 24 nm grid (M4, M5) or a 32 nm grid (M6, M7), and
   `AUX.2` puts a minimum-width wire's centre at 12 mod 48 nm or 16 mod 64 nm.
   Every route before 2027-01-01 had M4 tracks at 3 mod 48 nm, M5-M7 tracks at
   0, and the core at (2.16, 2.16) um, where the PDN preset's M5 and M6 straps
   have off-grid edges: 410,900 of the 429,201 markers of the flat DRC run
   `layout/tool-scaling/2027-01-01-drc-8x8-flat-1.json` are on those eight
   rules. pdngen measures a strap's offset from the core origin, so the strap
   check below uses the preset's numbers, copied from klt's
   `place_and_route_pdn_presets.py` at the batch pin (`6d58cf55`); a klt pin
   that changes them needs a new origin. Negative controls show each check
   fails on the old value.
3. `pdk.sweep_corners` names the corners to sweep, every name is one the PDK
   root's `klt-pdk.json` has, and every macro instance has a Liberty view for
   each. klt refuses a `lib` map that misses a swept corner, but accepts a
   macro with no `lib` at all and leaves it untimed. The descriptor here is
   built by the real sta-add-corners.sh over empty stand-in Liberty archives,
   on the RVT_TT group rtl/synth/make-pdk-root.sh writes. Negative controls
   show the check fails on a missing view and on an unknown corner name.
4. The ten library masters that carry the `SDT.ACTIVE.AUX.2` geometry are
   kept out of the block (spec/decisions/0008, issue #214). The list has one
   home, the synthesis record's `synth-request.json`, and the request's
   `library.dont_use` repeats it: synthesis alone leaves the resizer and CTS
   free to insert a master, and place-and-route alone leaves the ones already
   in the netlist. The CTS buffer is not one of them, because klt rejects an
   exclusion that covers it. Negative controls: the 2026-10-27 record, which
   predates the list, gets no `library.dont_use`; a list that names the CTS
   buffer is refused.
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
SYNTH_RECORD = "rtl/synth/records/2027-01-01-asap7-n8"
# The record every route before 2027-01-02 read; its request has no dont_use.
SYNTH_RECORD_BEFORE = "rtl/synth/records/2026-10-27-asap7-n8"
# Decision 0008: the masters of the pinned library with SDT.ACTIVE.AUX.2 edges.
SDT_MASTERS = ["AO33x2", "BUFx2", "BUFx4", "BUFx4f", "CKINVDCx9p33",
               "ICGx2p67DC", "ICGx4DC", "ICGx5p33DC", "ICGx6p67DC", "OAI22xp33"]
MACRO_LEF = "layout/macros/npu_sram_bank.lef"
HALO = 2.0
VERTICAL = {"M1", "M3", "M5", "M7", "M9"}
# The adopted deck's across-track grid per layer, nm: every edge on GRID, a
# minimum-width (GRID wide) wire centred at GRID / 2 modulo 2 * GRID.
DECK_GRID_NM = {"M4": 24, "M5": 24, "M6": 32, "M7": 32}
# klt's asap7sc7p5t PDN preset at the batch pin: (offset, width, spacing,
# pitch) in nm, the offset from the core origin to the first strap's centre,
# the spacing between the two straps of a VDD/VSS pair.
PRESET_STRAPS_NM = {"M5": (312, 216, 312, 5400), "M6": (344, 288, 96, 5376)}

failures = []


def check(name, cond, detail=""):
    print(f"{'ok  ' if cond else 'FAIL'} {name}" + (f" -- {detail}" if detail else ""))
    if not cond:
        failures.append(name)


def on_grid(value, offset, pitch):
    return abs(((value - offset) % pitch)) < 1e-6 or abs(((value - offset) % pitch) - pitch) < 1e-6


def nm(um):
    return round(um * 1000)


def track_problems(tracks):
    """Which M4-M7 tracks are off the deck's grid. Empty when all are on it."""
    problems = []
    for layer, grid in DECK_GRID_NM.items():
        t = tracks[layer]
        axis = "x" if layer in VERTICAL else "y"
        offset, pitch = nm(t[f"{axis}_offset_um"]), nm(t[f"{axis}_pitch_um"])
        if pitch != 2 * grid or offset % pitch != grid // 2:
            problems.append(f"{layer} tracks at {offset} mod {pitch} nm, want {grid // 2} mod {2 * grid}")
    return problems


def strap_problems(core):
    """Which PDN preset strap edges are off the deck's grid for this core
    origin. Empty when both straps of every pair, at every pitch, are on it."""
    problems = []
    for layer, (offset, width, spacing, pitch) in PRESET_STRAPS_NM.items():
        grid = DECK_GRID_NM[layer]
        origin = nm(core[0] if layer in VERTICAL else core[1])
        for centre in (offset, offset + width + spacing, offset + pitch):
            for edge in (origin + centre - width // 2, origin + centre + width // 2):
                if edge % grid:
                    problems.append(f"{layer} strap edge at {edge} nm is {edge % grid} mod {grid}")
    return problems


def make_request(renames, *options, script=MAKE_REQUEST, record=SYNTH_RECORD):
    """The request make-request.py writes for the n8 record and four macros."""
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "request.json")
        p = subprocess.run([sys.executable, "-I", script, record, MACRO_LEF, renames, out, *options],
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
    refused = []
    for bad in (["--via-in-pin", "M1"], ["--via-in-pin", ":M2"], ["--via-pad-max-placements", "0"]):
        try:
            make_request(renames, *bad)
        except RuntimeError:
            refused.append(bad)
    before = make_request(renames, record=SYNTH_RECORD_BEFORE)
    # A copy of the record whose exclusion list also names the CTS buffer.
    covered = os.path.join(d, "2027-01-01-asap7-n8")
    os.mkdir(covered)
    for name in ("envelope.json", "synth-request.json"):
        with open(os.path.join(REPO, SYNTH_RECORD, name), encoding="utf-8") as f:
            doc = json.load(f)
        if name == "synth-request.json":
            doc["constraints"]["dont_use"].append(req["library"]["cts_buffer"])
        json.dump(doc, open(os.path.join(covered, name), "w"))
    try:
        make_request(renames, record=covered)
        cts_refusal = ""
    except RuntimeError as exc:
        cts_refusal = str(exc)

field = {"via_in_pin_bottom_layer": "M1", "via_in_pin_top_layer": "M2"}
check("the default request has neither opt-in key",
      "route_pin_access" not in req and "via_pad_max_placements" not in req)
check("--via-in-pin adds only route_pin_access", pin_only == {**req, "route_pin_access": field})
check("both options add only their two keys",
      opted == {**req, "route_pin_access": field, "via_pad_max_placements": 1000000})
check("malformed option values are refused", len(refused) == 3, refused)
with open(os.path.join(REPO, SYNTH_RECORD, "synth-request.json"), encoding="utf-8") as f:
    synth_dont_use = json.load(f)["constraints"]["dont_use"]
check("the synthesis record excludes the ten SDT.ACTIVE.AUX.2 masters and nothing else",
      synth_dont_use == [f"{cell}_ASAP7_75t_R" for cell in SDT_MASTERS], synth_dont_use)
check("place-and-route excludes what the synthesis record excluded",
      req["library"].get("dont_use") == synth_dont_use, req["library"].get("dont_use"))
check("the CTS buffer is not an excluded master", req["library"]["cts_buffer"] not in synth_dont_use,
      req["library"]["cts_buffer"])
check("negative control: a record with no exclusion list gets no library.dont_use",
      "dont_use" not in before["library"], before["library"].get("dont_use"))
check("negative control: an exclusion list that names the CTS buffer is refused",
      "CTS buffer" in cts_refusal, cts_refusal)
# Retain every other input of the December 28 route: the request differs from
# it in the output grid, the M4-M7 track offsets, the core origin with the
# macros that follow it, the excluded masters with the CTS buffer that is not
# one of them, and in nothing else.
with open(os.path.join(REPO, "layout/records/2026-12-28-rerun-asap7-n8/request.json"), encoding="utf-8") as f:
    dec28 = json.load(f)
moved = (round(req["floorplan"]["core_area_um"][0] - dec28["floorplan"]["core_area_um"][0], 3),
         round(req["floorplan"]["core_area_um"][1] - dec28["floorplan"]["core_area_um"][1], 3))
shift = lambda box: [round(v + moved[i % 2], 3) for i, v in enumerate(box)]
expected = copy.deepcopy(dec28)
expected["output_dbu_um"] = 0.00025
expected["floorplan"]["core_area_um"] = shift(dec28["floorplan"]["core_area_um"])
for t in expected["floorplan"]["tracks"]:
    if t["layer"] in DECK_GRID_NM:
        t["x_offset_um"] = t["y_offset_um"] = DECK_GRID_NM[t["layer"]] / 2 / 1000
for m in expected["macros"]:
    m["x_um"], m["y_um"] = shift([m["x_um"], m["y_um"]])
check("negative control: the December 28 route's CTS buffer is an excluded master",
      dec28["library"]["cts_buffer"] in synth_dont_use, dec28["library"]["cts_buffer"])
expected["library"]["cts_buffer"] = "BUFx5_ASAP7_75t_R"
expected["library"]["dont_use"] = synth_dont_use
check("the request is the December 28 route's but for the output grid, the M4-M7 track offsets, the core origin "
      "and the excluded masters", req == expected, f"core and macros moved by {moved} um")
check("the die is the December 28 route's", req["floorplan"]["die_area_um"] == dec28["floorplan"]["die_area_um"],
      req["floorplan"]["die_area_um"])
dec28_tracks = {t["layer"]: t for t in dec28["floorplan"]["tracks"]}
req_tracks = {t["layer"]: t for t in req["floorplan"]["tracks"]}
check("the M4-M7 tracks are on the deck's grid", not track_problems(req_tracks), track_problems(req_tracks))
check("negative control: the December 28 tracks are off the deck's grid on all four layers",
      len(track_problems(dec28_tracks)) == 4, track_problems(dec28_tracks))
check("the PDN preset's M5 and M6 strap edges are on the deck's grid at this core origin",
      not strap_problems(req["floorplan"]["core_area_um"]), strap_problems(req["floorplan"]["core_area_um"]))
# 12 per layer: three straps (a pair and the next pitch), two edges each.
check("negative control: at the December 28 core origin every strap edge is off the deck's grid",
      len(strap_problems(dec28["floorplan"]["core_area_um"])) == 12,
      strap_problems(dec28["floorplan"]["core_area_um"])[:2])
check("the core origin is on the site and row grid, an even number of each",
      nm(req["floorplan"]["core_area_um"][0]) % 108 == 0 and nm(req["floorplan"]["core_area_um"][1]) % 540 == 0,
      req["floorplan"]["core_area_um"])

lef = open(os.path.join(REPO, MACRO_LEF), encoding="utf-8").read()
size = re.search(r"SIZE\s+([\d.]+)\s+BY\s+([\d.]+)", lef)
mw, mh = float(size.group(1)), float(size.group(2))
tracks = {t["layer"]: t for t in req["floorplan"]["tracks"]}
core = req["floorplan"]["core_area_um"]

pins = []  # (pin name, layer, centre x, centre y) relative to the macro origin
pin_x_edges = []  # (pin name, layer, left x, right x) relative to the macro origin
for m in re.finditer(r"^\s*PIN\s+(\S+)\s*$", lef, re.M):
    body = lef[m.end():lef.index("\n  END " + m.group(1), m.end())]
    layer = None
    for tok in re.findall(r"LAYER\s+(\S+)\s*;|RECT\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*;", body):
        if tok[0]:
            layer = tok[0]
        else:
            pins.append((m.group(1), layer, (float(tok[1]) + float(tok[3])) / 2, (float(tok[2]) + float(tok[4])) / 2))
            pin_x_edges.append((m.group(1), layer, float(tok[1]), float(tok[3])))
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
    # The macro is an empty cell in the stream, but the vias pdngen lands on
    # its M5 power stripes are drawn there, as wide as the stripe.
    off_deck = [(name, layer) for name, layer, xl, xr in pin_x_edges if layer == "M5"
                and (nm(x + xl) % DECK_GRID_NM["M5"] or nm(x + xr) % DECK_GRID_NM["M5"])]
    check(f"the M5 power stripes of {m['instance']} have their edges on the deck's grid", not off_deck,
          f"{len(off_deck)} stripe(s) off the 24 nm grid")
dec28_off = [name for name, layer, xl, xr in pin_x_edges if layer == "M5"
             and (nm(dec28["macros"][0]["x_um"] + xl) % 24 or nm(dec28["macros"][0]["x_um"] + xr) % 24)]
check("negative control: at the December 28 placement the M5 power stripes are off the deck's grid",
      len(dec28_off) == sum(layer == "M5" for _, layer, _, _ in pin_x_edges), f"{len(dec28_off)} stripe(s)")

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
