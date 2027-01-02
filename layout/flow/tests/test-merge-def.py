#!/usr/bin/env python3
"""Run merge-def.sh for real against a stubbed klt.

    python3 -I layout/flow/tests/test-merge-def.py

Pinned: the exact klt arguments; the refusals (missing DEF, wrong sha256,
missing post-route netlist, bad via bound, existing record), each before klt is
called; a finished record; a non-zero and a timed-out klt recorded as
did_not_finish with no GDS; and the stack sampler reporting while a native call
holds the interpreter lock. The stub klt is a Python script, so the sampler
reaches it as it reaches the real one.

The record names its routed input (the DEF, the post-route netlist beside it and
the source record's request, by sha256). The staged request uses the FinFET output
grid and an optional via bound. run.json records changed fields and preserves the source request hash.

The merged GDS is held by its size as klt wrote it (layout_custody.py): at
5,000,000 bytes it is the record's gzip file, and one byte more goes to the
artifact store (tests/stub_artifact_klt.py stands in for it) with a manifest,
a verification report and a summary in the record, one manifest per revision.
A store verification that fails leaves diagnostics and a `did_not_finish`
record with no manifest.

The record's klt version is one `--version` probe of the same klt, counted
apart from the stage call: tool-versions.txt and run.json agree although the
stub answers each version call with its number, in the finished record and in
both that did not finish. A probe that prints nothing or hangs past its bound
leaves the version empty and the stage's own exit code the runner's.

No PDK, klt or OpenROAD is involved.
"""
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

FLOW = Path(__file__).resolve().parents[1]
REAL = ("merge-def.sh", "runner-setup.sh", "write-merge-record.py", "record_common.py", "layout_custody.py",
        "sample-peak-rss.py", "proc_scan.py", "stack-sampler/sitecustomize.py")
