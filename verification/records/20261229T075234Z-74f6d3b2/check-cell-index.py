"""Cross-check cell-index-launcher's indexed predicate against klt's own.

Synthetic edge cases first, then the real post-run sources: every distinct
library cell name of the retyped netlist plus a sample of wrapper names
(klt's own predicate is the slow path, so the wrappers are sampled).
"""
import importlib.util
import random
import re
import sys
import time

spec = importlib.util.spec_from_file_location("cell_index_launcher", sys.argv[1])
L = importlib.util.module_from_spec(spec)
spec.loader.exec_module(L)
orig, indexed = L._orig, L._indexed


def check(texts, cells, label):
    bad = 0
    for cell in cells:
        a, b = orig(cell, texts), indexed(cell, texts)
        L._INDEX = None  # rebuild per call: no cross-texts caching assumed
        if a != b:
            bad += 1
            print(f"MISMATCH {label} {cell!r}: klt={a} indexed={b}")
    print(f"{label}: {len(cells)} cells, {bad} mismatches")
    return bad


synthetic = [
    'module FOO(input a);\nendmodule\n// module FOO(input a);\nendmodule\n',
    'module FOO (input a); /* output x */ endmodule module BAR output y; endmodule',
    'endmodule module FOO output z; endmodule',
    'module FOO(input a); wire "module BAZ endmodule"; endmodule module BAZ; endmodule',
    'module FOO;\nendmoduleFOO\nmodule FOO specify endmodule\n',
    'module FOO(input a); module FOO(input b); endmodule endmodule',
    'module FOO(input a); endmodule',  # EOS right after endmodule
    'module FOO (input a);\n// mention: endmodule not here\nspecify endspecify endmodule',
    'module $FOO(input a); endmodule',
    'module FOO$input a); endmodule',
    'module FOO\n(input a); endmodule',
    'module FOO(input a); output b; endmodule module FOO; endmodule',
    'module FOO;',  # no endmodule at all
    'modulex FOO; endmodule module FOO(input z); endmodule',
]
bad = check(synthetic, ["FOO", "BAR", "BAZ", "$FOO", "FOO$", "modulex", "FO", "FOO1"], "synthetic")
multi = check([synthetic[0], synthetic[3], synthetic[11]], ["FOO", "BAZ"], "synthetic-multi-text")

run = sys.argv[2]
texts = [open(p, errors="replace").read() for p in sys.argv[3:]]
netlist = texts[0]
cells = sorted(set(re.findall(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s+\\?[A-Za-z_][A-Za-z0-9_]*\s*\(", netlist, re.M)) - {"module", "wire", "input", "output", "inout", "assign", "reg"})
lib = [c for c in cells if not c.startswith("klt_cond_wrap_")]
wrappers = [c for c in cells if c.startswith("klt_cond_wrap_")]
print(f"real: {len(cells)} distinct cells, {len(lib)} library, {len(wrappers)} wrappers")
t = time.perf_counter()
bad += check(texts, lib, "real-library")
print(f"  klt predicate on {len(lib)} library cells: {time.perf_counter() - t:.1f}s")
random.seed(82)
sample = random.sample(wrappers, 24)
t = time.perf_counter()
bad += check(texts, sample, "real-wrapper-sample")
print(f"  klt predicate on {len(sample)} wrapper cells: {time.perf_counter() - t:.1f}s")
t = time.perf_counter()
for c in cells:
    indexed(c, texts)
print(f"  indexed predicate on all {len(cells)} cells: {time.perf_counter() - t:.1f}s")
sys.exit(1 if bad else 0)
