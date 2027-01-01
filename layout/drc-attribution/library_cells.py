"""Compare the stream's standard cells with the pinned library GDS, and count how
many failing shapes the library cells bring with them.

    klayout -b -r library_cells.py -rd input=<stream.gds> -rd library=<cells.gds>

Per cell name, each layer the FEOL, MOL and M1 rules read is XORed between the
stream's cell and the library's. Then every placed cell's SDT horizontal edges
that touch no ACTIVE horizontal edge of the same cell are counted per cell and
multiplied by its placements.

A stream refined to 0.00025 um holds snapped variants of a master, named
`<master>$VAR<n>`. Each is compared with, and counted as, its master.
"""
import collections

import pya

stream, lib = pya.Layout(), pya.Layout()
stream.read(input)  # noqa: F821 (klayout -rd)
lib.read(library)  # noqa: F821
top = stream.top_cell()

def master(name):
    return name.split("$VAR")[0]


placements = collections.Counter()
variants = collections.defaultdict(set)
for inst in top.each_inst():
    placements[master(inst.cell.name)] += inst.size()
    variants[master(inst.cell.name)].add(inst.cell.name)

LAYERS = (7, 10, 11, 17, 18, 19, 88)


def region(layout, cell, num):
    li = layout.find_layer(num, 0)
    if li is None:
        return pya.Region()
    r = pya.Region(cell.begin_shapes_rec(li))
    if layout.dbu != 0.00025:
        r.transform(pya.ICplxTrans(layout.dbu / 0.00025))
    return r


cells = sorted(n for n in placements if "_ASAP7_75t_" in n)
differing, missing = collections.defaultdict(list), []
for name in cells:
    ref = lib.cell(name)
    if ref is None:
        missing.append(name)
        continue
    for num in LAYERS:
        if any(not (region(stream, stream.cell(v), num) ^ region(lib, ref, num)).is_empty()
               for v in sorted(variants[name])):
            differing[num].append(name)
print(f"std cell masters={len(cells)} placements={sum(placements[c] for c in cells)} "
      f"missing_from_library={len(missing)}")
for num in LAYERS:
    print(f"layer {num}: masters differing from the library = {len(differing[num])}")

total, with_hits = 0, []
for name in cells:
    ref = lib.cell(name)
    sdt = region(lib, ref, 88).merged().edges().with_angle(0, False)
    act = region(lib, ref, 11).merged().edges().with_angle(0, False)
    n = sdt.not_interacting(act).count()
    if n:
        with_hits.append((n * placements[name], n, placements[name], name))
        total += n * placements[name]
print(f"SDT.ACTIVE.AUX.2 edges from library cells alone, times placements: {total} "
      f"({len(with_hits)} masters)")
for product, n, count, name in sorted(with_hits, reverse=True)[:8]:
    print(f"  {name}: {n} edges x {count} placements = {product}")
