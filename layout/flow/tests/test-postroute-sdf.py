#!/usr/bin/env python3
"""Check the SS export's inputs and the verification runner without an EDA install."""

import binascii
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch


FLOW = Path(__file__).resolve().parents[1]
REPO = FLOW.parents[1]
sys.path.insert(0, str(FLOW))  # python3 -I omits the script directory
from spef_common import unpack_spef

ROUTE = Path("layout/records/2026-12-08-asap7-n8")
SPEF_RECORD = Path("layout/records/2026-12-26-sta-postroute-asap7-n8")
EXPORT = (b"*DATE",)  # what the export drops; STA replay drops (b"*DATE ", b"*DATE\t")
FLOW_FILES = ("postroute-sdf.sh", "postroute-sdf.tcl", "record_common.py", "spef_common.py")


def check_parasitics():
    # The export times the routed interconnect, never a fresh estimate.
    words = [l.split()[0] for l in (FLOW / "postroute-sdf.tcl").read_text().splitlines() if l.split()]
    assert "read_spef" in words
    assert not {"global_route", "estimate_parasitics", "set_wire_rc"} & set(words)


def check_route_digests():
    # Each artifact needs a matching pin before PDK setup or OpenROAD.
    for bad in ("npu_top.def.gz", "npu_top_postroute.v"):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "layout/flow").mkdir(parents=True)
            for name in FLOW_FILES:
                shutil.copy(FLOW / name, root / "layout/flow")
            (root / ROUTE).mkdir(parents=True)
            for name in ("run.json", "npu_top.def.gz", "npu_top_postroute.v"):
                shutil.copy(REPO / ROUTE / name, root / ROUTE)

            def refused():
                result = subprocess.run(
                    [root / "layout/flow/postroute-sdf.sh"], capture_output=True,
                    env={**os.environ, "PDK_ROOT": str(root / "pdk"), "RECORD_DATE": "test"})
                assert result.returncode != 0, result.stdout
                expected = f"SHA-256 mismatch against {ROUTE}/run.json: {ROUTE / bad}"
                assert expected.encode() in result.stderr, result.stderr
                assert not (root / "pdk").exists()
                assert not (root / "layout/flow/postroute-sdf-work").exists()

            run_json = root / ROUTE / "run.json"
            record = json.loads(run_json.read_text())
            del record["artifact_sha256"][bad]
            run_json.write_text(json.dumps(record))
            refused()
            shutil.copy(REPO / ROUTE / "run.json", run_json)
            (root / ROUTE / bad).write_bytes(b"not the routed artifact\n")
            refused()


def prepare_runner(root):
    postroute = root / "verification/postroute"
    postroute.mkdir(parents=True)
    for name in ("run.sh", "materialize.py", "prepare_sim.py", "sim_portbuf.v",
                 "functional-verification-request.json"):
        shutil.copy(REPO / "verification/postroute" / name, postroute)
    stub = root / "klt"
    stub.write_text('#!/bin/sh\ncat "$2"\n')
    stub.chmod(0o755)
    return postroute / "run.sh", {**os.environ, "KLT": str(stub)}


def check_simulation_inputs(request, netlist_digest):
    """The two files klt is handed hash to what simulation-inputs.json records,
    and were derived from the selected netlist and the checksummed ns SDF."""
    netlist = Path(request["sources"][0])
    sdf = Path(request["options"]["sdf"]["file"])
    assert netlist.parent == sdf.parent
    manifest = json.loads((sdf.parent / "simulation-inputs.json").read_text())
    digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    assert manifest["outputs"] == {p.name: digest(p) for p in (netlist, sdf)}, manifest
    intermediate = sdf.parent / "simulation.ns.sdf"
    assert manifest["inputs"] == {"npu_top_postroute.v": netlist_digest,
                                  intermediate.name: digest(intermediate)}, manifest
    sidecar = (sdf.parent / "simulation.ns.sdf.sha256").read_text()
    assert sidecar == f"{digest(intermediate)}  {intermediate.name}\n"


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
        check_simulation_inputs(probe, hashlib.sha256((root / netlist).read_bytes()).hexdigest())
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
        # The refusal names the expanded stream, and precedes its conversion.
        refused = Path(re.search(r"run directory (.+)", result.stderr.decode())[1])
        assert f"SHA-256 mismatch: {refused / 'export.sdf'}" in result.stderr.decode(), result.stderr
        assert not (refused / "simulation.ns.sdf").exists()


