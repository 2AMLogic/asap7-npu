#!/usr/bin/env python3
"""prepare_sim.py keeps every delay: run its output under Icarus 13 and time it.

    python3 -I verification/postroute/tests/test_prepare_sim.py

The fixture has the shapes of the routed netlist that need a rewrite: an
internal bus bit between two cell pins, a bus that also feeds a bank port
through a concatenation, and fanned-out top-level input bits, one of them
read through an assign.
"""

import importlib.util
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("prepare_sim", HERE / "prepare_sim.py")
prepare_sim = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prepare_sim)

CELLS = r"""`timescale 1ns/1ps
module cell_buf(input A, output Y);
  buf (Y, A);
  specify (A => Y) = 0; endspecify
endmodule
module npu_sram_bank(input [1:0] a);
endmodule
"""

NETLIST = r"""module top(in, o0, o1, o2);
 input [1:0] in;
 output o0;
 output o1;
 output o2;
 wire [1:0] \n/b ;
 wire [1:0] w;
 cell_buf d0 (.A(in[0]),
    .Y(\n/b [0]));
 cell_buf d1 (.A(in[0]),
    .Y(\n/b [1]));
 npu_sram_bank k (.a({\n/b [1],
    \n/b [0]}));
 cell_buf c (.A(\n/b [1]),
    .Y(o0));
 cell_buf e (.A(in[1]),
    .Y(o1));
 cell_buf f (.A(in[1]),
    .Y(o2));
 cell_buf g (.A(w[1]),
    .Y());
 cell_buf h (.A(w[1]),
    .Y());
 assign w[1] = in[0];
endmodule
"""

DELAYS = [
    ("d1.Y", "c.A", "0.100"),
    ("d1.Y", "k.a[1]", "0.200"),
    ("d0.Y", "k.a[0]", "0.300"),
    ("in[1]", "e.A", "0.400"),
    ("in[1]", "f.A", "0.500"),
    ("in[0]", "g.A", "0.600"),
    ("in[0]", "h.A", "0.700"),
]

SDF = (
    '(DELAYFILE\n (SDFVERSION "3.0")\n (DIVIDER .)\n (TIMESCALE 1ns)\n'
    ' (CELL\n  (CELLTYPE "top")\n  (INSTANCE)\n  (DELAY\n   (ABSOLUTE\n'
    + "".join(f"    (INTERCONNECT {a} {b} ({t}:{t}:{t}))\n" for a, b, t in DELAYS)
    + "   )\n  )\n )\n)\n"
)

# Both inputs rise at 5 ns; each probe reports when its pin follows.
BENCH = r"""`timescale 1ns/1ps
module tb;
  reg [1:0] in = 0;
  wire o0, o1, o2;
  top u (.in(in), .o0(o0), .o1(o1), .o2(o2));
  initial begin $sdf_annotate("sim.sdf", u); #5 in = 3; end
  always @(posedge u.c.A) $display("c.A %0d", $realtime * 1000);
  always @(posedge u.k.a[1]) $display("k.a[1] %0d", $realtime * 1000);
  always @(posedge u.k.a[0]) $display("k.a[0] %0d", $realtime * 1000);
  always @(posedge u.e.A) $display("e.A %0d", $realtime * 1000);
  always @(posedge u.f.A) $display("f.A %0d", $realtime * 1000);
  always @(posedge u.g.A) $display("g.A %0d", $realtime * 1000);
  always @(posedge u.h.A) $display("h.A %0d", $realtime * 1000);
endmodule
"""


def simulate(files):
    """Build the Verilog files with the buffer model, run them, return the log."""
    with tempfile.TemporaryDirectory() as tmp:
        for name, text in files.items():
            (Path(tmp) / name).write_text(text)
        build = ["iverilog", "-g2012", "-gspecify", "-ginterconnect", "-o", "t.vvp"]
        build += [name for name in files if name.endswith(".v")] + [str(HERE / "sim_portbuf.v")]
        subprocess.run(build, cwd=tmp, check=True, capture_output=True, timeout=120)
        run = subprocess.run(
            ["vvp", "t.vvp"], cwd=tmp, check=True, capture_output=True, text=True, timeout=120
        )
    return run.stdout + run.stderr


