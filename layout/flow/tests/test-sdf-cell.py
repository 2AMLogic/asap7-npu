#!/usr/bin/env python3
"""Measure the routed clock buffer's rise delay with the shipped cell and Icarus."""
import gzip
import importlib.util
from pathlib import Path
import subprocess
import tempfile

REPO = Path(__file__).resolve().parents[3]
POSTROUTE = REPO / "verification/postroute"
ARCHIVE = REPO / "layout/records/2026-12-26-spef-sta-postroute-n8/npu_top_RVT_SS.sdf.gz"
spec = importlib.util.spec_from_file_location("materialize", POSTROUTE / "materialize.py")
materializer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(materializer)


def routed_buffer():
    # Take the header and one whole CELL from the routed archive.
    with gzip.open(ARCHIVE, "rt") as source:
        header = []
        for line in source:
            if line.strip() == "(CELL":
                break
            header.append(line)
        for line in source:
            if line == "  (INSTANCE clkbuf_0_clk)\n":
                return "".join(header + [" (CELL\n", celltype, line] +
                               list(cell_body(source)) + [")\n"])
            if line.startswith("  (CELLTYPE "):
                celltype = line
    raise AssertionError("missing routed clkbuf_0_clk")


def cell_body(source):
    for line in source:
        yield line
        if line == " )\n":
            return
    raise AssertionError("incomplete CELL")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        ps = root / "buffer.ps.sdf"
        ns = root / "buffer.ns.sdf"
        ps.write_text(routed_buffer())
        materializer.write_simulation_sdf(ps, ns)
        assert "(45.474:45.780:46.086)" in ps.read_text()
        (root / "tb.v").write_text("""`timescale 1ps/1ps
module tb;
    reg a = 0;
    wire y;
    BUFx4_ASAP7_75t_R clkbuf_0_clk (.A(a), .Y(y));
    initial begin
        $sdf_annotate("buffer.ns.sdf", tb);
        #100000;
        a = 1;
        @(posedge y);
        // 46.086 ps rounds to 50 ps at the cell's 10 ps precision.
        if ($time != 100050) $fatal(1, "rise delay %0d ps", $time - 100000);
        $display("clkbuf_0_clk rising delay = %0d ps", $time - 100000);
        $finish;
    end
    initial #200000 $fatal(1, "missing rising edge");
endmodule
""")
        model = POSTROUTE / "cells/asap7sc7p5t_INVBUF_RVT_TT_201020.v"
        subprocess.run(["iverilog", "-gspecify", "-Tmax", "-s", "tb", "-o", "sim",
                        model, "tb.v"], cwd=root, check=True)
        subprocess.run(["vvp", "sim"], cwd=root, check=True)


if __name__ == "__main__":
    main()