def check_digest_reuse():
    """One read of the ns SDF feeds its sidecar and the manifest's input
    entry, and the sidecar is written before the rewrite can fail."""
    spec = importlib.util.spec_from_file_location(
        "materialize", REPO / "verification/postroute/materialize.py")
    materializer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(materializer)
    digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        route = root / "route"
        route.mkdir()
        netlist = route / "npu_top_postroute.v"
        netlist.write_text("module npu_top; endmodule\n")
        record = root / "record"
        record.mkdir()
        archive = record / "npu_top_RVT_SS.sdf.gz"
        archive.write_bytes(gzip.compress(PS.encode(), mtime=0))
        (record / "run.json").write_text(json.dumps({
            "route_record": str(route),
            "route_record_sha256": {str(netlist): digest(netlist)},
            "sdf": {"file": archive.name, "sha256_gz": digest(archive),
                    "sha256_stream": hashlib.sha256(PS.encode()).hexdigest()},
        }))
        output = root / "run" / "request.json"
        output.parent.mkdir()
        routed_sdf = output.parent / "simulation.ns.sdf"
        sidecar = routed_sdf.with_suffix(".sdf.sha256")

        def materialize():
            hashed = []
            real = materializer.digest
            with patch.object(materializer, "digest",
                              side_effect=lambda p: hashed.append(p) or real(p)):
                materializer.materialize(record, output, "")
            return hashed

        hashed = materialize()
        assert hashed.count(routed_sdf) == 1, hashed
        expected = digest(routed_sdf)
        assert sidecar.read_text() == f"{expected}  {routed_sdf.name}\n"
        check_simulation_inputs(json.loads(output.read_text()), digest(netlist))

        sidecar.unlink()
        with patch.object(materializer, "load_prepare_sim", side_effect=RuntimeError("rewrite refused")):
            try:
                materialize()
            except RuntimeError:
                pass
            else:
                raise AssertionError("a failed rewrite must propagate")
        assert sidecar.read_text() == f"{expected}  {routed_sdf.name}\n"
        print("ok   the ns SDF is hashed once for its sidecar and the manifest, before the rewrite")


def check_interconnect_sinks():
    # The routed bank 3 address mixes escaped bit-selects with scalar nets.
    # Bit 7 selects the bus, while bits 9 and 5 are scalar buffer outputs.
    counter = REPO / "verification/records/20261229T082700Z-74f6d3b2/count-interconnect.py"
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        sources = work / "klt_sdf_renamed_sources/0"
        sources.mkdir(parents=True)
        shutil.copy(REPO / ROUTE / "npu_top_postroute.v", sources)
        (work / "klt_sdf_safe.sdf").write_text(r"""(INTERCONNECT u_rq\/_16781_.Y u_rq\/_19158_.A (1))
(INTERCONNECT u_banks\/_0835_.Y u_banks\/g_bank_3_u_bank.r_addr[7] (1))
(INTERCONNECT u_banks\/place2050.Y u_banks\/g_bank_3_u_bank.r_addr[9] (1))
(INTERCONNECT u_banks\/place2052.Y u_banks\/g_bank_3_u_bank.r_addr[5] (1))
""")
        (work / "klt_sdf_deferred_bus_ports.sdf").touch()
        output = subprocess.check_output([sys.executable, "-I", counter, work], text=True)
        assert "sink on a bit of an escaped-divider net: 2, no diagnostic 1" in output, output


# A small OpenSTA-shaped stream exercises wire, conditional cell and signed
# timing-check delays. Keep the PVT fields and indexed ports in the comparison.
PS = r"""(DELAYFILE
 (VOLTAGE 0.630::0.630)
 (TEMPERATURE 100.000::100.000)
 (TIMESCALE 1ps)
 (CELL
  (CELLTYPE "example")
  (INSTANCE)
  (DELAY (ABSOLUTE
    (INTERCONNECT bus[10] flop.D (1::3) (6))
    (INTERCONNECT clk u_banks\/g_bank_0_u_bank.clk (3.168))
    (COND (~A & B)
     (IOPATH C Y (45.474:45.780:46.086) (7:8:9)))))
  (TIMINGCHECK
    (HOLD (posedge D) (posedge CLK) (-6.168:-7.313:-8.457)))))
"""


