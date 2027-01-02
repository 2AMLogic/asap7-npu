"""Does a V1 landing pad beside a library pin's foot raise M1.S.5 on the pin's own outline?

    klayout -b -r pin_notch_pad.py -rd lib=<asap7sc7p5t_28_R_220121a.gds>

One library cell, `AO21x2_ASAP7_75t_R`, read from the PDK's standard-cell
stream, checked with the adopted deck's M1.S.5 expression (deck 08dba3ee: a
tip edge of 24 to 36.25 nm and a narrower edge under 24 nm, closer than 31 nm
in projection). First the cell alone, then the cell with one 18 x 22 nm M1
box, the size of a V1 landing pad, at five x positions along the row the
routed block's pads sit on. The coordinates are in the cell's own frame, in
nm.

A geometry calculation on one library cell and a made-up box, not a DRC run
of the block. ASAP7 is a predictive PDK and this block is never fabricated.
"""
import pya

ly = pya.Layout()
ly.read(lib)  # noqa: F821 -- set with -rd lib=
cell = ly.cell("AO21x2_ASAP7_75t_R")
per_nm = round(0.001 / ly.dbu)
d = lambda v: round(v * per_nm)
nm = lambda v: v / per_nm
li = ly.find_layer(19, 0)
bb = cell.bbox()
print("dbu", ly.dbu, "cell bbox nm", [nm(v) for v in (bb.left, bb.bottom, bb.right, bb.top)])
base = pya.Region(cell.begin_shapes_rec(li))
base.merge()
for p in base.each():
    b = p.bbox()
    print("  M1 polygon bbox nm", nm(b.left), nm(b.bottom), nm(b.right), nm(b.top), "points", p.num_points())


def s5(region):
    e = region.merged().edges()
    tip, narrow = e.with_length(d(24), d(36.25), False), e.with_length(0, d(24), False)
    return tip.separation_check(narrow, d(31), False, pya.Edges.Projection)


print("library cell alone: M1.S.5 =", s5(base).count())
for x1 in (297, 306, 315, 324, 333):
    r = base.dup()
    r.insert(pya.Box(d(x1), d(61), d(x1 + 18), d(83)))
    pairs = s5(r)
    boxes = [(nm(p.bbox().left), nm(p.bbox().bottom), nm(p.bbox().right), nm(p.bbox().top)) for p in pairs.each()]
    print(f"with M1 box ({x1}, 61)-({x1 + 18}, 83): M1.S.5 = {pairs.count()}", boxes)
