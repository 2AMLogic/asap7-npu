#!/usr/bin/env python3
"""def_cells_at.py ROUTED_DEF_GZ REPORT_JSON -- the cells under a route report's tip markers.

    python3 -I layout/drc-attribution/def_cells_at.py \\
        layout/records/<route>/npu_top.def.gz layout/records/<route>/report.json

For every marker of the klt report's `via_pad_trim.tip_check` rules, prints the
DEF component whose placement row and x span hold the marker's lower-left
corner, with its master, and counts the masters per rule. A component's span
is taken from its origin to the next component of its row, so a marker in a
gap is filed under the cell to its left. A diagnostic for attribution, not a
DRC verdict. Standard library only.
"""
import bisect
import collections
import gzip
import json
import re
import sys

def_path, report_path = sys.argv[1:3]
rows = collections.defaultdict(list)   # y -> [(x, instance, master)]
comp = re.compile(r"^\s*- (\S+) (\S+) .*\+ (?:PLACED|FIXED) \( (-?\d+) (-?\d+) \)")
with gzip.open(def_path, "rt") as f:
    inside = False
    for line in f:
        if line.startswith("COMPONENTS "):
            inside = True
        elif line.startswith("END COMPONENTS"):
            break
        elif inside:
            m = comp.match(line)
            if m:
                rows[int(m.group(4))].append((int(m.group(3)), m.group(1), m.group(2)))
for y in rows:
    rows[y].sort()
ys = sorted(rows)

report = json.load(open(report_path))
for rule in report["via_pad_trim"]["tip_check"]["rules"]:
    masters = collections.Counter()
    lines = []
    for marker in rule["markers"]:
        x, y = round(marker["box_um"][0] * 1000), round(marker["box_um"][1] * 1000)
        row_y = ys[bisect.bisect_right(ys, y) - 1]
        row = rows[row_y]
        i = bisect.bisect_right(row, (x, "\uffff", "")) - 1
        cx, inst, master = row[max(i, 0)]
        masters[master] += 1
        lines.append(f"  ({marker['box_um'][0]}, {marker['box_um'][1]}) um: {master} {inst} at ({cx}, {row_y}) nm"
                     f"{' via_pad' if marker.get('via_pad') else ''}")
    print(f"RULE {rule['rule']} violations={rule['violations']} via_pads={rule['via_pads']} masters={dict(masters.most_common())}")
    print("\n".join(lines))
