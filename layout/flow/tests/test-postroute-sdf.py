#!/usr/bin/env python3
"""Check the SS export's inputs and the verification runner without an EDA install."""

import gzip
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


def prepare_runner(root):
    postroute = root / "verification/postroute"
    postroute.mkdir(parents=True)
    for name in ("run.sh", "materialize.py", "functional-verification-request.json"):
        shutil.copy(REPO / "verification/postroute" / name, postroute)
    stub = root / "klt"
    stub.write_text('#!/bin/sh\ncat "$2"\n')
    stub.chmod(0o755)
    return postroute / "run.sh", {**os.environ, "KLT": str(stub)}


def check_runner():
    # Run the real materializer in a disposable checkout with a stub klt.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        runner, env = prepare_runner(root)
        record = Path("layout/records/2026-12-26-spef-sta-postroute-n8")
        shutil.copytree(REPO / record, root / record)
        run = json.loads((root / record / "run.json").read_text())
        netlist = Path(run["route_record"]) / "npu_top_postroute.v"
        (root / netlist).parent.mkdir(parents=True)
        shutil.copy(REPO / netlist, root / netlist)
        env["TESTCASE"] = "test_workload_mm_smoke"
        env.pop("SDF_RECORD", None)
        result = subprocess.run([runner], env=env, capture_output=True)
        assert result.returncode == 0, result.stderr
        probe = json.loads(result.stdout)
        assert probe["testbench"]["testcase"] == env["TESTCASE"]

        first = Path(probe["options"]["sdf"]["file"])
        first_digest = hashlib.sha256(first.read_bytes()).hexdigest()
        assert (first.parent / "simulation.ns.sdf.sha256").read_text() == f"{first_digest}  {first.name}\n"
        assert hashlib.sha256((first.parent / "export.sdf").read_bytes()).hexdigest() == run["sdf"]["sha256_stream"]

        # A second run over another record must leave the first run's SDF alone.
        other = Path("layout/records/2026-12-26-pf-sta-postroute-n8")
        shutil.copytree(REPO / other, root / other)
        full_env = {k: v for k, v in env.items() if k != "TESTCASE"}
        result = subprocess.run([runner], capture_output=True,
                                env={**full_env, "SDF_RECORD": str(other)})
        assert result.returncode == 0, result.stderr
        full = json.loads(result.stdout)
        second = Path(full["options"]["sdf"]["file"])
        assert first.parent != second.parent
        assert hashlib.sha256(first.read_bytes()).hexdigest() == first_digest

        # The runner must refuse a mismatched recorded stream before invoking klt.
        run["sdf"]["sha256_stream"] = "0" * 64
        (root / record / "run.json").write_text(json.dumps(run))
        result = subprocess.run([runner], env=env, capture_output=True)
        assert result.returncode != 0 and b"SHA-256 mismatch" in result.stderr
        assert not result.stdout


# A small OpenSTA-shaped stream exercises wire, conditional cell and signed
# timing-check delays. Keep the PVT fields and indexed ports in the comparison.
PS = """(DELAYFILE
 (VOLTAGE 0.630::0.630)
 (TEMPERATURE 100.000::100.000)
 (TIMESCALE 1ps)
 (CELL
  (CELLTYPE "example")
  (INSTANCE)
  (DELAY (ABSOLUTE
    (INTERCONNECT bus[10] flop.D (1::3) (6))
    (COND (~A & B)
     (IOPATH C Y (45.474:45.780:46.086) (7:8:9)))))
  (TIMINGCHECK
    (HOLD (posedge D) (posedge CLK) (-6.168:-7.313:-8.457)))))
"""


