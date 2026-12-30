"""Group the M4.AUX.1 markers of a stream by the Y of the off-grid edge.

    klayout -b -r m4_residues.py -rd input=<stream.gds>

The expression is the adopted deck's (M4 edges off the 24 nm horizontal grid).
Prints the marker count per edge Y modulo 24 nm, and for each residue the
centre (modulo 48 nm) and width of the merged M4 polygons carrying them.
A diagnostic for attribution, not a DRC verdict.
"""
import collections

import pya

ly = pya.Layout()
ly.read(input)  # noqa: F821 (klayout -rd)
nm = lambda v: round(v * ly.dbu * 1000, 3)
m4 = pya.Region(ly.top_cell().begin_shapes_rec(ly.find_layer(40, 0)))
m4.merge()
grid = lambda v: max(1, round(v / (ly.dbu * 1000)))
markers = m4.grid_check(1, grid(24))  # 1 dbu in x: only y can be off grid
count = collections.Counter()
for pair in markers.each():
    ys = {nm(p.y) % 24 for e in (pair.first, pair.second) for p in (e.p1, e.p2)}
    count[tuple(sorted(ys))] += 1
print(f"markers={markers.count()}")
for residues, n in sorted(count.items()):
    print(f"edge_y_mod_24={list(residues)} markers={n}")
for residues in sorted(count):
    marks = pya.Region()
    for pair in markers.each():
        if tuple(sorted({nm(p.y) % 24 for e in (pair.first, pair.second) for p in (e.p1, e.p2)})) == residues:
            marks.insert(pair.bbox().enlarged(1, 1))
    hit = m4.interacting(marks)
    shapes = collections.Counter(
        (nm(b.top + b.bottom) / 2 % 48, nm(b.height()), p.is_box())
        for p in hit.each() for b in [p.bbox()])
    print(f"edge_y_mod_24={list(residues)} polygons={hit.count()}")
    for (centre, height, box), n in shapes.most_common(4):
        print(f"  bbox_centre_mod_48={centre:g} bbox_height={height:g} rectangle={box} polygons={n}")
