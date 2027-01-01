#!/usr/bin/env python3
"""Run with python3 -I layout/flow/tests/test-prep-ties.py (requires Yosys)."""
from pathlib import Path
import subprocess
import tempfile

PREP = Path(__file__).resolve().parents[1] / "prep-netlist.sh"

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    libdir = root / "pdk/asap7/asap7sc7p5t_28/lib"
    libdir.mkdir(parents=True)
    lib = libdir / "cells_RVT_TT_test.lib"
    lib.write_text("""\
library(test) {
  cell(TIEHIx1_ASAP7_75t_R) { pin(H) { direction: output; function: "1"; } }
  cell(TIELOx1_ASAP7_75t_R) { pin(L) { direction: output; function: "0"; } }
  cell(BUF) {
    pin(A) { direction: input; }
    pin(Y) { direction: output; function: "A"; }
  }
}
""")
    # A root prepared for multi-corner STA also holds SS and FF Liberty.
    for corner in ("SS", "FF"):
        (libdir / f"cells_RVT_{corner}_test.lib").write_text(lib.read_text())
    (root / "in.v").write_text("""\
module npu_top(input a, output flag, output data);
  wire [3:0] address = {2'b11, 1'b0, a};
  wire [3:0] address_alias = address;
  BUF live(.A(address_alias[1]), .Y(flag));

  wire [3:0] partial;
  BUF src(.A(address_alias[0]), .Y(partial[0]));
  assign partial[3:2] = {2{partial[1]}};
  BUF dst(.A(partial[0]), .Y(data));
endmodule
""")
    subprocess.run([PREP, "in.v", "pdk", "out"], cwd=root, check=True)
    recipe = (root / "out/tie.ys").read_text().splitlines()
    reads = [line for line in recipe if line.startswith("read_liberty ")]
    expected = [f"read_liberty -lib pdk/{lib.relative_to(root / 'pdk')}"]
    assert reads == expected, f"prep must read only TT Liberty, got {reads}"

    # Re-read the emitted Verilog. Exposing its surviving wires makes check
    # see a floating alias even when it feeds only another unused slice.
    (root / "check.ys").write_text(f"""\
read_liberty "{lib}"
read_verilog out/npu_top_pnr.v
hierarchy -check -top npu_top
select -assert-count 1 npu_top/t:TIELOx1_ASAP7_75t_R
expose npu_top/w:*
check -assert
flatten
sat -verify -set a 0 -prove data 0 -prove flag 0 npu_top
sat -verify -set a 1 -prove data 1 -prove flag 0 npu_top
""")
    subprocess.run(["yosys", "-q", "check.ys"], cwd=root, check=True)
    print("test-prep-ties: driven aliases and output values verified")
