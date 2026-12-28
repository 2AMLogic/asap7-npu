#!/usr/bin/env python3
"""layout/flow/asap7.map keeps the top-level pin names of a DEF (issue #163).

Cuts the header, DIEAREA and PINS out of the committed routed DEF, reads that
with the map the flow installs, writes a GDS, reopens it, and compares the
top-level texts and pin rectangles with what the DEF declares. It needs the
KLayout Python module and fails without it:

    uv run --no-project --with klayout==0.30.12 \\
        python -I layout/flow/tests/test-asap7-map.py [MAP]

MAP defaults to the committed layout/flow/asap7.map.
"""
import gzip
import os
import re
import subprocess
import sys
import tempfile

import klayout
import klayout.db as kdb

HERE = os.path.dirname(os.path.abspath(__file__))
FLOW = os.path.dirname(HERE)
DEF_GZ = os.path.join(FLOW, "..", "records", "2026-12-08-asap7-n8", "npu_top.def.gz")
# metal -> (GDS layer, distinct pin names the committed DEF declares on it)
METALS = {"M4": (40, 1), "M5": (50, 91), "M6": (60, 2)}


def pins_only_def():
    """The DEF up to DIEAREA, then its whole PINS section."""
    out, state = [], "header"
    with gzip.open(DEF_GZ, "rt") as f:
        for line in f:
            if state == "header":
                out.append(line)
                if line.startswith("DIEAREA "):
                    state = "skip"
                continue
            if state == "skip" and line.startswith("PINS "):
                state = "pins"
            if state == "pins":
                out.append(line)
                if line.startswith("END PINS"):
                    return "".join(out) + "END DESIGN\n"
    raise AssertionError(f"no DIEAREA and PINS section in {DEF_GZ}")


def declared_pins(text):
    """{metal: (pin names, Region of pin rectangles)}, in DEF units."""
    pins = {m: (set(), kdb.Region()) for m in METALS}
    body = text.split("\nPINS ", 1)[1].split("\nEND PINS", 1)[0]
    for entry in re.split(r"^\s*- ", body, flags=re.M)[1:]:
        name = entry.split()[0]
        for port in entry.split("+ PORT")[1:]:
            at = re.search(r"\+ (?:PLACED|FIXED) \( (-?\d+) (-?\d+) \) (\w+)", port)
            assert at and at[3] == "N", f"pin {name}: only orientation N is handled"
            x, y = int(at[1]), int(at[2])
            rect = r"\+ LAYER (\S+) \( (-?\d+) (-?\d+) \) \( (-?\d+) (-?\d+) \)"
            for metal, *box in re.findall(rect, port):
                x1, y1, x2, y2 = map(int, box)
                names, region = pins[metal]
                names.add(name)
                region.insert(kdb.Box(x + x1, y + y1, x + x2, y + y2))
    return pins


def convert(map_path, def_path, gds_path):
    """Child process: the DEF -> GDS read, so KLayout's warnings are captured."""
    opts = kdb.LoadLayoutOptions()
    config = opts.lefdef_config
    config.read_lef_with_def = False
    config.map_file = map_path
    layout = kdb.Layout()
    layout.read(def_path, opts)
    layout.write(gds_path)


def main():
    map_path = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                               else os.path.join(FLOW, "asap7.map"))
    print(f"reader: KLayout {klayout.__version__}; map: {map_path}")
    text = pins_only_def()
    pins = declared_pins(text)
    for metal, (_, count) in METALS.items():
        assert len(pins[metal][0]) == count, f"{metal}: {len(pins[metal][0])} DEF names"
    assert pins["M4"][0] == {"clk"} and pins["M6"][0] == {"VDD", "VSS"}

    with tempfile.TemporaryDirectory() as tmp:
        def_path = os.path.join(tmp, "pins.def")
        gds_path = os.path.join(tmp, "pins.gds")
        with open(def_path, "w") as f:
            f.write(text)
        run = subprocess.run(
            [sys.executable, "-I", os.path.abspath(__file__), "--convert",
             map_path, def_path, gds_path],
            capture_output=True, text=True, check=True)
        layout = kdb.Layout()
        layout.read(gds_path)

    failures = [line for line in (run.stdout + run.stderr).splitlines()
                if "'LABEL' - layer is ignored" in line]
    top = layout.top_cell()
    texts = {}
    for index in layout.layer_indexes():
        info = layout.get_info(index)
        found = {s.text.string for s in top.shapes(index).each() if s.is_text()}
        if found:
            texts[(info.layer, info.datatype)] = found
    want = {(gds, 251): pins[metal][0] for metal, (gds, _) in METALS.items()}
    for key in sorted(set(want) | set(texts)):
        missing = want.get(key, set()) - texts.get(key, set())
        extra = texts.get(key, set()) - want.get(key, set())
        print(f"{key[0]}/{key[1]}: {len(texts.get(key, ()))} distinct names,"
              f" {len(want.get(key, ()))} in the DEF")
        if missing or extra:
            failures.append(f"{key[0]}/{key[1]}: missing {sorted(missing)[:5]}"
                            f" ({len(missing)}), unexpected {sorted(extra)[:5]}"
                            f" ({len(extra)})")

    assert layout.dbu == 0.001, f"dbu {layout.dbu} is not the DEF's 1000 per micron"
    for metal, (gds, _) in METALS.items():
        index = layout.find_layer(gds, 0)
        drawn = kdb.Region() if index is None else kdb.Region(top.begin_shapes_rec(index))
        if not (drawn ^ pins[metal][1]).is_empty():
            failures.append(f"{gds}/0: pin geometry differs from the DEF's {metal}")

    if failures:
        sys.exit("FAIL\n" + "\n".join(failures))
    print("PASS")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--convert"]:
        convert(*sys.argv[2:])
    else:
        main()
