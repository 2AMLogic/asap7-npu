#!/usr/bin/env python3
"""sdt-aux2-cell-counts.py LIB_GDS STREAM DEF -- per-master SDT.ACTIVE.AUX.2 geometry count.

Evidence for spec/decisions/0008-sdt-active-aux-2-library-cells.md. This is a
geometry calculation with the deck's expression for one rule
(`horz(sdt_ns).not_interacting(horz(active))`), applied cell by cell. It is not
a `klt drc` run and grades nothing.

LIB_GDS is the pinned library's RVT GDS, STREAM the routed block's GDS(.gz),
DEF the block's source DEF(.gz). Download LIB_GDS into a new, empty directory
from The-OpenROAD-Project/asap7sc7p5t_28 at the commit decision 0008 names
(GDS/asap7sc7p5t_28_R_220121a.gds), then from the repository root:

    uvx --with klayout==0.30.12 python -I \\
        layout/studies/sdt-aux2-cell-counts.py LIB_GDS STREAM DEF
"""
import collections
import gzip
import hashlib
import re
import sys

import klayout.db as db

SDT, ACTIVE, SRAMDRC = (88, 0), (11, 0), (99, 0)
DBU = 0.00025  # um, the grid both files' polygons are compared on


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def region(layout, cell, layer):
    index = layout.find_layer(*layer)
    if index is None:
        return db.Region()
    shapes = db.Region(cell.begin_shapes_rec(index))
    return shapes.transformed(db.ICplxTrans(layout.dbu / DBU)).merged()


def bad_edges(layout, cell):
    """Number of horizontal SDT edges that no horizontal ACTIVE edge interacts with."""
    sdt = region(layout, cell, SDT).not_interacting(region(layout, cell, SRAMDRC))
    active = region(layout, cell, ACTIVE)
    return sdt.edges().with_angle(0, False).not_interacting(active.edges().with_angle(0, False)).count()


def polygons(layout, cell):
    return [sorted(str(p) for p in region(layout, cell, layer).each()) for layer in (SDT, ACTIVE, SRAMDRC)]


def read(path):
    layout = db.Layout()
    layout.read(path)
    return layout


def def_masters(path):
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt") as f:
        text = f.read()
    body = text[text.index("\nCOMPONENTS "):text.index("\nEND COMPONENTS")]
    return collections.Counter(re.findall(r"^\s*-\s+\S+\s+(\S+)", body, re.M))


lib_path, stream_path, def_path = sys.argv[1:4]
for name, path in (("library", lib_path), ("stream", stream_path), ("def", def_path)):
    print(f"sha256 {name}: {sha256(path)}")
print(f"klayout: {db.__version__}")
lib, stream = read(lib_path), read(stream_path)

affected = {c.name: n for c in lib.each_cell() if (n := bad_edges(lib, c))}
print(f"\nlibrary cells with edges: {len(affected)} of {lib.cells()}")
for name in sorted(affected):
    print(f"  {name}: {affected[name]}")

top = stream.cell("npu_top")
direct = collections.Counter()
for inst in top.each_inst():
    direct[inst.cell.name] += inst.size()
in_def = def_masters(def_path)

print("\nmaster placements(stream) placements(DEF) edges product polygons_equal")
total = 0
for cell in sorted(stream.each_cell(), key=lambda c: c.name):
    if cell.name == "npu_top":
        continue
    edges = bad_edges(stream, cell)
    if not edges:
        continue
    name = cell.name
    same = lib.cell(name) is not None and polygons(lib, lib.cell(name)) == polygons(stream, cell)
    total += edges * direct[name]
    print(f"{name} {direct[name]} {in_def[name]} {edges} {edges * direct[name]} {same}")
print(f"total: {total}")
print(f"DEF instances of affected library masters: {sum(in_def[n] for n in affected)}")

own = sum(top.shapes(i).size() for layer in (SDT, ACTIVE) if (i := stream.find_layer(*layer)) is not None)
print(f"SDT/ACTIVE shapes drawn in npu_top itself: {own}")
