"""Throughput probe only (issue #82): give the 4,311 XOR/XNOR instances that
klt 0.10.14's #11246 wrapper refuses (escaped-slash INSTANCE names,
klayout-tools#11653) an unconditional IOPATH on each arc, so the request
passes klt's #9513 pre-build gate and a simulation can start.

The fold is the per-member maximum of the two COND entries on the same arc
(the two states of the other input). It is NOT the state-dependent delay the
wrapper carries for the other 15,232 instances, so a run on this file is a
timing approximation and is not evidence for T1 item 7. It exists to
measure simulation throughput on a correct-unit, nonzero-wire-delay SDF.

Usage: fold-refused-cond.py <simulation.ns.sdf> <error.json> <output.sdf>
  error.json is klt's refusal of the unfolded file; its
  error.sdf.cond_wrapper_uncovered names the instances to fold.
"""

import hashlib
import json
import re
import sys

TRIPLE = re.compile(r"\(([-+.0-9:eE]+):([-+.0-9:eE]+):([-+.0-9:eE]+)\)")
COND_IOPATH = re.compile(
    r"\(COND ([^()]+?)\s*\n\s*\(IOPATH (\w+) (\w+) "
    r"\(([-+.0-9:eE]+):([-+.0-9:eE]+):([-+.0-9:eE]+)\) "
    r"\(([-+.0-9:eE]+):([-+.0-9:eE]+):([-+.0-9:eE]+)\)\)"
)
CELL = re.compile(r'\(CELL\s*\n\s*\(CELLTYPE "([^"]+)"\)\s*\n\s*\(INSTANCE ([^)]*)\)')


def fold(source, error, output):
    refused = {u["instance"] for u in json.load(open(error))["error"]["sdf"]["cond_wrapper_uncovered"]}
    text = open(source).read()
    hits = list(CELL.finditer(text))
    edits = []
    folded = {}
    for n, m in enumerate(hits):
        if m.group(2) not in refused:
            continue
        end = hits[n + 1].start() if n + 1 < len(hits) else len(text)
        body = text[m.start():end]
        arcs = {}
        for c in COND_IOPATH.finditer(body):
            vals = [float(v) for v in c.groups()[3:]]
            arcs.setdefault((c.group(2), c.group(3)), []).append(vals)
        lines = []
        for (a, b), entries in sorted(arcs.items()):
            if len(entries) != 2:
                sys.exit(f"{m.group(2)}: arc {a}->{b} has {len(entries)} COND entries, not 2")
            per = [format(max(e[i] for e in entries), "f") for i in range(6)]
            lines.append(f"    (IOPATH {a} {b} ({per[0]}:{per[1]}:{per[2]}) ({per[3]}:{per[4]}:{per[5]}))\n")
        if not lines:
            sys.exit(f"{m.group(2)}: no COND IOPATH found")
        at = body.index("(ABSOLUTE\n") + len("(ABSOLUTE\n")
        edits.append((m.start() + at, "".join(lines)))
        folded[m.group(1)] = folded.get(m.group(1), 0) + 1
    if len(edits) != len(refused):
        sys.exit(f"folded {len(edits)} cells, {len(refused)} refused")
    parts, cursor = [], 0
    for pos, ins in edits:
        parts.append(text[cursor:pos]); parts.append(ins); cursor = pos
    parts.append(text[cursor:])
    out = "".join(parts)
    with open(output, "w") as h:
        h.write(out)
    print(json.dumps({
        "folded_cells": len(edits),
        "folded_by_celltype": folded,
        "arcs_per_cell": 2,
        "rule": "per-member max of the two COND entries on the same from/to",
        "source_sha256": hashlib.sha256(text.encode()).hexdigest(),
        "output_sha256": hashlib.sha256(out.encode()).hexdigest(),
    }, indent=2))


if __name__ == "__main__":
    fold(*sys.argv[1:4])
