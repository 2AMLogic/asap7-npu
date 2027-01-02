"""Name the two edges, and the shapes that carry them, of each M1-M3 tip marker.

    klayout -b -r tip_marker_edges.py -rd input=<stream.gds> -rd report=<klt drc report.json> \\
        [-rd lef=<macro.lef> -rd request=<route request.json>]

For every marker of a rule in RULES that the flat `klt drc` report lists, the
M1 or M3 shapes within WINDOW_NM of the marker are read with the cell that
draws each, merged, and checked with the adopted deck's expression for that
rule (Table 3.12.1, deck 08dba3ee: lines "M1-M3"). The edge pair that lands on
the report's marker box is printed with its distance, the length of each whole
outline edge (the rule's length class) and of the part that faces the other,
and the drawn shapes whose outline each edge lies on: a library master, a
`VIA_*` landing pad, or a top-level wire. A marker with no such pair is printed as
`reproduced=no`.

With `lef` and `request`, each carrying shape that overlaps a pin rectangle of
a placed macro (the LEF's PIN RECTs at the request's `macros[]` origins, R0)
is also labelled with that pin. The memory bank is an empty cell in the
stream (decision 0002), so its pin metal is not among the drawn shapes: a via
pad on a bank pin stands in the stream without the stub it lands on.

A diagnostic for attribution on a window of one layer, not a DRC verdict.
ASAP7 is a predictive PDK; nothing here is a measurement.
"""
import json
import re

import pya

LAYERS = {"M1": (19, 0), "M3": (30, 0)}
RULES = ("M1.S.5", "M3.S.2", "M3.S.6")
WINDOW_NM = 400

ly = pya.Layout()
options = pya.LoadLayoutOptions()
options.layer_map = pya.LayerMap()
for index, (layer, datatype) in enumerate(LAYERS.values()):
    options.layer_map.map(pya.LayerInfo(layer, datatype), index)
options.create_other_layers = False
ly.read(input, options)  # noqa: F821 (klayout -rd)
top = ly.top_cell()
per_nm = round(0.001 / ly.dbu)
dbu = lambda v_nm: round(v_nm * per_nm)
nm = lambda v: round(v / per_nm, 2)


def macro_pins():
    """(layer name, instance, pin, placed box) for every pin rectangle of a placed macro."""
    if "lef" not in globals() or "request" not in globals():
        return []
    text = open(lef).read()  # noqa: F821
    rects = []
    for m in re.finditer(r"^\s*PIN\s+(\S+)\s*$", text, re.M):
        body = text[m.end():text.index("\n  END " + m.group(1), m.end())]
        layer = None
        for tok in re.findall(r"LAYER\s+(\S+)\s*;|RECT\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*;", body):
            if tok[0]:
                layer = tok[0]
            else:
                rects.append((layer, m.group(1), [float(v) * 1000 for v in tok[1:]]))
    placed = []
    for macro in json.load(open(request)).get("macros") or []:  # noqa: F821
        ox, oy = macro["x_um"] * 1000, macro["y_um"] * 1000
        for layer, pin, (x1, y1, x2, y2) in rects:
            placed.append((layer, macro["instance"], pin,
                           pya.Box(dbu(ox + x1), dbu(oy + y1), dbu(ox + x2), dbu(oy + y2))))
    return placed


MACRO_PINS = macro_pins()


def pairs_of(rule, region):
    """The adopted deck's expression for `rule` on a merged region."""
    edges = region.edges()
    long_, short = edges.with_length(dbu(36.25), None, False), edges.with_length(0, dbu(36.25), False)
    tip, narrow = edges.with_length(dbu(24), dbu(36.25), False), edges.with_length(0, dbu(24), False)
    kind = rule.split(".", 1)[1]
    if kind == "S.2":
        return short.separation_check(long_, dbu(25), False, pya.Edges.Projection)
    if kind == "S.5":
        return tip.separation_check(narrow, dbu(31), False, pya.Edges.Projection)
    if kind == "S.6":
        return region.space_check(dbu(20), False, pya.Region.Euclidian, None, None, 1)
    raise ValueError(rule)


