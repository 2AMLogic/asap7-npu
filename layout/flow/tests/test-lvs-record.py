#!/usr/bin/env python3
"""Verify the deck-grid LVS evidence offline, including the post-route reference."""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import klayout.db as kdb

ROOT = Path(__file__).resolve().parents[3]
CASE = ROOT / "layout/lvs/2027-01-01-deck-grid"
ROUTE = ROOT / "layout/records/2027-01-01-deck-grid-asap7-n8"


def check_inputs():
    # Bind the historical run to its route even after item 2 moves again.
    rows = (CASE / "inputs.sha256").read_text().splitlines()
    pins = {name: digest for digest, name in (row.split("  ") for row in rows)}
    request = json.loads((CASE / "request.json").read_text())
    route = json.loads((ROUTE / "run.json").read_text())
    layout, reference = request["layout"], request["reference"]
    assert layout["deck"] == "asap7" and request["engine"] == "klayout"
    assert layout["top"] == reference["top"] == "npu_top"
    assert reference["form"] == "gate-level-verilog"
    for path, name in [(layout["file"], "npu_top.gds.gz"),
                       (reference["netlist"], "npu_top_postroute.v")]:
        assert (CASE / path).resolve() == ROUTE / name, path
        assert pins[path] == route["artifact_sha256"][name], name
    vendor, bank = reference["pin_order_files"]
    lef = "../../macros/npu_sram_bank.lef"
    assert vendor == "asap7sc7p5t_28_R.cdl"
    assert pins[vendor] == "444a08c16f5a44b4ec6f64e5ad4112d0dd8ca5a3fe5da7a7644e63f538bf681e"
    for name in (layout["file"], reference["netlist"], "request.json", bank, lef):
        assert hashlib.sha256((CASE / name).read_bytes()).hexdigest() == pins[name], name
    terminals = [row.split()[1] for row in (CASE / lef).read_text().splitlines()
                 if row.strip().startswith("PIN ")]
    stub = (CASE / bank).read_text().split(".SUBCKT npu_sram_bank")[1].split(".ENDS")[0]
    assert len(terminals) == 125 and stub.replace("+", " ").split() == terminals
    options = request["options"]
    assert options["power_connectivity"] is True and options["supply_nets"] == ["VDD", "VSS"]
    assert options["finfet_bulk"] == {"nmos": "VSS", "pmos": "VDD"}
    assert all(options[key] is True for key in ("normalize_stacks", "flatten_layout", "flatten_reference"))
    return pins[layout["file"]]


def check_placements():
    # Inventory only. Do not rename the cells or modify the LVS inputs.
    stream = kdb.Layout()
    stream.read(str(ROUTE / "npu_top.gds.gz"))
    top = stream.top_cell()
    assert top.name == "npu_top" and stream.dbu == 0.00025
    masters = Counter()
    vias = 0
    for inst in top.each_inst():
        name = inst.cell.name
        if name.startswith("VIA_"):
            vias += inst.size()
        else:
            masters[re.sub(r"\$VAR[0-9]+$", "", name)] += inst.size()
    assert vias == 782976
    assert masters.pop("FILLERxp5_ASAP7_75t_R") == 574026
    assert masters.pop("TAPCELL_ASAP7_75t_R") == 3480

    # This OpenROAD output has one module and one statement per instance.
    verilog = (ROUTE / "npu_top_postroute.v").read_text()
    reference = Counter(re.findall(r"^ (\S+) \S+ +\(", verilog, re.MULTILINE))
    assert sum(reference.values()) == verilog.count(");") - 1 == 81021
    assert reference["npu_sram_bank"] == 4
    assert masters == reference, (masters - reference, reference - masters)


def check_timeout(digest):
    path = ROOT / "layout/tool-scaling/2027-01-01-lvs-8x8-flat-1.json"
    record = json.loads(path.read_text())
    out = CASE / "flat"
    host = json.loads((out / "host.json").read_text())
    assert record["record_id"] == path.stem and record["mode"] == "flat"
    assert ROOT / record["layout"]["path"] == ROUTE / "npu_top.gds.gz"
    assert record["layout"]["sha256"] == digest
    assert record["deck"]["content_hash"] == "sha256:" + host["deck_sha256"]
    assert record["host"]["id"] == host["id"]
    assert record["klt_version"] == "klt " + host["klt_version"]
    assert record["klayout_version"] == host["klayout_version"]
    assert record["exit_code"] == int((out / "exit-code.txt").read_text()) == 124
    assert record["wall_seconds"] == float((out / "elapsed.txt").read_text()) >= 9000
    assert record["peak_rss_kib"] == int((out / "peak-rss.txt").read_text()) > 0
    assert record["limit_hit"] == {"timeout_s": 9000}
    assert record["outcome"] == "did_not_finish_timeout" and record["violations"] is None
    assert record["gap_issue"].startswith("https://github.com/2AMLogic/klayout-tools/issues/")
    assert ROOT / record["report"] == out / "stderr.txt"
    log = (out / "stderr.txt").read_text()
    assert "l2n_extract_netlist finished" in log
    traces = [line for line in log.splitlines() if line.startswith("trace +")]
    assert traces[-1].endswith("netlist.purge()")
    assert "device_extraction finished" not in log and not (out / "report.json.gz").exists()


if __name__ == "__main__":
    check_timeout(check_inputs())
    check_placements()
    print("PASS: deck-grid LVS inputs, master counts and timeout evidence")
