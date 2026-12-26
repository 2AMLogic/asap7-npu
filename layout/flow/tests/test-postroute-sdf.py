#!/usr/bin/env python3
"""Check the SS export's inputs and the verification runner without an EDA install."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


FLOW = Path(__file__).resolve().parents[1]
REPO = FLOW.parents[1]
ROUTE = Path("layout/records/2026-12-08-asap7-n8")


def check_parasitics():
    # The export times the routed interconnect, never a fresh estimate.
    words = [l.split()[0] for l in (FLOW / "postroute-sdf.tcl").read_text().splitlines() if l.split()]
    assert "read_spef" in words
    assert not {"global_route", "estimate_parasitics", "set_wire_rc"} & set(words)


def check_route_digests():
    # A DEF or netlist differing from the route's run.json stops the export
    # before the PDK root is built or OpenROAD runs.
    for bad in ("npu_top.def.gz", "npu_top_postroute.v"):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "layout/flow").mkdir(parents=True)
            shutil.copy(FLOW / "postroute-sdf.sh", root / "layout/flow")
            (root / ROUTE).mkdir(parents=True)
            for name in ("run.json", "npu_top.def.gz", "npu_top_postroute.v"):
                shutil.copy(REPO / ROUTE / name, root / ROUTE)
            (root / ROUTE / bad).write_bytes(b"not the routed artifact\n")
            result = subprocess.run(
                [root / "layout/flow/postroute-sdf.sh"], capture_output=True,
                env={**os.environ, "PDK_ROOT": str(root / "pdk"), "RECORD_DATE": "test"})
            assert result.returncode != 0, result.stdout
            assert b"SHA-256 mismatch" in result.stderr and bad.encode() in result.stderr, result.stderr
            assert not (root / "pdk").exists()
            assert not (root / "layout/flow/postroute-sdf-work").exists()


def check_runner():
    # Run the real materializer in a disposable checkout with a stub klt.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        postroute = root / "verification/postroute"
        postroute.mkdir(parents=True)
        for name in ("run.sh", "functional-verification-request.json"):
            shutil.copy(REPO / "verification/postroute" / name, postroute)
        record = Path("layout/records/2026-12-26-spef-sta-postroute-n8")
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
        probe = json.loads(result.stdout)
        assert probe["testbench"]["testcase"] == env["TESTCASE"]

        # A second run over another record must leave the first run's SDF alone.
        other = Path("layout/records/2026-12-26-pf-sta-postroute-n8")
        shutil.copytree(REPO / other, root / other)
        full_env = {k: v for k, v in env.items() if k != "TESTCASE"}
        result = subprocess.run([postroute / "run.sh"], capture_output=True,
                                env={**full_env, "SDF_RECORD": str(other)})
        assert result.returncode == 0, result.stderr
        full = json.loads(result.stdout)
        first, second = (Path(r["options"]["sdf"]["file"]) for r in (probe, full))
        assert first.parent != second.parent
        assert hashlib.sha256(first.read_bytes()).hexdigest() == run["sdf"]["sha256_stream"]

        # The runner must refuse a mismatched recorded stream before invoking klt.
        run["sdf"]["sha256_stream"] = "0" * 64
        (root / record / "run.json").write_text(json.dumps(run))
        result = subprocess.run([postroute / "run.sh"], env=env, capture_output=True)
        assert result.returncode != 0 and b"SHA-256 mismatch" in result.stderr
        assert not result.stdout


if __name__ == "__main__":
    check_parasitics()
    check_route_digests()
    check_runner()
    print("test-postroute-sdf: all checks passed")
