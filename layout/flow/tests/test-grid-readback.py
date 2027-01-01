#!/usr/bin/env python3
"""test-record-grid.py must refuse a refined stream that redraws the same mask.

Runs the checker on small streams, with and without `python -O`. Requires the
KLayout Python module.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import klayout.db as kdb

CHECKER = Path(__file__).resolve().with_name("test-record-grid.py")
MASK = kdb.LayerInfo(19, 0)


def write_record(directory, dbu, polygons):
    """A record whose npu_top draws `polygons`, given in nanometres."""
    directory.mkdir()
    layout = kdb.Layout()
    layout.dbu = dbu
    shapes = layout.create_cell("npu_top").shapes(layout.layer(MASK))
    for polygon in polygons:
        shapes.insert(polygon.transformed(kdb.ICplxTrans(round(0.001 / dbu))))
    layout.write(str(directory / "npu_top.gds.gz"))
    return directory


def comb():
    region = kdb.Region(kdb.Box(0, 0, 1500, 100))
    for x in range(0, 1500, 200):
        region.insert(kdb.Box(x, 0, x + 100, 1000))
    return list(region.merged().each())


def split(polygons):
    """The pieces KLayout's deep store makes of the polygons by default."""
    layout = kdb.Layout()
    cell = layout.create_cell("npu_top")
    index = layout.layer(MASK)
    for polygon in polygons:
        cell.shapes(index).insert(polygon)
    store = kdb.DeepShapeStore()
    return list(kdb.Region(cell.begin_shapes_rec(index), store).each())


def main():
    whole = comb()
    pieces = split(whole)
    if len(whole) != 1 or len(pieces) < 2 or not (kdb.Region(whole) ^ kdb.Region(pieces)).is_empty():
        raise SystemExit(f"FAIL: the fixture is not one polygon and its pieces: {len(whole)}, {len(pieces)}")
    # Equal bounds and polygon counts, different masks.
    corners = [kdb.Box(0, 0, 100, 100), kdb.Box(900, 900, 1000, 1000)]
    left, right = ([kdb.Polygon(box) for box in [*corners, kdb.Box(x, 400, x + 100, 500)]] for x in (200, 600))
    cases = {
        "same": (whole, whole, None),
        "split": (whole, pieces, "placed polygons"),
        "moved": (left, right, "nonempty mask XOR"),
    }
    with tempfile.TemporaryDirectory() as tmp:
        for name, (old, new, refusal) in cases.items():
            records = [write_record(Path(tmp) / f"{name}-old", 0.001, old),
                       write_record(Path(tmp) / f"{name}-new", 0.00025, new)]
            for flags in (["-I"], ["-I", "-O"]):
                run = subprocess.run([sys.executable, *flags, CHECKER, *records], capture_output=True, text=True)
                if refusal is None:
                    ok = run.returncode == 0 and json.loads(run.stdout)["layers"]["19/0"]["placed_polygons"] == 1
                else:
                    ok = run.returncode != 0 and refusal in run.stderr and not run.stdout
                if not ok:
                    raise SystemExit(f"FAIL: {name} {flags}: {run}")
    print("PASS: split and moved masks are refused, with and without -O")


if __name__ == "__main__":
    main()
