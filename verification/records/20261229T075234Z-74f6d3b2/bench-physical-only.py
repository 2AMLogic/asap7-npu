"""Microbenchmark: _collect_sdf_physical_only_instances against the number of
per-instance wrapper modules (synthetic, generic)."""
import importlib.util
import sys
import time

spec = importlib.util.spec_from_file_location("L", sys.argv[1])
L = importlib.util.module_from_spec(spec)
spec.loader.exec_module(L)
from klayout_tools import functional_verification_sdf as sdf  # noqa: E402

L.sdf._sdf_cell_model_is_physical_only = L._orig  # the pin's own predicate


def synth(n_wrap, filler_instances):
    """A flat top with `filler_instances` ordinary instances of a few library
    cells plus `n_wrap` instances each of its own wrapper module; a library
    model file; and a wrappers file with one `specify`-bearing module per
    wrapper."""
    lib = ["INVx1", "NAND2x1", "DFFHQNx1"]
    top = ["module top (a, z);", " input a;", " output z;", "wire [63:0] w;"]
    for i in range(filler_instances):
        top.append(f"  {lib[i % 3]} u_fill_{i} (.a(w[{i % 64}]), .z(w[{(i + 1) % 64}]));")
    for i in range(n_wrap):
        top.append(f"  klt_cond_wrap_LIB_u_w_{i} u_w_{i} (.a(w[0]), .z(w[1]));")
    top.append("endmodule")
    models = ["module INVx1 (input a, output z); specify (a => z) = (1, 2); endspecify endmodule",
              "module NAND2x1 (input a, output z); specify (a => z) = (1, 2); endspecify endmodule",
              "module DFFHQNx1 (input a, output z); specify (a => z) = (1, 2); endspecify endmodule"]
    wraps = [f"module klt_cond_wrap_LIB_u_w_{i} (input a, output z); timeunit 1ns; timeprecision 1fs; "
             f"specify if (a) (a => z) = (0.1, 0.2); endspecify endmodule" for i in range(n_wrap)]
    return "\n".join(top), "\n".join(models), "\n".join(wraps)


import os  # noqa: E402
import tempfile  # noqa: E402

d = tempfile.mkdtemp()
print("n_wrap filler top_MB wrap_MB  collect_s")
for n_wrap, filler in [(100, 20000), (200, 20000), (400, 20000), (100, 80000)]:
    top, models, wraps = synth(n_wrap, filler)
    paths = []
    for name, text in (("top.v", top), ("cells.v", models), ("wrappers.v", wraps)):
        p = os.path.join(d, f"{n_wrap}_{filler}_{name}")
        open(p, "w").write(text)
        paths.append(p)
    # Fixture check, outside the timed region (the collector reads and
    # parses the same files again itself).
    inst = sdf._find_gate_level_instances(sdf._read_verilog_source_texts(paths), "top")
    assert len(inst) == filler + n_wrap, len(inst)
    t = time.perf_counter()
    names = sdf._collect_sdf_physical_only_instances(paths, "top")
    dt = time.perf_counter() - t
    assert not names, names
    print(f"{n_wrap:7d} {filler:7d} {len(top)/1e6:6.1f} {len(wraps)/1e6:6.1f} {dt:9.2f}")