class PrepareSim(unittest.TestCase):
    def setUp(self):
        self.netlist, self.sdf, self.stats = prepare_sim.prepare(
            NETLIST, SDF.splitlines(keepends=True)
        )

    def test_counts_and_delay_values(self):
        self.assertEqual(self.stats["internal_bus_bits_split"], 2)
        # in[1] feeds e and f; in[0] feeds d0, d1 and, through w[1], g and h.
        self.assertEqual(self.stats["port_buffers_added"], 4)
        before, after = SDF.splitlines(), "".join(self.sdf).splitlines()
        changed = [(a, b) for a, b in zip(before, after) if a != b]
        self.assertEqual(len(before), len(after))
        self.assertEqual(len(changed), 4)
        for index, (old, new) in enumerate(changed):
            self.assertEqual(new.split()[1], f"klt_sim_buf{index}.Y")
            self.assertEqual(old.split()[2:], new.split()[2:])

    def test_zero_delays_are_left_alone(self):
        zero = SDF
        for _source, _sink, value in DELAYS:
            zero = zero.replace(value, "0.000")
        netlist, lines, stats = prepare_sim.prepare(NETLIST, zero.splitlines(keepends=True))
        self.assertEqual(netlist, NETLIST)
        self.assertEqual("".join(lines), zero)
        self.assertEqual(set(stats.values()), {0})

    def test_split_output_bit_still_drives_the_port(self):
        netlist = """module top(a, y, z);
 input a;
 output [1:0] y;
 output z;
 cell_buf d (.A(a),
    .Y(y[0]));
 cell_buf c (.A(y[0]),
    .Y(z));
endmodule
"""
        lines = ["    (INTERCONNECT d.Y c.A (0.100:0.100:0.100))\n"]
        text, _lines, _stats = prepare_sim.prepare(netlist, lines)
        self.assertIn(".Y(klt_sim_bit0)", text)
        self.assertIn("assign y[0] = klt_sim_bit0;", text)

    def test_only_read_vectors_are_assigned_back(self):
        # Neither the declaration nor a pin that shares the bus's name reads it.
        self.assertEqual(self.stats["split_bits_assigned_back_to_bus"], 0)

    @unittest.skipUnless(shutil.which("iverilog"), "needs Icarus Verilog 13")
    def test_whole_vector_assign_keeps_its_driver_and_delay(self):
        lines = SDF.split("    (INTERCONNECT")[0] + (
            "    (INTERCONNECT d0.Y c.A (0.100:0.100:0.100))\n   )\n  )\n )\n)\n"
        )
        bench = """`timescale 1ns/1ps
module tb;
  reg in = 0;
  wire [1:0] o;
  top u (.in(in), .o(o));
  initial begin $sdf_annotate("sim.sdf", u); #5 in = 1; #5 $display("o %b", o); end
  always @(posedge u.c.A) $display("c.A %0d", $realtime * 1000);
endmodule
"""
        for read in ("bus", "bus[1:0]", "{bus}"):
            netlist = f"""module top(in, o);
 input in;
 output [1:0] o;
 wire [1:0] bus;
 cell_buf d0 (.A(in),
    .Y(bus[0]));
 cell_buf d1 (.A(in),
    .Y(bus[1]));
 cell_buf c (.A(bus[0]),
    .Y());
 assign o = {read};
endmodule
"""
            text, sdf, stats = prepare_sim.prepare(netlist, lines.splitlines(keepends=True))
            self.assertEqual(stats["split_bits_assigned_back_to_bus"], 1)
            output = simulate(
                {
                    "cells.v": CELLS,
                    "top.v": "`timescale 1ns/1ps\n" + text,
                    "tb.v": bench,
                    "sim.sdf": "".join(sdf),
                }
            )
            self.assertNotIn("intermodpath", output, read)
            self.assertIn("o 11", output, read)
            self.assertIn("c.A 5100", output, read)

    def test_whole_vector_bank_read_is_refused(self):
        lines = ["(INTERCONNECT d0.Y c.A (0.100:0.100:0.100))\n"]
        for read in ("bus", "bus[1:0]", "{bus}"):
            netlist = f"""module top(in);
 input in;
 wire [1:0] bus;
 cell_buf d0 (.A(in),
    .Y(bus[0]));
 cell_buf d1 (.A(in),
    .Y(bus[1]));
 npu_sram_bank k (.a({read}));
 cell_buf c (.A(bus[0]),
    .Y());
endmodule
"""
            with self.assertRaisesRegex(ValueError, "bank k reads"):
                prepare_sim.prepare(netlist, lines)

    @unittest.skipUnless(shutil.which("iverilog"), "needs Icarus Verilog 13")
    def test_icarus_applies_every_delay(self):
        output = simulate(
            {
                "cells.v": CELLS,
                "top.v": "`timescale 1ns/1ps\n" + self.netlist,
                "tb.v": BENCH,
                "sim.sdf": "".join(self.sdf),
            }
        )
        self.assertNotIn("intermodpath", output)
        arrivals = dict(line.split() for line in output.splitlines() if line[:2] in ("c.", "k.", "e.", "f.", "g.", "h."))
        # Picoseconds: the 5 ns edge plus each entry's delay.
        expected = {sink: str(5000 + round(float(t) * 1000)) for _source, sink, t in DELAYS}
        self.assertEqual(arrivals, expected, output)


if __name__ == "__main__":
    unittest.main()