def prepare_export(root):
    """The exporter over a miniature route record, with only OpenROAD a stand-in:
    it notes the SPEF it was handed in handed-over.sha256, then writes its files."""
    flow = root / "layout/flow"
    flow.mkdir(parents=True)
    for name in FLOW_FILES:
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
    (route / "npu_top_postroute.v").write_text(r"""module npu_top(input clk);
  npu_sram_bank \u_banks/g_bank_0_u_bank  (.clk(clk));
endmodule
""")
    artifacts = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in route.iterdir()}
    (route / "run.json").write_text(json.dumps({"artifact_sha256": artifacts}))
    (route / "request.json").write_text('{"constraints":{"clock_period_ns":2}}')

    (root / "example.sdf").write_text(PS)
    openroad = root / "openroad"
    openroad.write_text('#!/bin/sh\nif [ "$1" = "-version" ]; then echo fixture; exit; fi\n'
                        'sha256sum "$OPENROAD_SDF_SPEF" > handed-over.sha256\n'
                        'cp example.sdf "$OPENROAD_SDF_OUT" && echo slack > "$OPENROAD_SDF_RPT"\n')
    openroad.chmod(0o755)
    return flow, route, artifacts, {**os.environ, "PATH": f"{root}:{os.environ['PATH']}",
                                    "PDK_ROOT": str(pdk.parent)}


def check_spef_rule():
    # What the export accepts of a SPEF record, pinned against STA replay's
    # stricter rule (test-sta-postroute.py): the `without *DATE:` digests as a
    # set, so a lone entry is enough and the archive's *DATE line may differ
    # from the recorded first pass. Anything else, or a record extracted from
    # another DEF, stops the export before OpenROAD runs, and what it accepts
    # is the unpacked file OpenROAD is handed.
    first = b'*DATE "npu_top-pass1.spef"\nnet 1\n'
    second = b'*DATE "npu_top-pass2.spef"\nnet 1\n'
    normalized = hashlib.sha256(b"net 1\n").hexdigest()
    passes = "".join(f"pass {i}: {hashlib.sha256(s).hexdigest()}  npu_top.spef\n"
                     f"pass {i} without *DATE: {normalized}\n" for i, s in ((1, first), (2, second)))
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        flow, route, artifacts, env = prepare_export(root)
        spef = root / "layout/records/spef"
        (spef / "spef-derivation").mkdir(parents=True)
        env["SPEF_RECORD"] = "./layout/records/spef"
        work = flow / "postroute-sdf-work"

        def check(label, payload, evidence=passes, *, archive=None, other_def=False, refusal=None):
            def_pin = "0" * 64 if other_def else artifacts["npu_top.def.gz"]
            (spef / "spef-derivation/determinism.txt").write_text(evidence)
            (spef / "npu_top.spef.gz").write_bytes(
                gzip.compress(payload, mtime=0) if archive is None else archive)
            (spef / "inputs.sha256").write_text(f"{def_pin}  {ROUTE}/npu_top.def.gz\n")
            handed = root / "handed-over.sha256"
            handed.unlink(missing_ok=True)
            out = root / f"layout/records/{label}-sta-postroute-n8"
            previous_work = set(work.glob("*"))
            result = subprocess.run([flow / "postroute-sdf.sh"], env={**env, "RECORD_DATE": label},
                                    capture_output=True)
            if refusal is not None:
                assert result.returncode != 0 and refusal in result.stderr, (label, result.stderr)
                assert not handed.exists() and not out.exists(), label
                assert set(work.glob("*")) == previous_work, label
                return
            assert result.returncode == 0, (label, result.stderr)
            # OpenROAD read the verified work file.
            digest, path = handed.read_text().split()
            assert digest == hashlib.sha256(payload).hexdigest(), label
            assert Path(path).parent.parent == flow / "postroute-sdf-work", path
            helper = hashlib.sha256((FLOW / "spef_common.py").read_bytes()).hexdigest()
            assert f"{helper}  layout/flow/spef_common.py\n" in (out / "inputs.sha256").read_text(), label

        lone = f"without *DATE: {normalized}\n"
        check("lone-entry", second, lone)
        check("other-date", second)
        check("date-like", b'*DATEX "npu_top-pass1.spef"\nnet 1\n', lone)
        check("other-def", second, other_def=True, refusal=b"was not extracted from the DEF")

        # A matching digest cannot distinguish damage to a gzip member header.
        # Put the optional header CRC on the second member and change only its timestamp.
        member = gzip.compress(b"net 1\n", mtime=0)
        header = bytearray(member[:10])
        header[3] |= 0x02  # FHCRC
        crc = (binascii.crc32(header) & 0xffff).to_bytes(2, "little")
        prefix = gzip.compress(b'*DATE "npu_top-pass1.spef"\n', mtime=0)
        check("header-crc", first, archive=prefix + header + crc + member[10:] + b"\0")
        check("inter-member-padding", first, archive=prefix + b"\0" + member, refusal=b"npu_top.spef.gz")
        check("truncated-footer", first, archive=prefix + member[:-1], refusal=b"npu_top.spef.gz")
        header[4] ^= 1
        check("damaged-header", first, archive=prefix + header + crc + member[10:],
              refusal=b"npu_top.spef.gz")

        empty = f"without *DATE: {hashlib.sha256(b'').hexdigest()}\n"
        check("empty-member", b"", empty)
        check("empty-archive", b"", empty, archive=b"", refusal=b"npu_top.spef.gz")

        # A cold PDK must not mask a SPEF mismatch or trigger setup.
        setup = flow / "make-pdk-root.sh"
        setup.write_text('#!/bin/sh\nmkdir "$1"\nexit 42\n')
        setup.chmod(0o755)
        env["PDK_ROOT"] = str(root / "cold-pdk")
        check("cold-pdk", b"net 2\n", lone, refusal=b"SHA-256 mismatch:")
        assert not (root / "cold-pdk").exists()

        # Even a correctly pinned but unreadable DEF must not mask the mismatch.
        env["PDK_ROOT"] = str(root / "pdk")
        bad_def = b"not a gzip member"
        (route / "npu_top.def.gz").write_bytes(bad_def)
        artifacts["npu_top.def.gz"] = hashlib.sha256(bad_def).hexdigest()
        (route / "run.json").write_text(json.dumps({"artifact_sha256": artifacts}))
        check("other-net", b"net 2\n", lone, refusal=b"SHA-256 mismatch:")
        print("ok   export checks the gzip members and SPEF pins before setup, DEF expansion and OpenROAD")


