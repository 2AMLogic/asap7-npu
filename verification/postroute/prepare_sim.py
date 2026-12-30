"""Derive the simulation netlist and SDF from the routed pair, keeping every delay.

Icarus 13.0 cannot annotate a nonzero INTERCONNECT in two shapes, and klt
refuses both before the build (klayout-tools #11977, #11990). Each is
rewritten into a shape it can annotate:

* Two cell pins on one bit of an internal bus. The bit's pin connections move
  to a new scalar wire. The SDF names pins, so it does not change.
* A top-level input port bit that loads more than one cell pin, directly or
  through a one-bit assign. Each load with a nonzero delay is fed through its
  own zero-delay buffer (sim_portbuf.v), and that SDF entry's source becomes
  the buffer output. The delay values do not change. All such loads are
  buffered, not only the ones a single-port-file annotation rejects: the arcs
  onto aliased loads failed only in the full design.

The routed netlist is not edited; both outputs are simulation copies.
"""

import re

PORTBUF = "klt_sim_portbuf"
PREFIX = "klt_sim_"
ID = r"(?:\\\S+\s|[A-Za-z_][\w$]*)"
BIT = re.compile(rf"({ID})\s*\[(\d+)\]")
INSTANCE = re.compile(rf"^[ \t]*([A-Za-z_]\w*)\s+({ID})\s*\((\s*\..*?)\);", re.M | re.S)
PIN = re.compile(r"\.(\w+)\(\s*((?:\{[^}]*\}|[^()])*?)\s*\)(?=\s*(?:,|$))", re.S)
ENTRY = re.compile(r"^(\s*\(INTERCONNECT\s+)(\S+)(\s+)(\S+)(\s+\(.*)$")
NUMBER = re.compile(r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")
# An identifier and its select, if any. The first alternative consumes a pin
# name (.a), which is not a reference to a net.
REFERENCE = re.compile(rf"\.\s*{ID}|({ID})(\s*\[[^\]]*\])?")
DECLARATION = re.compile(rf"^\s*(?:wire|input|output|inout)\s+(?:\[\d+:\d+\]\s*)?{ID}\s*;", re.M)
CELL_OUTPUTS = {"Y", "Q", "QN", "CON", "SN", "H", "L"}


def name(identifier):
    return identifier.strip().removeprefix("\\")


def sdf_pin(token):
    """(instance, pin) of an SDF port path; instance is None for a top port."""
    plain = token.replace("\\", "")
    instance, dot, pin = plain.rpartition(".")
    # A dot inside brackets (g_row[0].g_col[0]) is part of the flat name and is
    # never the last one: the pin follows it.
    return (instance, pin) if dot else (None, plain)


def vector_reads(verilog):
    """Names referenced without a single-bit select."""
    return {
        name(ref[1])
        for ref in REFERENCE.finditer(verilog)
        if ref[1] and (ref[2] is None or ":" in ref[2])
    }


def is_nonzero(delays):
    return any(float(v) for v in NUMBER.findall(delays))


def prepare(netlist_text, sdf_lines):
    """Return (netlist_text, sdf_lines, stats)."""
    if PREFIX in netlist_text:
        raise ValueError(f"netlist already uses the {PREFIX} prefix")
    inputs = set()
    for match in re.finditer(r"^\s*input\s+\[(\d+):(\d+)\]\s+(\w+)\s*;", netlist_text, re.M):
        inputs.add(match[3])
    instances = {}  # name -> (order, cell, match, {pin: connection text})
    for order, match in enumerate(INSTANCE.finditer(netlist_text)):
        cell, identifier, body = match.groups()
        if cell == "module":
            continue
        pins = {p[1]: p[2] for p in PIN.finditer(body.strip())}
        instances[name(identifier)] = (order, cell, match, pins)

    def whole_bit(instance, pin):
        """The (net, index) a scalar standard-cell pin connects to, else None."""
        entry = instances.get(instance)
        if entry is None or entry[1] == "npu_sram_bank" or pin not in entry[3]:
            return None
        bit = BIT.fullmatch(entry[3][pin])
        return (name(bit[1]), int(bit[2])) if bit else None

    split = {}  # (net, index) -> scalar wire name
    buffers = []  # (buffer name, port bit, instance, pin)
    buffer_of = {}
    aliases = {}  # (net, index) -> the bit a one-bit assign copies it from
    for match in re.finditer(
        rf"^\s*assign\s+({ID})\s*\[(\d+)\]\s*=\s*({ID})\s*\[(\d+)\]\s*;", netlist_text, re.M
    ):
        aliases[name(match[1]), int(match[2])] = (name(match[3]), int(match[4]))

    def port_bit(connection):
        """The input port bit a pin connection reads, else None."""
        bit = BIT.fullmatch(connection)
        key = (name(bit[1]), int(bit[2])) if bit else None
        while key in aliases:
            key = aliases[key]
        return key if key and key[0] in inputs else None

    loads = {}  # input port bit -> number of cell pins it feeds
    for _order, _cell, _match, pins in instances.values():
        for connection in pins.values():
            if key := port_bit(connection):
                loads[key] = loads.get(key, 0) + 1

    out_sdf = []
    entries = moved = 0
    for line in sdf_lines:
        entry = ENTRY.match(line.rstrip("\n"))
        if entry and is_nonzero(entry[5]):
            source, sink = sdf_pin(entry[2]), sdf_pin(entry[4])
            if source[0] is not None and sink[0] is not None:
                a, b = whole_bit(*source), whole_bit(*sink)
                if a is not None and a == b and a[0] not in inputs:
                    split.setdefault(a, f"{PREFIX}bit{len(split)}")
                    entries += 1
            elif source[0] is None and sink[0] is not None:
                port = re.fullmatch(r"(\w+)\[(\d+)\]", source[1])
                key = (port[1], int(port[2])) if port else None
                entry_of = instances.get(sink[0])
                if (
                    entry_of
                    and entry_of[1] != "npu_sram_bank"
                    and loads.get(key, 0) > 1
                    and port_bit(entry_of[3].get(sink[1], "")) == key
                ):
                    label = f"{PREFIX}buf{len(buffers)}"
                    buffers.append((label, key, sink[0], sink[1]))
                    buffer_of[sink] = label
                    line = f"{entry[1]}{label}.Y{entry[3]}{entry[4]}{entry[5]}\n"
                    moved += 1
        out_sdf.append(line)

    # A bank concatenation that mixes scalar wires and bus bits loses the arcs
    # onto the bus bits, so a bus with one split bit that feeds a bank has all
    # of its cell-driven bits split.
    drivers = set()
    bank_nets = set()
    for _order, cell, match, pins in instances.values():
        if cell == "npu_sram_bank":
            bank_nets.update(name(bit[1]) for bit in BIT.finditer(match[0]))
            continue
        for pin, connection in pins.items():
            bit = BIT.fullmatch(connection)
            if bit and pin in CELL_OUTPUTS:
                drivers.add((name(bit[1]), int(bit[2])))
    undriven = set(split) - drivers
    if undriven:
        raise ValueError(f"split bit without a standard-cell driver: {sorted(undriven)[:5]}")
    split_nets = {net for net, _index in split}
    # Assigning a bit back keeps such a bank port driven, but Icarus then cannot
    # annotate the arcs onto it, so refuse here rather than an hour into vvp.
    for instance, (_order, cell, _match, pins) in instances.items():
        if cell == "npu_sram_bank":
            whole = split_nets & {net for c in pins.values() for net in vector_reads(c)}
            if whole:
                raise ValueError(
                    f"bank {instance} reads a whole or partial split bus: {sorted(whole)[:5]}"
                )
    widened = bank_nets & split_nets
    for key in sorted(drivers):
        if key[0] in widened:
            split.setdefault(key, f"{PREFIX}bit{len(split)}")

    # Rewrite the netlist: cell pin connections and bank concatenations take the
    # scalar wires. An assign that reads a split bit keeps it driven on the bus.
    def scalar(bit_match):
        return split.get((name(bit_match[1]), int(bit_match[2])))

    pieces, position, shared = [], 0, set()
    for instance, (_order, cell, match, pins) in instances.items():
        text = match[0]
        if cell != "npu_sram_bank":

            def replace(pin_match):
                pin = pin_match[1]
                if (instance, pin) in buffer_of:
                    return f".{pin}({buffer_of[instance, pin]}_y)"
                bit = BIT.fullmatch(pin_match[2])
                wire = bit and scalar(bit)
                return f".{pin}({wire})" if wire else pin_match[0]

            body = PIN.sub(replace, match[3].strip())
            if body != match[3].strip():
                start = match.start(3) - match.start()
                text = text[:start] + body + ");"
        else:
            text = BIT.sub(lambda bit: scalar(bit) or bit[0], text)
        pieces.append(netlist_text[position : match.start()])
        pieces.append(text)
        position = match.end()
    pieces.append(netlist_text[position:])
    text = "".join(pieces)

    for assign in re.finditer(r"^\s*assign\s.*?;", text, re.M | re.S):
        for bit in BIT.finditer(assign[0]):
            if scalar(bit):
                shared.add((name(bit[1]), int(bit[2])))

    # So does a read of the whole vector or of a part of it: it names no single
    # bit, so every split bit of that bus goes back.
    vectors = vector_reads(DECLARATION.sub("", text))
    shared.update(key for key in split if key[0] in vectors)

    # A split bit of an output port still has to drive the port.
    outputs = re.findall(r"^\s*output\s+\[\d+:\d+\]\s+(\w+)\s*;", netlist_text, re.M)
    shared.update(key for key in split if key[0] in outputs)

    extra = [f" wire {wire};" for wire in split.values()]
    for (net, index), wire in split.items():
        if (net, index) in shared:
            escaped = net if re.fullmatch(r"[A-Za-z_][\w$]*", net) else f"\\{net} "
            extra.append(f" assign {escaped}[{index}] = {wire};")
    for label, (port, index), _instance, _pin in buffers:
        extra.append(f" wire {label}_y;")
        extra.append(f" {PORTBUF} {label} (.A({port}[{index}]),\n    .Y({label}_y));")

    # Declarations and buffers go before the first instance: the buffers must be
    # elaborated ahead of the port bit's last load.
    first = INSTANCE.search(text)
    while first and first[1] == "module":
        first = INSTANCE.search(text, first.start() + 1)
    text = text[: first.start()] + "\n".join(extra) + "\n" + text[first.start() :] if extra else text

    stats = {
        "internal_bus_bits_split": len(split),
        "internal_bus_interconnects": entries,
        "split_bits_assigned_back_to_bus": len(shared),
        "port_buffers_added": len(buffers),
        "port_interconnects_resourced": moved,
    }
    return text, out_sdf, stats
