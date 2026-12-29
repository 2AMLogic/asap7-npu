"""Cross-check cell-index-launcher's indexed predicate against klt's own.

Fixed synthetic edge cases, then 15,000 seeded random multi-text cases, then
(when source files are given) the run's own sources: every library cell name
and a seeded sample of wrapper names from klt's parsed instance inventory of
`npu_top` (klt's predicate is the slow path, so the wrappers are sampled).
Any mismatch in any group gives exit 1.

    python check-cell-index.py <cell-index-launcher.py> [<netlist> <models>...]
"""
import importlib.util
import random
import sys
import time

spec = importlib.util.spec_from_file_location("cell_index_launcher", sys.argv[1])
L = importlib.util.module_from_spec(spec)
spec.loader.exec_module(L)
orig, indexed = L._orig, L._indexed


def check(texts, cells, label):
    bad = 0
    L._INDEX = None  # the index belongs to one set of texts
    for cell in cells:
        a, b = orig(cell, texts), indexed(cell, texts)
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
names = ["FOO", "BAR", "BAZ", "$FOO", "FOO$", "modulex", "FO", "FOO1"]
bad = 0
for i, text in enumerate(synthetic):
    bad += check([text], names, f"synthetic-{i}")
bad += check(synthetic, names, "synthetic-all")
bad += check([synthetic[0], synthetic[3], synthetic[11]], ["FOO", "BAZ"], "synthetic-multi-text")

# Random multi-text cases: one case is (1 to 3 texts, one cell name).
fragments = [
    "module", "endmodule", "FOO", "BAR", "FOO1", "$FOO", "modulex", " ", "\n",
    "(input a)", ";", "output y", "inout z", "specify", "endspecify", "//", "/*", "*/", '"',
]
rng = random.Random(82)
cases, random_bad, results = 15000, 0, {True: 0, False: 0}
for case in range(cases):
    texts = [
        " ".join(
            rng.choice(["module FOO", "module BAR", "endmodule", rng.choice(fragments)])
            + rng.choice(["", rng.choice(fragments)])
            for _ in range(rng.randint(0, 14))
        )
        for _ in range(rng.randint(1, 3))
    ]
    cell = rng.choice(["FOO", "BAR", "FOO1", "$FOO", "BAZ"])
    L._INDEX = None
    a, b = orig(cell, texts), indexed(cell, texts)
    results[a] += 1
    if a != b:
        random_bad += 1
        print(f"MISMATCH random case {case} {cell!r}: klt={a} indexed={b} {texts!r}")
print(f"random: {cases} cases (seed 82; klt true {results[True]}, false {results[False]}), {random_bad} mismatches")
bad += random_bad

if len(sys.argv) > 2:
    from klayout_tools.functional_verification_sdf import _find_gate_level_instances

    texts = [open(p, errors="replace").read() for p in sys.argv[2:]]
    cells = sorted({str(i["cell"]) for i in _find_gate_level_instances(texts, "npu_top")})
    lib = [c for c in cells if not c.startswith("klt_cond_wrap_")]
    wrappers = [c for c in cells if c.startswith("klt_cond_wrap_")]
    print(f"real: {len(cells)} distinct cells, {len(lib)} library, {len(wrappers)} wrappers")
    if not lib or not wrappers:
        sys.exit("real: the parsed inventory is incomplete")
    t = time.perf_counter()
    bad += check(texts, lib, "real-library")
    print(f"  klt predicate on {len(lib)} library cells: {time.perf_counter() - t:.1f}s")
    sample = random.Random(82).sample(wrappers, min(24, len(wrappers)))
    t = time.perf_counter()
    bad += check(texts, sample, "real-wrapper-sample")
    print(f"  klt predicate on {len(sample)} wrapper cells: {time.perf_counter() - t:.1f}s")
    L._INDEX = None
    t = time.perf_counter()
    for c in cells:
        indexed(c, texts)
    print(f"  indexed predicate on all {len(cells)} cells: {time.perf_counter() - t:.1f}s")

print(f"total mismatches: {bad}")
sys.exit(1 if bad else 0)
