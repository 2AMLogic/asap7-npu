#!/usr/bin/env python3
"""Run merge-def.sh for real against a stubbed klt.

    python3 -I layout/flow/tests/test-merge-def.py

Pinned: the exact klt arguments; the refusals (missing DEF, wrong sha256,
existing record), each before klt is called; a finished record; a non-zero and
a timed-out klt recorded as did_not_finish with no GDS; and the stack sampler
reporting while a native call holds the interpreter lock. The stub klt is a
Python script, so the sampler reaches it as it reaches the real one. No PDK,
klt or OpenROAD is involved.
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
REAL = ("merge-def.sh", "runner-setup.sh", "write-merge-record.py", "record_common.py",
        "sample-peak-rss.py", "stack-sampler/sitecustomize.py")
SYNTH = "rtl/synth/records/2026-10-27-asap7-n8"
DEF_REC = "layout/records/2026-12-08-asap7-n8"
DEF = b"DESIGN npu_top ;\n"
# The stub is installed as .../site-packages/klayout_tools/stub.py so that its
# frames are the ones the record summarizes.
STUB_KLT = '''#!{python}
import json, os, sys, time

def long_native_pass():
    sum(range(2 * 10 ** 7))  # one C call: holds the interpreter lock throughout

if sys.argv[1] == "--version":
    print("stub-klt 0.0.0")
    sys.exit(0)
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
    fh.write(b"gds bytes")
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
        (rec / "request.json").write_text("{}\n")
        (rec / "run.json").write_text(json.dumps({"synth_record": SYNTH}))
        sha = hashlib.sha256((rec / "npu_top.def.gz").read_bytes()).hexdigest()

        pdk = root / "pdk"
        (pdk / "asap7" / "klayout" / "tech").mkdir(parents=True)
        (pdk / "asap7" / "klt-pdk.json").write_text('{"views": {}}\n')
        (pdk / "asap7" / "klayout" / "tech" / "asap7.map").touch()
        klt = root / "site-packages" / "klayout_tools" / "stub.py"
        klt.parent.mkdir(parents=True)
        klt.write_text(STUB_KLT.format(python=sys.executable))
        klt.chmod(0o755)
        argv_file = root / "argv.json"

        def run(*args, **variables):
            argv_file.unlink(missing_ok=True)
            env = {"PATH": os.environ["PATH"], "TMPDIR": str(root), "PDK_ROOT": str(pdk),
                   "KLT": str(klt), "STUB_ARGV": str(argv_file), "KLT_STACK_INTERVAL_S": "0.05",
                   **variables}
            return subprocess.run([flow / "merge-def.sh", *args], env=env,
                                  capture_output=True, text=True, timeout=120)

        def record(date):
            out = repo / f"layout/records/{date}-from-def-asap7-n8"
            return out, json.loads((out / "run.json").read_text())

        # refusals, each before klt is called
        def refused(result, message):
            assert result.returncode == 2, result
            assert message in result.stderr, result.stderr
            assert not argv_file.exists(), "klt was called"

        refused(run("layout/records/none", sha), "no routed DEF")
        refused(run(DEF_REC, "0" * 64), f"is {sha}, not {'0' * 64}")
        refused(run(DEF_REC, hashlib.sha256(DEF).hexdigest()), "not ")  # the unpacked hash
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
        assert meta["klt_commit"] == "c" * 40 and meta["klt_version"] == "stub-klt 0.0.0"
        assert gzip.decompress((out / "npu_top.gds.gz").read_bytes()) == b"gds bytes"
        report = json.loads((out / "report.json").read_text())
        assert report["gds_path"] == "npu_top.gds.gz" and report["via_pad_trim"] == {"status": "stub"}

        # negative controls: non-zero exit, and outliving the timeout
        for date, mode, rc, extra in (("2027-01-03", "fail", 3, {}),
                                      ("2027-01-04", "hang", 124, {"FLOW_TIMEOUT_S": "4"})):
            result = run(DEF_REC, sha, RECORD_DATE=date, STUB_MODE=mode, **extra)
            assert result.returncode == rc, result
            out, meta = record(date)
            assert meta["outcome"] == "did_not_finish" and meta["klt_exit_code"] == rc, meta
            assert meta["artifact_sha256"] == {} and not (out / "npu_top.gds.gz").exists()
            assert not json.loads((out / "report.json").read_text()).get("gds_path")

        # the samples of the killed run name the function inside the native call
        assert meta["samples"]["count"] > 3, meta["samples"]
        chains = [r["klayout_tools_frames"] for r in meta["samples"]["runs"]]
        assert any(c and c[-1].endswith(" long_native_pass") for c in chains), chains
        assert str(root) not in (out / "stack-samples.txt").read_text().replace(str(klt), "")

    print("test-merge-def: all checks passed")


if __name__ == "__main__":
    main()
