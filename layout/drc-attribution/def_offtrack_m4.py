#!/usr/bin/env python3
"""def_offtrack_m4.py ROUTED_DEF_GZ -- the routed M4 of a DEF that is off its M4 tracks.

    python3 -I layout/drc-attribution/def_offtrack_m4.py layout/records/<route>/npu_top.def.gz

Reads the M4 `TRACKS Y` line and every M4 entry of the `NETS` section: a wire
(two points), a patch (`RECT`, the detailed router's own metal at a point) or
a via placed at a point with no wire. Counts them by kind and by y modulo the
track pitch, and for each entry off the tracks prints its net and the net's
other routing lines that touch the same point, which show what the router
stacked there. M4 is the horizontal layer of this flow, so M4 off the track
grid is what the deck's M4.AUX.2 flags. A diagnostic for attribution, not a
DRC verdict. Standard library only.
"""
import collections
import gzip
import re
import sys

path = sys.argv[1]
offset = pitch = None
entry = re.compile(r"(?:ROUTED|NEW) M4 (?:TAPER )?\( (-?\d+) (-?\d+)(?: -?\d+)? \) (\(|RECT|\S+)(?: (-?\d+|\*) (-?\d+|\*))?")
kinds = collections.Counter()
off = []                 # (net, kind, x, y, text)
lines_of = collections.defaultdict(list)
net = None
section = None
with gzip.open(path, "rt") as f:
    for line in f:
        if line.startswith("TRACKS Y") and line.rstrip().endswith("LAYER M4 ;"):
            offset, pitch = int(line.split()[2]), int(line.split()[6])
        elif line.startswith(("NETS ", "SPECIALNETS ", "PINS ", "COMPONENTS ")):
            section = line.split()[0]
        elif line.startswith("END "):
            section = None
        elif section == "NETS":
            text = line.strip()
            if text.startswith("- "):
                net = text.split()[1]
                lines_of.clear()
            m = entry.search(text)
            if m:
                x, y, what = int(m.group(1)), int(m.group(2)), m.group(3)
                if what == "(":
                    if m.group(5) not in ("*", str(y)):
                        continue              # a wrong-way jog: its y is not a track position
                    kind = "wire"
                else:
                    kind = "patch" if what == "RECT" else "via"
                phase = (y - offset) % pitch
                kinds[(kind, "on track" if phase == 0 else f"off track by {phase} nm")] += 1
                if phase:
                    off.append((net, kind, x, y, text))
            if re.search(r"\( -?\d+ -?\d+", text):
                lines_of[net].append(text)
            if text.endswith(";") and off and off[-1][0] == net:
                # the net is complete: keep its lines that touch an off-track point
                for i, item in enumerate(off):
                    if item[0] == net and len(item) == 5:
                        x, y, t = item[2], item[3], item[4]
                        near = [s for s in lines_of[net] if " M4 " not in s
                                and re.search(rf"\( ({x}|\*) ({y}|\*) \)", s)
                                and (f" {x} " in s) and (f" {y} " in s)]
                        off[i] = (*item, near)

print(f"M4 tracks: y = {offset} + {pitch} k nm")
for (kind, where), n in sorted(kinds.items()):
    print(f"M4 {kind:5} {where}: {n}")
points = collections.defaultdict(list)
for item in off:
    points[(item[2], item[3])].append(item)
print(f"off-track M4 points: {len(points)}")
for (x, y), items in sorted(points.items(), key=lambda kv: (kv[0][1], kv[0][0])):
    print(f"  ({x}, {y}) nm, y is {(y - offset) % pitch} nm past a track, net {items[0][0]}")
    for item in items:
        print(f"    {item[1]:5} {item[4]}")
    for s in sorted({s for item in items if len(item) == 6 for s in item[5]}):
        print(f"    other layers at this point: {s}")