def check_round_trip():
    """Carry a selected route from the exporter through the real materializer."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        # Only OpenROAD and klt are stand-ins. The exporter still verifies the
        # route/SPEF and writes its normal inventory and run.json, whose timing
        # comes from the shared parser (record_common.py) like every record.
        flow = root / "layout/flow"
        flow.mkdir(parents=True)
        for name in ("postroute-sdf.sh", "postroute-sdf.tcl", "record_common.py"):
            shutil.copy(FLOW / name, flow)
        pdk = root / "pdk/asap7"
        view = pdk / "asap7sc7p5t_28/views"
        view.mkdir(parents=True)
        (pdk / "klt-pdk.json").write_text('{"corner":"RVT_SS"}')
        for name in ("asap7_tech_1x.lef", "asap7sc7p5t_28_R.lef"):
            (view / name).touch()
        lib = view.parent / "lib"
        lib.mkdir()
        for i in range(5):
            (lib / f"fixture_RVT_SS_{i}.lib").write_text("library (ss) {\n  cell (test) {}\n}\n")
        macro = root / "layout/macros/npu_sram_bank.lef"
        macro.parent.mkdir()
        macro.touch()

        route = root / ROUTE
        route.mkdir(parents=True)
        design = gzip.compress(b"design", mtime=0)
        (route / "npu_top.def.gz").write_bytes(design)
        (route / "npu_top_postroute.v").write_text("module npu_top; endmodule\n")
        artifacts = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in route.iterdir()}
        (route / "run.json").write_text(json.dumps({"artifact_sha256": artifacts}))
        (route / "request.json").write_text('{"constraints":{"clock_period_ns":2}}')
        rerun = ROUTE.with_name("2026-12-08-rerun-asap7-n8")
        shutil.copytree(route, root / rerun)

        spef = root / "layout/records/spef"
        (spef / "spef-derivation").mkdir(parents=True)
        (spef / "npu_top.spef.gz").write_bytes(gzip.compress(b"spef"))
        (spef / "inputs.sha256").write_text(f"{artifacts['npu_top.def.gz']}  {ROUTE}/npu_top.def.gz\n")
        (spef / "spef-derivation/determinism.txt").write_text(
            f"without *DATE: {hashlib.sha256(b'spef').hexdigest()}\n")

        (root / "example.sdf").write_text(PS)
        openroad = root / "openroad"
        openroad.write_text('#!/bin/sh\nif [ "$1" = "-version" ]; then echo fixture; exit; fi\n'
                            'cp example.sdf "$OPENROAD_SDF_OUT" && echo slack > "$OPENROAD_SDF_RPT"\n')
        openroad.chmod(0o755)
        runner, env = prepare_runner(root)
        env.update(PATH=f"{root}:{os.environ['PATH']}", PDK_ROOT=str(pdk.parent),
                   SPEF_RECORD="./layout/records/spef")

        for i, spelling in enumerate((str(ROUTE), f"./{ROUTE}", f"./{rerun}")):
            subprocess.run([flow / "postroute-sdf.sh", spelling], check=True,
                           env={**env, "RECORD_DATE": f"test-{i}"}, stdout=subprocess.DEVNULL)
            exported = root / f"layout/records/test-{i}-sta-postroute-n8"
            record = json.loads((exported / "run.json").read_text())
            selected = Path(spelling) / "npu_top_postroute.v"
            assert record["route_record"] == str(selected.parent)
            assert record["route_record_sha256"][str(selected)] == artifacts[selected.name]
            # GNU time measured the stand-in OpenROAD on the host: the record
            # carries that peak, says the containerized engine's is not it, and
            # inventories the shared parser its record step ran.
            assert type(record["peak_rss_kib"]) is int and record["peak_rss_kib"] > 0, record
            assert type(record["wall_seconds"]) is float and record["wall_seconds"] >= 0, record
            assert "unmeasured" in record["peak_rss_note"], record
            parser = hashlib.sha256((FLOW / "record_common.py").read_bytes()).hexdigest()
            assert f"{parser}  layout/flow/record_common.py\n" in (exported / "inputs.sha256").read_text()
            invocation = {**env, "SDF_RECORD": str(exported)}
            result = subprocess.run([runner], env=invocation, capture_output=True, check=True)
            request = json.loads(result.stdout)
            assert Path(request["sources"][0]) == root / selected
            actual = Path(request["options"]["sdf"]["file"]).read_text()
            expected = (PS.replace("1ps", "1ns").replace("(1::3)", "(0.001::0.003)")
                        .replace("(6)", "(0.006)")
                        .replace("45.474:45.780:46.086", "0.045474:0.045780:0.046086")
                        .replace("(7:8:9)", "(0.007:0.008:0.009)")
                        .replace("-6.168:-7.313:-8.457", "-0.006168:-0.007313:-0.008457"))
            assert actual == expected, actual

        # Leave the default route intact and corrupt only the selected rerun.
        (root / rerun / "npu_top_postroute.v").write_text("stale netlist")
        result = subprocess.run([runner], env=invocation, capture_output=True)
        assert result.returncode != 0 and b"SHA-256 mismatch" in result.stderr and not result.stdout


if __name__ == "__main__":
    check_parasitics()
    check_route_digests()
    check_round_trip()
    check_runner()
    print("test-postroute-sdf: all checks passed")
