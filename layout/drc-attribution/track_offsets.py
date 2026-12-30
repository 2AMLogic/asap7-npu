"""Where M4-M7 shapes sit against the adopted deck's grid and track rules.

    klayout -b -r track_offsets.py -rd input=<stream.gds>

For each layer and each drawing cell family: the width of every rectangle across
its routing direction, and its centre modulo 2 x grid. The deck wants a
minimum-width (g) track's centre at g/2 modulo 2g.
"""
import collections
import re

import pya

ly = pya.Layout()
ly.read(input)  # noqa: F821 (klayout -rd)
top = ly.top_cell()
nm = lambda v: round(v * ly.dbu * 1000, 3)


def family(cell):
    if cell.name == top.name:
        return "top"
    return "via" if cell.name.startswith("VIA") else "other"


for name, num, horizontal, g in (("M4", 40, True, 24), ("M5", 50, False, 24),
                                 ("M6", 60, True, 32), ("M7", 70, False, 32)):
    li = ly.find_layer(num, 0)
    seen = collections.defaultdict(collections.Counter)
    it = top.begin_shapes_rec(li)
    while not it.at_end():
        box = it.shape().bbox().transformed(it.trans())
        lo, hi = (box.bottom, box.top) if horizontal else (box.left, box.right)
        width = nm(hi - lo)
        cls = "min_width" if width == g else "wider"
        seen[(family(it.cell()), cls)][(width, nm((lo + hi) / 2) % (2 * g))] += 1
        it.next()
    for (fam, cls), counter in sorted(seen.items()):
        common = ", ".join(f"w={w:g} c={c:g}: {n}" for (w, c), n in counter.most_common(4))
        print(f"{name} {fam:5} {cls:9} shapes={sum(counter.values())} want_centre={g / 2:g} mod {2 * g} | {common}")
