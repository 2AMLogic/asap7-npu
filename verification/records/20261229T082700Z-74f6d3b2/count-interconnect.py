#!/usr/bin/env python3
"""Count the probe's INTERCONNECT entries, with and without a vvp diagnostic.

    python3 -I count-interconnect.py <klt work directory>

<klt work directory> is the run's `.klt/functional-verification/`. Reads the
two annotate files, the renamed netlist there and failing-interconnects.txt
beside this script (the 24 refused entries of the safe file). The 4 refused
entries of the deferred file are its lines 221, 223, 225 and 227.

The sink count includes scalar pins and individual vector port bits wired
to a bit-select of a net whose escaped name contains "/".
"""
import re
import sys
from pathlib import Path

work = Path(sys.argv[1])
refused = {
    tuple(line.split()[1:3])
    for line in (Path(__file__).parent / "failing-interconnects.txt").read_text().splitlines()
    if line.startswith("INTERCONNECT")
}
DEFERRED_REFUSED_LINES = {221, 223, 225, 227}


def bit_sinks(netlist):
    bit_select = re.compile(r"\\\S+/\S+\s+\[\d+\]")
    sinks = set()
    for stmt in netlist.split(";"):
        head = re.search(r"(?:^|\n)\s*[A-Za-z_]\w*\s+(\\\S+|[A-Za-z_]\w*)\s*\(\s*\.", stmt)
        if head is None:
            continue
        instance = head.group(1).lstrip("\\")
        for pin, connection in re.findall(r"\.(\w+)\s*\(([^()]*)\)", stmt):
            connection = connection.strip()
            if bit_select.fullmatch(connection):
                sinks.add(f"{instance}.{pin}")
            elif connection.startswith("{") and connection.endswith("}"):
                # The bank ports run from [width-1] to [0]. Scalar nets
                # in a mixed address also occupy one position.
                elements = connection[1:-1].split(",")
                for index, element in enumerate(reversed(elements)):
                    if bit_select.fullmatch(element.strip()):
                        sinks.add(f"{instance}.{pin}[{index}]")
    return sinks


def has_divider(endpoint):
    return "\\/" in endpoint


netlist = (work / "klt_sdf_renamed_sources/0/npu_top_postroute.v").read_text()
on_bit = bit_sinks(netlist)
for name in ("klt_sdf_safe.sdf", "klt_sdf_deferred_bus_ports.sdf"):
    total = none = escaped = escaped_none = bit = bit_none = hit = 0
    with open(work / name) as handle:
        for number, line in enumerate(handle, 1):
            match = re.search(r"\(INTERCONNECT\s+(\S+)\s+(\S+)", line)
            if match is None:
                continue
            source, sink = match.groups()
            if name == "klt_sdf_safe.sdf":
                bad = (source, sink) in refused
            else:
                bad = number in DEFERRED_REFUSED_LINES
            total += 1
            hit += bad
            none += not bad
            if has_divider(source) or has_divider(sink):
                escaped += 1
                escaped_none += not bad
            if sink.replace("\\", "") in on_bit:
                bit += 1
                bit_none += not bad
    print(f"{name}: entries {total}, refused {hit}, no diagnostic {none}")
    print(f"  escaped divider at either end: {escaped}, no diagnostic {escaped_none}")
    print(f"  sink on a bit of an escaped-divider net: {bit}, no diagnostic {bit_none}")
