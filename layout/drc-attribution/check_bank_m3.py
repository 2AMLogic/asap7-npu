"""Check decision 0011's pin overlay on the cell-exclusion route, in memory.

    uv run --no-project --with klayout==0.30.12 python -I layout/drc-attribution/check_bank_m3.py

This is an M3 geometry diagnostic for the recorded 8 x 8 block. It neither
writes a stream nor runs the full DRC deck. ASAP7 is a predictive PDK.
"""
import hashlib
import json
from pathlib import Path

import klayout.db as db

LAYOUT = Path(__file__).resolve().parents[1]
ROUTE = LAYOUT / "records/2027-01-01-cell-exclusion-asap7-n8"
STREAM = ROUTE / "npu_top.gds.gz"
LEF = LAYOUT / "macros/npu_sram_bank.lef"
REPORT = LAYOUT / "tool-scaling/2027-01-02-drc-8x8-flat-2.report.json"
DBU = 0.00025  # um


def placed_pins(layout):
    """Use only LEF pin metal and the actual bank transforms in the GDS."""
    digest = hashlib.sha256(LEF.read_bytes()).hexdigest()
    assert f"{digest}  ../../macros/{LEF.name}" in (ROUTE / "inputs.sha256").read_text().splitlines()
    lef = db.Layout()
    options = db.LoadLayoutOptions()
    options.lefdef_config.dbu = DBU
    options.lefdef_config.produce_obstructions = False
    options.lefdef_config.produce_lef_labels = False
    lef.read(str(LEF), options)
    bank = layout.cell("npu_sram_bank")
    assert bank.is_empty(), "expected an empty bank on the input layer"
    pins = db.Region(lef.cell(bank.name).shapes(lef.find_layer("M3.PIN")))
    assert lef.dbu == DBU and pins.count() == 123
    placed = db.Region()
    for parent in bank.each_parent_inst():
        inst = parent.child_inst()
        assert parent.parent_cell_index() == layout.top_cell().cell_index() and inst.size() == 1
        placed.insert(pins.transformed(inst.trans))
    assert placed.count() == placed.merged().count() == 492, "expected 123 M3 rectangles on each of four banks"
    return placed


def checks(metal):
    """Table 3.12.1 (08dba3ee), plus an unconditional 18 nm spacing check."""
    nm = round(0.001 / DBU)
    edges = metal.edges()
    cutoff = round(36.25 * nm)
    long_edges = edges.with_length(cutoff, None, False)
    short = edges.with_length(0, cutoff, False)
    tip = edges.with_length(24 * nm, cutoff, False)
    narrow = edges.with_length(0, 24 * nm, False)
    return {
        "M3.S.2": short.separation_check(long_edges, 25 * nm, False, db.Edges.Projection),
        "M3.S.5": tip.separation_check(narrow, 31 * nm, False, db.Edges.Projection),
        "M3.S.6": metal.space_check(20 * nm, False, db.Region.Euclidian, None, None, 1),
        "space_18nm": metal.space_check(18 * nm),
        "M3.W.1": metal.width_check(18 * nm),
    }


def main():
    report = json.loads(REPORT.read_text())
    with STREAM.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    assert report["provenance"]["input"]["content_hash"] == "sha256:" + digest
    layout = db.Layout()
    options = db.LoadLayoutOptions()
    options.layer_map = db.LayerMap()
    options.layer_map.map(db.LayerInfo(30, 0), 0)
    options.create_other_layers = False
    layout.read(str(STREAM), options)
    assert layout.dbu == DBU
    metal = db.Region(layout.top_cell().begin_shapes_rec(layout.find_layer(30, 0))).merged()
    pins = placed_pins(layout)
    print(f"KLayout {db.__version__} stream_sha256={digest}")
    print(f"dbu_um={layout.dbu} placed_M3_pin_rectangles={pins.count()}")
    before = checks(metal)
    after = checks((metal + pins).merged())
    for rule, pairs in before.items():
        print(f"{rule} before={pairs.count()} with_pins={after[rule].count()}")
        if rule == "space_18nm":
            assert pairs.count() == 0
        else:
            assert pairs.count() == report["rule_counts"].get(rule, 0), rule
            boxes = [v["bbox"] for v in report["violations"] if v["rule"] == rule]
            expected = [db.Box(b["left"], b["bottom"], b["right"], b["top"]) for b in boxes]
            assert sorted(p.bbox() for p in pairs.each()) == sorted(expected), rule
        assert after[rule].count() == 0, rule


if __name__ == "__main__":
    main()
