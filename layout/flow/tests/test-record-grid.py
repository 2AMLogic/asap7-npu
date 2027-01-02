#!/usr/bin/env python3
"""Compare routed masks and label anchors across the 4x ASAP7 DBU refinement.

    python -I layout/flow/tests/test-record-grid.py OLD_RECORD NEW_RECORD

Requires the KLayout Python module. Write stdout to the geometry record. A
record's stream is its tracked npu_top.gds.gz or, for one held in the artifact
store, the verified bytes layout_custody.py finds or fetches (issue #212).
"""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import klayout.db as kdb

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # `python -I`
from layout_custody import local_layout  # noqa: E402


def check(ok, *detail):
    # Not `assert`: python -O drops those, and the JSON would still claim success.
    if not ok:
        raise SystemExit(f"FAIL: {detail}")


def read_record(directory, dbu):
    layout = kdb.Layout()
    layout.read(local_layout(str(directory))[0])
    check(layout.dbu == dbu, directory, layout.dbu, dbu)
    check([c.name for c in layout.top_cells()] == ["npu_top"], directory, "top cell")
    return layout


def summary(layout, directory):
    gds = Path(local_layout(str(directory))[0])
    with gds.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    return {
        "record": gds.parent.name,
        # The file read: the tracked compressed stream, or a stored stream's raw bytes.
        "gds_gz_sha256" if gds.suffix == ".gz" else "gds_sha256": digest,
        "dbu_um": layout.dbu,
        "cells": layout.cells(),
        "instances": sum(1 for c in layout.each_cell() for _ in c.each_inst()),
        "shapes": sum(c.shapes(i).size() for c in layout.each_cell() for i in layout.layer_indexes()),
    }


def anchors(texts):
    # GDS presentation height is independent of the pin's name and location.
    return Counter((t.string, t.x, t.y) for t in texts.each())


def compare_layer(old, new, info):
    # By default the store splits complex polygons, which hides a difference in
    # the number drawn. Zero turns both limits off.
    store = kdb.DeepShapeStore()
    store.max_vertex_count = 0
    store.max_area_ratio = 0
    regions, labels, bounds = [], [], []
    for layout in (old, new):
        index = layout.find_layer(info)
        cell = layout.top_cell()
        regions.append(kdb.Region(cell.begin_shapes_rec(index), store))
        labels.append(kdb.Texts(cell.begin_shapes_rec(index), store))
        box = cell.dbbox_per_layer(index)
        bounds.append([box.left, box.bottom, box.right, box.top])
    check(bounds[0] == bounds[1], str(info), "physical bounds", bounds)
    a, b = regions
    check(a.count() == b.count(), str(info), "placed polygons", a.count(), b.count())
    check((a ^ b).is_empty(), str(info), "nonempty mask XOR")
    check(anchors(labels[0]) == anchors(labels[1]), str(info), "label names or positions differ")
    return {"bounds_um": bounds[0], "placed_polygons": a.count(), "placed_texts": labels[0].count()}


def main(old_record, new_record):
    old = read_record(old_record, 0.001)
    new = read_record(new_record, 0.00025)
    before, after = summary(old, old_record), summary(new, new_record)
    check(before["instances"] == after["instances"], "instances", before, after)
    layers = sorted(old.layer_infos(), key=lambda info: (info.layer, info.datatype))
    check(set(map(str, layers)) == set(map(str, new.layer_infos())), "layer set differs")

    # Compare physical extents on one integer grid. The source uses an exact
    # global transform. klt's writeout may create cell variants for mirrored
    # placements, so compare the polygons and texts as placed under npu_top.
    old.transform(kdb.ICplxTrans(4))
    old.dbu = new.dbu
    checked = {str(info): compare_layer(old, new, info) for info in layers}
    print(json.dumps({"top": "npu_top", "source": before, "refined": after, "layers": checked,
                      "mask_xor_empty": True, "label_anchors_equal": True},
                     sort_keys=True, indent=2))


if __name__ == "__main__":
    main(*sys.argv[1:])
