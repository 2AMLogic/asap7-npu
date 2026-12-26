#!/usr/bin/env python3
"""Check the SS export units and the verification runner without an EDA install."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


FLOW = Path(__file__).resolve().parents[1]
REPO = FLOW.parents[1]


def check_units():
    # OpenROAD interprets set_wire_rc in the command units active at each call.
    units = {}
    kinds = set()
    for line in (FLOW / "postroute-sdf.tcl").read_text().splitlines():
        words = line.split()
        if words and words[0] == "set_cmd_units":
            units.update(zip(words[1::2], words[2::2]))
        if words and words[0] == "set_wire_rc":
            assert units["-capacitance"] == "pF", units
            assert units["-resistance"] == "kohm", units
            assert words[2:] == ["-resistance", "$wire_r", "-capacitance", "$wire_c"]
            kinds.add(words[1])
    assert kinds == {"-signal", "-clock"}, kinds


def check_runner():
    # Run the real materializer in a disposable checkout with a stub klt.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        postroute = root / "verification/postroute"
        postroute.mkdir(parents=True)
        for name in ("run.sh", "functional-verification-request.json"):
            shutil.copy(REPO / "verification/postroute" / name, postroute)
        record = Path("layout/records/2026-12-26-pf-sta-postroute-n8")
        shutil.copytree(REPO / record, root / record)
        run = json.loads((root / record / "run.json").read_text())
        netlist = Path(run["route_record"]) / "npu_top_postroute.v"
        (root / netlist).parent.mkdir(parents=True)
        shutil.copy(REPO / netlist, root / netlist)
        stub = root / "klt"
        stub.write_text('#!/bin/bash\ncat "$2"\n')
        stub.chmod(0o755)
        env = {**os.environ, "KLT": str(stub), "TESTCASE": "test_workload_mm_smoke"}
        env.pop("SDF_RECORD", None)
        result = subprocess.run([postroute / "run.sh"], env=env, capture_output=True)
        assert result.returncode == 0, result.stderr
        assert json.loads(result.stdout)["testbench"]["testcase"] == env["TESTCASE"]

        # The runner must refuse a mismatched recorded stream before invoking klt.
        run["sdf"]["sha256_stream"] = "0" * 64
        (root / record / "run.json").write_text(json.dumps(run))
        result = subprocess.run([postroute / "run.sh"], env=env, capture_output=True)
        assert result.returncode != 0 and b"SHA-256 mismatch" in result.stderr
        assert not result.stdout


if __name__ == "__main__":
    check_units()
    check_runner()
    print("test-postroute-sdf: all checks passed")