def check_committed_spef():
    # The committed archive, unpacked the way each flow unpacks it: its bytes
    # hash to the recorded first pass, and each flow's rule accepts it.
    evidence = (REPO / SPEF_RECORD / "spef-derivation/determinism.txt").read_text()
    lines = evidence.splitlines()
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "npu_top.spef"
        for prefixes, strict in ((EXPORT, True), ((b"*DATE ", b"*DATE\t"), False)):
            raw, normalized = unpack_spef(REPO / SPEF_RECORD / "npu_top.spef.gz", target, prefixes,
                                          strict_gzip=strict)
            assert f"pass 1: {raw}  npu_top.spef" in lines
            assert all(f"pass {i} without *DATE: {normalized}" in lines for i in (1, 2))
    assert set(re.findall(r"without \*DATE: ([0-9a-f]{64})", evidence)) == {normalized}
    print(f"ok   committed archive unpacks to its pass 1 digest {raw} at both entry points")


def check_sdf_digests():
    # The stream digest is of the exact decompressed bytes (CRLF and a missing
    # final newline included), and a truncated archive leaves no run.json.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        flow, route, artifacts, env = prepare_export(root)
        payload = PS.replace("\n", "\r\n").rstrip().encode()
        (root / "example.sdf").write_bytes(payload)
        spef = root / "layout/records/spef"
        (spef / "spef-derivation").mkdir(parents=True)
        (spef / "npu_top.spef.gz").write_bytes(gzip.compress(b"spef"))
        (spef / "inputs.sha256").write_text(f"{artifacts['npu_top.def.gz']}  {ROUTE}/npu_top.def.gz\n")
        (spef / "spef-derivation/determinism.txt").write_text(
            f"without *DATE: {hashlib.sha256(b'spef').hexdigest()}\n")
        env["SPEF_RECORD"] = "./layout/records/spef"

        subprocess.run([flow / "postroute-sdf.sh"], env={**env, "RECORD_DATE": "whole"},
                       check=True, stdout=subprocess.DEVNULL)
        out = root / "layout/records/whole-sta-postroute-n8"
        record = json.loads((out / "run.json").read_text())
        archive = (out / "npu_top_RVT_SS.sdf.gz").read_bytes()
        stream = hashlib.sha256(payload).hexdigest()
        packed = hashlib.sha256(archive).hexdigest()
        assert (record["sdf"]["sha256_stream"], record["sdf"]["sha256_gz"]) == (stream, packed)
        assert (out / "inputs.sha256").read_text().endswith(
            f"sha256 (gunzipped stream)  {stream}  npu_top_RVT_SS.sdf\n{packed}  npu_top_RVT_SS.sdf.gz\n")
        annotation = record["annotation"]
        assert annotation["interconnect_entries"] == 2, annotation
        assert annotation["bank_instances"] == 1, annotation
        assert annotation["bank_interconnect_entries"] == 1, annotation
        assert annotation["bank_clock_interconnect_entries"] == 1, annotation
        assert annotation["bank_interconnect_zero"] == 0, annotation

        # Cut the footer off the exporter's archive only: gunzip also runs gzip.
        gzip_stub = root / "gzip"
        real = shutil.which("gzip")
        gzip_stub.write_text(f'#!/bin/sh\n[ "$1" = "-n" ] || exec {real} "$@"\n'
                             f'{real} "$@" | head -c -4\n')
        gzip_stub.chmod(0o755)
        result = subprocess.run([flow / "postroute-sdf.sh"], env={**env, "RECORD_DATE": "cut"},
                                capture_output=True)
        assert result.returncode != 0 and b"EOFError" in result.stderr, result.stderr
        out = root / "layout/records/cut-sta-postroute-n8"
        assert not (out / "run.json").exists()
        assert "npu_top_RVT_SS.sdf" not in (out / "inputs.sha256").read_text()
        print("ok   SDF digests cover the exact bytes; a truncated archive leaves no run.json")