SYNTH = "rtl/synth/records/2026-10-27-asap7-n8"
DEF_REC = "layout/records/2026-12-08-asap7-n8"
DEF = b"DESIGN npu_top ;\n"
NETLIST = b"module npu_top (clk); endmodule\n"
REQUEST = b'{"schema":"klt.place_and_route.request/1","seed":1}'
# The stub is installed as .../site-packages/klayout_tools/stub.py so that its
# frames are the ones the record summarizes. A version call is counted in
# STUB_VERSIONS and answered with its number; STUB_VERSION_MODE: empty, fail or
# hang.
STUB_KLT = '''#!{python}
import json, os, sys, time

def long_native_pass():
    sum(range(2 * 10 ** 7))  # one C call: holds the interpreter lock throughout

if sys.argv[1] == "artifact":  # the store verbs, over $STUB_STORE
    import runpy
    sys.argv = [{artifact!r}, *sys.argv[1:]]
    runpy.run_path({artifact!r}, run_name="__main__")
    sys.exit(0)
if sys.argv[1] == "--version":
    count = 1
    if os.path.exists(os.environ["STUB_VERSIONS"]):
        count = int(open(os.environ["STUB_VERSIONS"]).read()) + 1
    open(os.environ["STUB_VERSIONS"], "w").write(str(count))
    mode = os.environ.get("STUB_VERSION_MODE")
    if mode == "hang":
        time.sleep(1000)
    if mode != "empty":
        print(f"stub-klt 0.0.{{count}}")
    sys.exit(3 if mode == "fail" else 0)
with open(os.environ["STUB_ARGV"], "w") as fh:
    json.dump(sys.argv[1:], fh)
mode = os.environ.get("STUB_MODE", "ok")
if mode == "hang":
    while True:
        long_native_pass()
long_native_pass()
work = os.path.dirname(sys.argv[2])
os.makedirs(os.path.join(work, "stage"))
with open(os.path.join(work, "stage", "npu_top_from_def.gds"), "wb") as fh:
    fh.write(bytes(int(os.environ["STUB_GDS_BYTES"])) if "STUB_GDS_BYTES" in os.environ else b"gds bytes")
print(json.dumps({{"status": "ok", "gds_path": {{"path": None, "scope": "external"}},
                  "def_path": "npu_top.def", "via_pad_trim": {{"status": "stub"}}}}))
sys.exit(3 if mode == "fail" else 0)
'''


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        repo = root / "repo"
        flow = repo / "layout" / "flow"
        for rel in REAL:
            (flow / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(FLOW / rel, flow / rel)
        (repo / "layout" / "macros").mkdir()
        (repo / "layout" / "macros" / "npu_sram_bank.lef").write_text("lef\n")
        (repo / SYNTH).mkdir(parents=True)
        for name in ("npu_top_synth.v", "envelope.json"):
            (repo / SYNTH / name).write_text("x\n")
        rec = repo / DEF_REC
        rec.mkdir(parents=True)
        (rec / "npu_top.def.gz").write_bytes(gzip.compress(DEF, mtime=0))
        (rec / "request.json").write_bytes(REQUEST)
        (rec / "npu_top_postroute.v").write_bytes(NETLIST)
        sha = hashlib.sha256((rec / "npu_top.def.gz").read_bytes()).hexdigest()
        pins = {"npu_top.def.gz": sha, "npu_top_postroute.v": hashlib.sha256(NETLIST).hexdigest()}
        (rec / "run.json").write_text(json.dumps({"synth_record": SYNTH, "artifact_sha256": pins}))

        pdk = root / "pdk"
        (pdk / "asap7" / "klayout" / "tech").mkdir(parents=True)
        (pdk / "asap7" / "klt-pdk.json").write_text('{"views": {}}\n')
        (pdk / "asap7" / "klayout" / "tech" / "asap7.map").touch()
        klt = root / "site-packages" / "klayout_tools" / "stub.py"
        klt.parent.mkdir(parents=True)
        klt.write_text(STUB_KLT.format(python=sys.executable,
                                       artifact=str(FLOW / "tests/stub_artifact_klt.py")))
        klt.chmod(0o755)
        argv_file = root / "argv.json"
        versions_file = root / "versions.txt"

        def run(*args, **variables):
            argv_file.unlink(missing_ok=True)
            versions_file.unlink(missing_ok=True)
            env = {"PATH": os.environ["PATH"], "TMPDIR": str(root), "PDK_ROOT": str(pdk),
                   "KLT": str(klt), "STUB_ARGV": str(argv_file), "STUB_VERSIONS": str(versions_file),
                   "KLT_STACK_INTERVAL_S": "0.05", "STUB_STORE": str(root / "store"), **variables}
            return subprocess.run([flow / "merge-def.sh", *args], env=env,
                                  capture_output=True, text=True, timeout=120)

        def record(date):
            out = repo / f"layout/records/{date}-from-def-asap7-n8"
            return out, json.loads((out / "run.json").read_text())

        def check_version(out, meta, text):
            """One probe per run, and both of the record's outputs read it."""
            line = next(l for l in (out / "tool-versions.txt").read_text().splitlines() if l.startswith("klt:"))
            assert line == f"klt: {text}" and meta["klt_version"] == (text or None), (line, meta["klt_version"], text)
            assert versions_file.read_text() == "1", f"{versions_file.read_text()} klt --version calls"

        # refusals, each before klt is called
        def refused(result, message):
            assert result.returncode == 2, result
            assert message in result.stderr, result.stderr
            assert not argv_file.exists() and not versions_file.exists(), "klt was called"

        refused(run("layout/records/none", sha), "no routed DEF")
        refused(run(DEF_REC, "0" * 64), f"is {sha}, not {'0' * 64}")
        refused(run(DEF_REC, hashlib.sha256(DEF).hexdigest()), "not ")  # the unpacked hash
        for bound in ("0", "-5", "1e6", "abc"):
            refused(run(DEF_REC, sha, VIA_PAD_MAX_PLACEMENTS=bound), "must be a positive integer")
        (rec / "npu_top_postroute.v").unlink()
        refused(run(DEF_REC, sha), "no post-route netlist beside the DEF")
        (rec / "npu_top_postroute.v").write_bytes(NETLIST)
        # Even a caller supplying the replacement DEF's hash must match the route.
        for name, replacement in (("npu_top.def.gz", gzip.compress(b"DESIGN other ;\n")),
                                  ("npu_top_postroute.v", b"module other; endmodule\n")):
            path = rec / name
            original = path.read_bytes()
            path.write_bytes(replacement)
            supplied_sha = hashlib.sha256((rec / "npu_top.def.gz").read_bytes()).hexdigest()
            refused(run(DEF_REC, supplied_sha),
                    f"SHA-256 mismatch against {DEF_REC}/run.json: {path.relative_to(repo)}")
            path.write_bytes(original)
        for missing in pins:
            remaining = {name: digest for name, digest in pins.items() if name != missing}
            (rec / "run.json").write_text(json.dumps({"synth_record": SYNTH, "artifact_sha256": remaining}))
            refused(run(DEF_REC, sha), f"SHA-256 mismatch against {DEF_REC}/run.json: {DEF_REC}/{missing}")
        (rec / "run.json").write_text(json.dumps({"synth_record": SYNTH, "artifact_sha256": pins}))
        (repo / "layout/records/2027-01-01-from-def-asap7-n8").mkdir()
        refused(run(DEF_REC, sha, RECORD_DATE="2027-01-01"), "records are append-only")
        assert "COMPRESSED" in run("--help").stdout

        # a finished run, and the exact arguments
        result = run(DEF_REC, sha, RECORD_DATE="2027-01-02", KLT_COMMIT="c" * 40)
        assert result.returncode == 0, result.stderr
        work = flow / "merge-work"
        argv = json.loads(argv_file.read_text())
        assert argv == ["place-and-route", str(work / "request.json"), "--from-def", str(work / "npu_top.def"),
                        "--pdk", "asap7", "--pdk-root", str(pdk), "--format", "json"], argv
        assert not {"--backend", "--resume", "--check", "--rerun"} & set(argv)
        out, meta = record("2027-01-02")
        assert meta["outcome"] == "finished", meta
        assert meta["def_sha256"] == {"committed_npu_top.def.gz": sha,
                                      "unpacked_npu_top.def": hashlib.sha256(DEF).hexdigest()}
        assert meta["klt_commit"] == "c" * 40
        assert meta["host"]["note"] == "shared dispatch host; other jobs run concurrently"
        assert "source" not in meta
        assert meta["gds_raw_bytes"] == len(b"gds bytes"), meta
        grid = {"output_dbu_um": 0.00025}
        effective = (out / "request.json").read_bytes()
        assert (work / "request.json").read_bytes() == effective
        assert json.loads(effective) == {**json.loads(REQUEST), **grid}
        assert (rec / "request.json").read_bytes() == REQUEST
        assert meta["request_overrides"] == grid
        assert meta["source_request_sha256"] == hashlib.sha256(REQUEST).hexdigest()
        assert meta["post_route_netlist"] == {"path": "../2026-12-08-asap7-n8/npu_top_postroute.v",
                                              "sha256": hashlib.sha256(NETLIST).hexdigest()}
        inputs = {}
        for line in (out / "inputs.sha256").read_text().splitlines():
            digest, name = line.split("  ", 1)
            inputs[name] = digest
        assert inputs["request.json"] == hashlib.sha256(effective).hexdigest()
        for name, digest in pins.items():
            assert inputs[f"../{rec.name}/{name}"] == digest
        check_version(out, meta, "stub-klt 0.0.1")
        archive = (out / "npu_top.gds.gz").read_bytes()
        assert meta["artifact_sha256"] == {"npu_top.gds.gz": hashlib.sha256(archive).hexdigest()}
        assert gzip.decompress(archive) == b"gds bytes"
        report = json.loads((out / "report.json").read_text())
        assert report["gds_path"] == "npu_top.gds.gz" and report["via_pad_trim"] == {"status": "stub"}
        assert meta["layout_custody"] == {"held": "git", "file": "npu_top.gds.gz", "limit_bytes": 5_000_000,
                                          "raw_bytes": len(b"gds bytes"),
                                          "raw_sha256": hashlib.sha256(b"gds bytes").hexdigest()}, meta
        assert not (root / "store").exists(), "a stream under the limit reached the store"

        # The limit is the size as produced: 5,000,000 zero bytes stay in Git.
        result = run(DEF_REC, sha, RECORD_DATE="2027-02-01", STUB_GDS_BYTES="5000000")
        assert result.returncode == 0, result.stderr
        out, meta = record("2027-02-01")
        assert meta["outcome"] == "finished" and meta["layout_custody"]["held"] == "git", meta
        assert gzip.decompress((out / "npu_top.gds.gz").read_bytes()) == b"\0" * 5_000_000
        assert not (root / "store").exists()

        # One byte more goes to the store whole, twice: each revision has its own manifest.
        over = b"\0" * 5_000_001
        stored = {}
        for date in ("2027-02-02", "2027-02-03"):
            result = run(DEF_REC, sha, RECORD_DATE=date, STUB_GDS_BYTES="5000001",
                         RS_SYNTHETIC_HEAD="1", RS_COMMIT="0123abcd", RS_SRC_SHA256="f" * 64)
            assert result.returncode == 0, result.stderr
            out, meta = record(date)
            name = f"layout/records/{date}-from-def-asap7-n8/npu_top.gds"
            digest = hashlib.sha256(over).hexdigest()
            assert meta["outcome"] == "finished" and meta["gds_raw_bytes"] == len(over), meta
            assert meta["artifact_sha256"] == {"npu_top.gds": digest}, meta
            assert meta["layout_custody"]["held"] == "store" and meta["layout_custody"]["name"] == name, meta
            assert json.loads((out / "report.json").read_text())["gds_path"] == "npu_top.gds"
            assert not (out / "npu_top.gds.gz").exists() and not (out / "npu_top.gds").exists()
            (entry,) = json.loads((out / "npu_top.gds.manifest.json").read_text())["entries"]
            assert (entry["name"], entry["sha256"], entry["size"], entry["media_type"]) == (
                name, digest, len(over), "application/x-gdsii"), entry
            verified = json.loads((out / "npu_top.gds.verify.json").read_text())
            assert verified["mode"] == "store" and verified["entries"][0]["status"] == "ok", verified
            summary = json.loads((out / "npu_top.gds.summary.json").read_text())
            assert summary["design_revision"] == {
                "def_record": DEF_REC, "def_gz_sha256": sha, "commit": "0123abcd", "tarball_sha256": "f" * 64,
                "post_route_netlist_sha256": hashlib.sha256(NETLIST).hexdigest()}, summary
            assert summary["pins"]["tools"]["klt"] == "stub-klt 0.0.1" and summary["pins"]["pdk"]["name"] == "asap7"
            assert summary["pins"]["pdk"]["files"] == {
                "klayout/tech/asap7.map": hashlib.sha256(b"").hexdigest()}, summary["pins"]
            assert summary["command"]["runner"] == f"layout/flow/merge-def.sh {DEF_REC} {sha}", summary
            assert {c["check"]: c["status"] for c in summary["checks"]} == {
                "artifact_store_verification": "ok", "drc": "not_run", "lvs": "not_run", "sta": "not_run"}
            assert (root / "store" / digest).read_bytes() == over
            stored[date] = (out / "npu_top.gds.manifest.json").read_bytes()
            check_version(out, meta, "stub-klt 0.0.1")
        assert stored["2027-02-02"] != stored["2027-02-03"]
        assert (repo / "layout/records/2027-02-02-from-def-asap7-n8/npu_top.gds.manifest.json").read_bytes() \
            == stored["2027-02-02"], "the second revision rewrote the first manifest"

        # A refused upload and a failed store verification: diagnostics, and no finished record.
        for date, fault, reason in (("2027-02-04", "put_refused", "klt artifact put exited 1"),
                                    ("2027-02-05", "verify_missing", "klt artifact verify exited 3"),
                                    ("2027-02-06", "verify_old", "not `mode: \"store\"`"),
                                    ("2027-02-07", "verify_failed", "status"),
                                    ("2027-02-08", "verify_malformed", "entries")):
            result = run(DEF_REC, sha, RECORD_DATE=date, STUB_GDS_BYTES="5000001", STUB_STORE_FAULT=fault)
            assert result.returncode == 0 and "the GDS is not held" in result.stderr, result
            out, meta = record(date)
            assert meta["outcome"] == "did_not_finish" and meta["artifact_sha256"] == {}, meta
            assert meta["layout_custody"]["held"] == "none" and reason in meta["layout_custody"]["reason"], meta
            assert meta["gds_raw_bytes"] == len(over), meta
            assert json.loads((out / "report.json").read_text())["gds_path"] is None
            assert not list(out.glob("npu_top.gds*")), list(out.glob("npu_top.gds*"))
            failure = json.loads((out / "custody-failure.json").read_text())
            assert failure["error"] == meta["layout_custody"]["reason"] and failure["steps"], failure
            assert str(root) not in json.dumps(failure), failure

        # Stage both changes on a historical request, as a batch fleet job.
        result = run(DEF_REC, sha, RECORD_DATE="2027-01-07", VIA_PAD_MAX_PLACEMENTS="1000000",
                     RS_SYNTHETIC_HEAD="1", RS_COMMIT="0123abcd", RS_SRC_SHA256="f" * 64)
        assert result.returncode == 0, result.stderr
        out, meta = record("2027-01-07")
        assert meta["host"]["note"] == "batch fleet repo-script job; this instance runs no other job"
        assert meta["source"] == {"commit": "0123abcd", "tarball_sha256": "f" * 64}
        assert json.loads((out / "request.json").read_text()) == {
            **json.loads(REQUEST), **grid, "via_pad_max_placements": 1000000}
        assert (rec / "request.json").read_bytes() == REQUEST
        assert meta["request_overrides"] == {**grid, "via_pad_max_placements": 1000000}
        assert meta["source_request_sha256"] == hashlib.sha256(REQUEST).hexdigest()
        assert meta["outcome"] == "finished", meta

        # An explicit identical bound and grid leave even the formatting intact.
        ready = json.dumps(json.loads((out / "request.json").read_bytes())).encode()
        (rec / "request.json").write_bytes(ready)
        result = run(DEF_REC, sha, RECORD_DATE="2027-01-09", VIA_PAD_MAX_PLACEMENTS="1000000")
        assert result.returncode == 0, result.stderr
        out, meta = record("2027-01-09")
        assert (out / "request.json").read_bytes() == ready and meta["request_overrides"] == {}
        assert meta["source_request_sha256"] == hashlib.sha256(ready).hexdigest()

        # A source can already name a different DBU and its own via bound.
        coarse = {**json.loads(ready), "output_dbu_um": 0.001}
        original = json.dumps(coarse).encode()
        (rec / "request.json").write_bytes(original)
        result = run(DEF_REC, sha, RECORD_DATE="2027-01-10")
        assert result.returncode == 0, result.stderr
        out, meta = record("2027-01-10")
        assert json.loads((out / "request.json").read_bytes()) == {**coarse, **grid}
        assert meta["request_overrides"] == grid
        assert (rec / "request.json").read_bytes() == original

        # KLT_STACK_INTERVAL_S=0 runs klt with no sampler: no sample file, and the record says so
        result = run(DEF_REC, sha, RECORD_DATE="2027-01-08", KLT_STACK_INTERVAL_S="0", STUB_MODE="hang", FLOW_TIMEOUT_S="4")
        assert result.returncode == 124, result.stderr
        out, meta = record("2027-01-08")
        assert meta["outcome"] == "did_not_finish", meta
        assert (out / "stack-samples.txt").read_text() == "" and meta["samples"] == {
            "method": "faulthandler.dump_traceback_later watchdog thread inside the klt process "
                      "(layout/flow/stack-sampler/sitecustomize.py)",
            "enabled": False, "interval_s": 0.0, "count": 0, "runs": []}, meta["samples"]
        # A label of its own: the default is today's date, which the append-only
        # guard refuses first on any day a record above is named after.
        for bad in ("-1", "x"):
            refused(run(DEF_REC, sha, RECORD_DATE="2027-01-11", KLT_STACK_INTERVAL_S=bad),
                    "must be a number of seconds")
        assert not (repo / "layout/records/2027-01-11-from-def-asap7-n8").exists()

        # negative controls: non-zero exit, and outliving the timeout; the
        # version reaches both outputs of each record as it did the finished one
        for date, mode, rc, extra in (("2027-01-03", "fail", 3, {}),
                                      ("2027-01-04", "hang", 124, {"FLOW_TIMEOUT_S": "4"})):
            result = run(DEF_REC, sha, RECORD_DATE=date, STUB_MODE=mode, **extra)
            assert result.returncode == rc, result
            out, meta = record(date)
            assert meta["outcome"] == "did_not_finish" and meta["klt_exit_code"] == rc, meta
            assert meta["artifact_sha256"] == {} and meta["gds_raw_bytes"] == 0, meta
            assert not (out / "npu_top.gds.gz").exists()
            assert not json.loads((out / "report.json").read_text()).get("gds_path")
            check_version(out, meta, "stub-klt 0.0.1")

        # the samples of the killed run name the function inside the native call
        assert meta["samples"]["count"] > 3, meta["samples"]
        chains = [r["klayout_tools_frames"] for r in meta["samples"]["runs"]]
        assert any(c and c[-1].endswith(" long_native_pass") for c in chains), chains
        assert str(root) not in (out / "stack-samples.txt").read_text().replace(str(klt), "")

        # a probe that prints nothing, and one that outlives its bound: the
        # version is empty in both outputs, and the stage's exit code is still
        # the runner's
        for date, mode, variables, note in (("2027-01-05", "empty", {}, None),
                                            ("2027-01-06", "hang", {"FLOW_TIMEOUT_S": "3"},
                                             "merge-def.sh: klt --version exited 124")):
            result = run(DEF_REC, sha, RECORD_DATE=date, STUB_VERSION_MODE=mode, **variables)
            assert result.returncode == 0, result.stderr
            if note:
                assert note in result.stderr, result.stderr
            out, meta = record(date)
            assert meta["outcome"] == "finished" and meta["klt_exit_code"] == 0, meta
            check_version(out, meta, "")

    print("test-merge-def: all checks passed")


if __name__ == "__main__":
    main()
