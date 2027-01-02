"""Group the V3.M4.AUX.2 markers of a stream by the V3 and the M4 that carry them.

    klayout -b -r v3_m4_width.py -rd input=<stream.gds>

The expression is the one deck 8f7edc4d (klayout-tools 557ca43a) uses for the
rule: the horizontal edges of a V3 that overlaps M4, less the horizontal edges
of the merged M4. The adopted deck 08dba3ee does not implement the rule. For
every V3 with such an edge, prints the V3's size, the size of the merged M4
polygon under it, how far each horizontal V3 edge is from the M4 edge beyond
it, whether the M4 is drawn in a `VIA_*` cell (a via's own landing pad) or at
the top level, and each drawn M4 shape under the V3 with its size and offset.

A diagnostic for attribution on two layers, not a DRC verdict. ASAP7 is a
predictive PDK; nothing here is a measurement.
"""
import collections

import pya

ly = pya.Layout()
options = pya.LoadLayoutOptions()
options.layer_map = pya.LayerMap()
options.layer_map.map(pya.LayerInfo(35, 0), 0)
options.layer_map.map(pya.LayerInfo(40, 0), 1)
options.create_other_layers = False
ly.read(input, options)  # noqa: F821 (klayout -rd)
top = ly.top_cell()
nm = lambda v: round(v * ly.dbu * 1000, 2)
v3 = pya.Region(top.begin_shapes_rec(ly.find_layer(35, 0)))
m4 = pya.Region(top.begin_shapes_rec(ly.find_layer(40, 0)))
m4.merge()
horizontal = lambda region: region.edges().with_angle(0, False)
on_m4 = v3.overlapping(m4)
markers = horizontal(on_m4) - horizontal(m4)
print(f"v3={v3.count()} v3_overlapping_m4={on_m4.count()} markers={markers.count()}")

flagged = on_m4.interacting(markers)
print(f"v3_with_a_marker={flagged.count()}")
groups = collections.Counter()
for via in flagged.each():
    box = via.bbox()
    under = m4.interacting(pya.Region(box))
    metal = under.bbox()
    groups[(nm(box.width()), nm(box.height()), under.count(), nm(metal.width()), nm(metal.height()),
            nm(box.bottom - metal.bottom), nm(metal.top - box.top))] += 1
for (vw, vh, count, mw, mh, below, above), n in groups.most_common(12):
    print(f"  v3={vw:g}x{vh:g} nm m4_polygons={count} m4_bbox={mw:g}x{mh:g} nm "
          f"m4_past_v3_below={below:g} nm above={above:g} nm: {n} V3")
print(f"groups={len(groups)}")

# Where the M4 under a flagged V3 is drawn: a via cell's own pad, or the top level.
drawn = collections.Counter()
index = ly.find_layer(40, 0)
for via in flagged.each():
    it = top.begin_shapes_rec_touching(index, via.bbox())
    cells = set()
    while not it.at_end():
        cells.add("top level" if it.cell().cell_index() == top.cell_index() else it.cell().name.split("$")[0])
        it.next()
    drawn[tuple(sorted(cells))] += 1
for cells, n in drawn.most_common(8):
    print(f"  m4_drawn_in={list(cells)}: {n} V3")

# The drawn M4 shapes under a flagged V3, each by the cell that draws it, its
# size and where its lower edge is from the V3's: the via's own pad against
# the metal added around it.
parts = collections.Counter()
for via in flagged.each():
    box = via.bbox()
    it = top.begin_shapes_rec_touching(index, box)
    while not it.at_end():
        shape = it.shape().bbox().transformed(it.trans())
        where = "top level" if it.cell().cell_index() == top.cell_index() else it.cell().name.split("$")[0]
        parts[(where, nm(shape.width()), nm(shape.height()), nm(shape.bottom - box.bottom))] += 1
        it.next()
for (where, w, h, dy), n in sorted(parts.items(), key=lambda item: (-item[1], item[0])):
    print(f"  m4_shape in={where} {w:g}x{h:g} nm lower_edge_from_v3_lower_edge={dy:g} nm: {n}")