def check_round_trip():
    """Carry a selected route from the exporter through the real materializer."""
    # A developer-supplied KLT must never displace the runner fixture.
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, KLT="/bin/false"):
        root = Path(tmp)
        # Only OpenROAD and klt are stand-ins. The exporter still verifies the
        # route/SPEF and writes its normal inventory and run.json, whose timing
        # comes from the shared parser (record_common.py) like every record.
        flow, route, artifacts, export_env = prepare_export(root)
        runner, runner_env = prepare_runner(root)
        rerun = ROUTE.with_name("2026-12-08-rerun-asap7-n8")
        shutil.copytree(route, root / rerun)

        spef = root / "layout/records/spef"
        (spef / "spef-derivation").mkdir(parents=True)
        (spef / "npu_top.spef.gz").write_bytes(gzip.compress(b"spef"))
        (spef / "inputs.sha256").write_text(f"{artifacts['npu_top.def.gz']}  {ROUTE}/npu_top.def.gz\n")
        (spef / "spef-derivation/determinism.txt").write_text(
            f"without *DATE: {hashlib.sha256(b'spef').hexdigest()}\n")
        export_env["SPEF_RECORD"] = "./layout/records/spef"

        for i, spelling in enumerate((str(ROUTE), f"./{ROUTE}", f"./{rerun}")):
            subprocess.run([flow / "postroute-sdf.sh", spelling], check=True,
                           env={**export_env, "RECORD_DATE": f"test-{i}"}, stdout=subprocess.DEVNULL)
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
            helper = hashlib.sha256((FLOW / "spef_common.py").read_bytes()).hexdigest()
            assert f"{helper}  layout/flow/spef_common.py\n" in (exported / "inputs.sha256").read_text()
            invocation = {**runner_env, "SDF_RECORD": str(exported)}
            result = subprocess.run([runner], env=invocation, capture_output=True, check=True)
            request = json.loads(result.stdout)
            check_simulation_inputs(request, artifacts[selected.name])
            actual = Path(request["options"]["sdf"]["file"]).read_text()
            expected = (PS.replace("1ps", "1ns").replace("(1::3)", "(0.001::0.003)")
                        .replace("(6)", "(0.006)")
                        .replace("(3.168)", "(0.003168)")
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
    check_spef_rule()
    check_committed_spef()
    check_sdf_digests()
    check_round_trip()
    check_runner()
    check_digest_reuse()
    check_interconnect_sinks()
    print("test-postroute-sdf: all checks passed")
