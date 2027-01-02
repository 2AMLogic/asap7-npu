"""Does drawing a macro's pin rectangle clear the M3 markers at a via pad on it?

    klayout -b -r macro_pin_pad.py

Synthetic shapes on a 0.25 nm grid, checked with the adopted deck's M3.S.2 and
M3.S.6 expressions (deck 08dba3ee, Table 3.12.1). The sizes are the ones
`tip_marker_edges.py` reports at the memory banks of the routed block: an
18 x 34 nm V3 landing pad on a bank pin, a wire on the next M3 track 18 nm
away, and the bank's own pin stub, 18 x 576 nm, which the stream does not
draw because the bank is an empty cell (decision 0002).

Case 1: the pad beside a passing wire (M3.S.2, tip to side, 25 nm).
Case 2: the pad and the end of a wire on the next track, 5 nm apart along the
track (M3.S.6, corner to corner, 20 nm).
Each case is checked without and with the pin rectangle.

A geometry calculation on made-up shapes, not a DRC run of the block.
"""
import pya

PER_NM = 4
d = lambda v_nm: round(v_nm * PER_NM)
box = lambda x1, y1, x2, y2: pya.Box(d(x1), d(y1), d(x2), d(y2))


def region(*boxes):
    out = pya.Region()
    for b in boxes:
        out.insert(b)
    return out.merged()


def s2(r):
    edges = r.edges()
    long_, short = edges.with_length(d(36.25), None, False), edges.with_length(0, d(36.25), False)
    return short.separation_check(long_, d(25), False, pya.Edges.Projection).count()


def s6(r):
    return r.space_check(d(20), False, pya.Region.Euclidian, None, None, 1).count()


pin = box(36, 0, 54, 576)          # the macro pin stub, 18 x 576 nm
pad = box(36, 19, 54, 53)          # an 18 x 34 nm via landing pad on it
passing = box(0, -2800, 18, 50)    # a wire on the next track, 18 nm away, passing the pad
ending = box(72, -2800, 90, 14)    # a wire on the next track that ends 5 nm below the pad

for label, shapes in (("case 1, pad and passing wire", (pad, passing)),
                      ("case 1, with the pin rectangle", (pad, passing, pin)),
                      ("case 2, pad and wire end", (pad, ending)),
                      ("case 2, with the pin rectangle", (pad, ending, pin))):
    r = region(*shapes)
    print(f"{label}: M3.S.2={s2(r)} M3.S.6={s6(r)}")