def carriers(edge, drawn, layer_name):
    """The drawn shapes with an outline edge collinear with and overlapping `edge`."""
    found = []
    for name, kind, polygon in drawn:
        for outline in polygon.each_edge():
            if (outline.is_parallel(edge) and outline.distance_abs(edge.p1) == 0
                    and (outline.contains(edge.p1) or outline.contains(edge.p2) or edge.contains(outline.p1))):
                box = polygon.bbox()
                line = (f"{name} {kind} {nm(box.width()):g}x{nm(box.height()):g} nm at "
                        f"({nm(box.left):g}, {nm(box.bottom):g})")
                for layer, instance, pin, rect in MACRO_PINS:
                    if layer == layer_name and rect.overlaps(box):
                        line += (f"; over macro pin {instance} {pin} "
                                 f"{nm(rect.width()):g}x{nm(rect.height()):g} nm at "
                                 f"({nm(rect.left):g}, {nm(rect.bottom):g}), not drawn in the stream")
                found.append(line)
                break
    return sorted(set(found)) or ["no drawn shape in the window (a merged outline)"]


def whole(part, region):
    """The merged outline edge that the facing part `part` is a piece of."""
    for edge in region.edges().each():
        if edge.is_parallel(part) and edge.contains(part.p1) and edge.contains(part.p2):
            return edge
    return part


def describe(part, region):
    edge = whole(part, region)
    return (f"({nm(edge.p1.x):g}, {nm(edge.p1.y):g})-({nm(edge.p2.x):g}, {nm(edge.p2.y):g}) nm "
            f"length {nm(edge.length()):g} nm, facing over {nm(part.length()):g} nm")


markers = [v for v in json.load(open(report))["violations"] if v["rule"] in RULES]  # noqa: F821
print(f"dbu_um={ly.dbu:g} markers={len(markers)} window_nm={WINDOW_NM} macro_pin_rectangles={len(MACRO_PINS)}")
for rule in RULES:
    listed = [v for v in markers if v["rule"] == rule]
    print(f"RULE {rule} markers_in_report={len(listed)}")
    layer = ly.find_layer(*LAYERS[rule.split(".")[0]])
    for v in listed:
        b = v["bbox"]
        box = pya.Box(b["left"], b["bottom"], b["right"], b["top"])
        window = box.enlarged(dbu(WINDOW_NM), dbu(WINDOW_NM))
        drawn, region = [], pya.Region()
        it = top.begin_shapes_rec_touching(layer, window)
        while not it.at_end():
            polygon = it.shape().polygon
            if polygon is not None:
                polygon = polygon.transformed(it.trans())
                kind = "box" if it.shape().is_box() else "path" if it.shape().is_path() else "polygon"
                drawn.append((it.cell().name.split("$")[0], kind, polygon))
                region.insert(polygon)
            it.next()
        region.merge()
        hits = [p for p in pairs_of(rule, region).each() if p.bbox().overlaps(box.enlarged(1, 1))]
        print(f"  marker ({nm(box.left):g}, {nm(box.bottom):g})-({nm(box.right):g}, {nm(box.top):g}) nm "
              f"reproduced={'yes' if hits else 'no'} shapes_in_window={len(drawn)}")
        for pair in hits:
            print(f"    distance {nm(pair.first.distance_abs(pair.second.p1)) if pair.first.is_parallel(pair.second) else nm(pair.bbox().width()):g} nm")
            for label, edge in (("edge 1", pair.first), ("edge 2", pair.second)):
                print(f"    {label}: {describe(edge, region)}")
                for carrier in carriers(edge, drawn, rule.split(".")[0]):
                    print(f"      on: {carrier}")
