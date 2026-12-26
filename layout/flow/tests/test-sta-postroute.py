#!/usr/bin/env python3
"""Exercise the post-route evidence runner with small routed inputs and stand-in tools."""
import gzip
import hashlib
import json
import os
import shutil
import signal
import subprocess
import tempfile
import time
import unittest
from contextlib import contextmanager
from pathlib import Path

FLOW = Path(__file__).resolve().parents[1]
DEF_RECORD = "layout/records/fixture-route"
SYNTH = "rtl/synth/records/2026-10-27-asap7-n8"
RULES = b"fixture rules\n"

KLT = """#!/usr/bin/env python3
import json, os, signal, sys, time
from pathlib import Path
if sys.argv[1:] == ["--version"]:
    print("klt fixture")
    sys.exit()
assert sys.argv[1] == "sta"
request = Path(sys.argv[2])
Path(os.environ["CALLS"]).open("a").write("sta\\n")
log = request.parent / ".klt/sta/openroad-logs/fixture/stdout.log"
log.parent.mkdir(parents=True)
log.write_text("STA for " + os.environ["RECORD_DATE"])
if "PAUSE" in os.environ:
    gate = Path(os.environ["PAUSE"])
    def stop(signum, frame):
        # Final shutdown output still needs the stage's scratch directory.
        assert request.exists()
        with log.open("a") as stream:
            stream.write(" stopped")
        sys.exit(0)

    signal.signal(signal.SIGTERM, stop)
    gate.with_suffix(".pid").write_text(str(os.getpid()))
    gate.with_suffix(".pid").replace(gate)
    while not gate.with_suffix(".release").exists():
        time.sleep(0.02)
pdk = Path(sys.argv[sys.argv.index("--pdk-root") + 1])
assert (pdk / "corner-owner").read_text() == os.environ["RECORD_DATE"]
if os.environ.get("MODE") == "sta-fail":
    print("STA failed", file=sys.stderr)
    sys.exit(3)
req = json.loads(request.read_text())
assert (request.parent / req["def"]).read_bytes() == b"routed design"
if "spef" in req:
    assert (request.parent / req["spef"]).read_text().endswith("net 1\\n")
if os.environ.get("MODE") == "empty-report":
    sys.exit()
print(json.dumps({"status": "ok", "period": req["constraints"]["clock_period_ns"]}))
"""

OPENROAD = """#!/bin/bash
set -eu
if [[ " $* " == *' -version '* ]]; then echo 'local OpenROAD'; exit 0; fi
echo "extracting ${OPENROAD_RCX_SPEF##*/}"
echo rcx >> "$CALLS"
if [[ "$OPENROAD_RCX_SPEF" == *pass1* && "${MODE:-}" == timeout ]]; then exec sleep 20; fi
if [[ "$OPENROAD_RCX_SPEF" == *pass2* ]]; then
    case "${MODE:-}" in
        error) echo 'engine failure' >&2; exit 7 ;;
        missing) exit 0 ;;
        empty) : > "$OPENROAD_RCX_SPEF"; exit 0 ;;
        mismatch) echo 'different net' > "$OPENROAD_RCX_SPEF"; exit 0 ;;
    esac
fi
printf '*DATE "%s"\\nnet 1\\n' "${OPENROAD_RCX_SPEF##*/}" > "$OPENROAD_RCX_SPEF"
"""

DOCKER = """#!/bin/bash
set -eu
[[ " $* " == *' openroad/orfs@sha256:'* ]]
[[ "${!#}" == /OpenROAD-flow-scripts/flow/platforms/asap7/rcx_patterns.rules ]]
if [[ "${MODE:-}" == bad-rules ]]; then echo 'unexpected rules'; else echo 'fixture rules'; fi
"""


def executable(path, script):
    path.write_text(script)
    path.chmod(0o755)


class RunnerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.flow = self.root / "layout/flow"
        self.flow.mkdir(parents=True)
        for source in (*FLOW.glob("sta-postroute*.*"), FLOW / "runner-setup.sh", FLOW / "record_common.py",
                       FLOW / "gen-macro-lef.py", FLOW / "gen-macro-lib.py", FLOW / "macro-lib-params.json"):
            dest = self.flow / source.name
            shutil.copy2(source, dest)
            if source.suffix in {".sh", ".py"}:
                # Substitute only the digest of the miniature rules fixture in this copy.
                dest.write_text(dest.read_text().replace(
                    "32a117e5e866d3de1406e8f18d65b6f1857781f156638941a4769e25ef5252cc",
                    hashlib.sha256(RULES).hexdigest()))
        shutil.copytree(FLOW / "bin", self.flow / "bin")
        shutil.copytree(FLOW.parent / "macros", self.flow.parent / "macros")
        executable(self.flow / "sta-add-corners.sh", '#!/bin/sh\nprintf %s "$RECORD_DATE" > "$1/corner-owner"\n')
        self.routed = self.root / DEF_RECORD
        self.routed.mkdir(parents=True)
        stream = gzip.compress(b"routed design", mtime=0)
        (self.routed / "npu_top.def.gz").write_bytes(stream)
        self.route = {"synth_record": SYNTH, "artifact_sha256": {"npu_top.def.gz": hashlib.sha256(stream).hexdigest()}}
        (self.routed / "run.json").write_text(json.dumps(self.route))
        for name in (SYNTH, SYNTH.replace("n8", "n4")):
            synth = self.root / name
            synth.mkdir(parents=True)
            (synth / "npu_top_synth.v").write_text(name)
            (synth / "envelope.json").write_text("{}")

        pdk = self.root / "pdk"
        tech = pdk / "asap7/klayout/tech"
        tech.mkdir(parents=True)
        (tech / "asap7.map").touch()
        (pdk / "asap7/klt-pdk.json").write_text('{"views": {}}')
        for rel in ("views/test.lef", "lib/test.lib"):
            path = pdk / "asap7/asap7sc7p5t_28" / rel
            path.parent.mkdir(parents=True)
            path.touch()

        bins = self.root / "tools"
        bins.mkdir()
        executable(bins / "klt", KLT)
        executable(bins / "openroad", OPENROAD)
        executable(bins / "docker", DOCKER)
        self.calls = self.root / "calls"
        self.env = {"PATH": f"{bins}:{os.environ['PATH']}", "PDK_ROOT": str(pdk),
                    "DEF_RECORD": DEF_RECORD, "CALLS": str(self.calls), "FLOW_TIMEOUT_S": "15"}

    def start(self, label, *args, prefix=(), **env):
        return subprocess.Popen([*prefix, self.flow / "sta-postroute.sh", *args], cwd=self.root,
                                env={**self.env, "RECORD_DATE": label, **env},
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def finish(self, proc, code=0):
        stdout, stderr = proc.communicate(timeout=25)
        self.assertEqual(proc.returncode, code, stdout + stderr)

    def record(self, label, kind="sta-postroute", size=8):
        return self.root / f"layout/records/{label}-{kind}-asap7-n{size}"

    def test_extracted(self):
        self.finish(self.start("success", SYNTH))
        out = self.record("success")
        self.assertEqual(json.loads((out / "run.json").read_text())["outcome"], "finished")
        self.assertIn(b"net 1\n", gzip.decompress((out / "npu_top.spef.gz").read_bytes()))
        self.assertEqual(self.calls.read_text().splitlines(), ["rcx", "rcx", "sta"])
        versions = (out / "tool-versions.txt").read_text()
        self.assertIn("local OpenROAD", versions)
        self.assertIn(hashlib.sha256((self.root / "tools/openroad").read_bytes()).hexdigest(), versions)
        self.assertIn("rcx-rules-image: openroad/orfs@", versions)
        self.assertNotIn("openroad-image:", versions)
        subprocess.run(["sha256sum", "--quiet", "-c", "inputs.sha256"], cwd=out, check=True)

    def test_extraction_failures(self):
        for mode, code, stage in (("timeout", 124, "rcx-pass-1"), ("error", 7, "rcx-pass-2"),
                                  ("empty", 1, "rcx-pass-2"), ("missing", 1, "rcx-pass-2"),
                                  ("mismatch", 1, "spef-compare"), ("bad-rules", 1, "rcx-rules")):
            with self.subTest(mode=mode):
                self.calls.unlink(missing_ok=True)
                self.finish(self.start(mode, MODE=mode, FLOW_TIMEOUT_S="1" if mode == "timeout" else "15"), code)
                out = self.record(mode)
                rec = json.loads((out / "run.json").read_text())
                self.assertEqual((rec["outcome"], rec["failed_stage"], rec["exit_code"]),
                                 ("did_not_finish", stage, code))
                self.assertIsNone(rec["klt_exit_code"])
                self.assertFalse((out / "sta.json").exists())
                self.assertFalse((out / "npu_top.spef.gz").exists())
                if mode == "bad-rules":
                    self.assertFalse(self.calls.exists())
                else:
                    passes = 1 if mode == "timeout" else 2
                    self.assertEqual(self.calls.read_text().splitlines(), ["rcx"] * passes)
                    for i in range(1, passes + 1):
                        sample = rec["stages"][f"rcx-pass-{i}"]
                        self.assertIsNotNone(sample["wall_seconds"])
                        self.assertIsNotNone(sample["host_peak_rss_kib"])
                        logs = out / "spef-derivation"
                        self.assertIn("extracting", (logs / f"rcx-{i}.log").read_text())
                        self.assertIn("Maximum resident set size", (logs / f"time-v-{i}.txt").read_text())
                    if mode == "mismatch":
                        self.assertIn("pass 2 without *DATE", (logs / "determinism.txt").read_text())

    def wait_for_sta(self, proc, gate):
        deadline = time.monotonic() + 12
        while not gate.exists() and proc.poll() is None and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertTrue(gate.exists(), "STA never reached the barrier")
        return int(gate.read_text())

    @contextmanager
    def paused_run(self):
        gate = self.root / "at-sta"
        first = self.start("A", PERIOD_NS="1.0", STA_SPEF="none", PAUSE=str(gate))
        try:
            self.wait_for_sta(first, gate)
            yield
        finally:
            gate.with_suffix(".release").touch()
            self.finish(first)

    def test_same_label_is_exclusive(self):
        with self.paused_run():
            self.finish(self.start("A", PERIOD_NS="3.0", STA_SPEF="none"), 2)
        self.assertEqual(self.calls.read_text().splitlines(), ["sta"])
        out = self.record("A", "sta-postroute-nospef")
        self.assertEqual(json.loads((out / "sta.json").read_text())["period"], 1.0)
        self.finish(self.start("A", STA_SPEF="none"), 2)

    def test_overlapping_runs(self):
        with self.paused_run():
            self.finish(self.start("B", PERIOD_NS="2.0", STA_SPEF="none"))
        for label, period in (("A", 1.0), ("B", 2.0)):
            out = self.record(label, "sta-postroute-nospef")
            self.assertEqual(json.loads((out / "run.json").read_text())["clock_period_ns"], period)
            req = json.loads((out / "sta-request.json").read_text())
            self.assertEqual(req["constraints"]["clock_period_ns"], period)
            self.assertNotIn("spef", req)
            self.assertEqual(json.loads((out / "sta.json").read_text())["period"], period)
            self.assertNotIn("rcx-rules-", (out / "tool-versions.txt").read_text())
            self.assertEqual((out / "openroad-logs/fixture/stdout.log").read_text(), "STA for " + label)
        self.assertEqual(self.calls.read_text().splitlines(), ["sta", "sta"])
        self.assertFalse((self.root / "pdk/corner-owner").exists())

    def test_interrupted_sta(self):
        for label, prefix, sig, code in (
            ("outer-timeout", ["timeout", "3"], signal.SIGTERM, 124),
            ("interrupt", [], signal.SIGINT, 130),
        ):
            with self.subTest(label=label):
                gate = self.root / label
                proc = self.start(label, prefix=prefix, STA_SPEF="none", PAUSE=str(gate))
                try:
                    worker = self.wait_for_sta(proc, gate)
                    if not prefix:
                        proc.send_signal(sig)
                    self.finish(proc, code)
                    with self.assertRaises(ProcessLookupError):
                        os.kill(worker, 0)
                    out = self.record(label, "sta-postroute-nospef")
                    rec = json.loads((out / "run.json").read_text())
                    self.assertEqual((rec["outcome"], rec["failed_stage"], rec["exit_code"]),
                                     ("did_not_finish", "sta", 128 + sig))
                    self.assertIn(sig.name, rec["failure_reason"])
                    self.assertIsNotNone(rec["stages"]["sta"]["wall_seconds"])
                    self.assertEqual((out / "openroad-logs/fixture/stdout.log").read_text(),
                                     f"STA for {label} stopped")
                    self.assertFalse((out / "sta.json").exists())
                    self.assertFalse(list((self.flow / "sta-postroute-work").iterdir()))
                finally:
                    gate.with_suffix(".release").touch()
                    proc.communicate(timeout=20)

    def test_design_identity(self):
        n4 = SYNTH.replace("n8", "n4")
        self.finish(self.start("wrong", n4), 2)
        self.assertFalse(self.calls.exists())
        self.assertFalse(self.record("wrong", size=4).exists())
        self.route["synth_record"] = n4
        (self.routed / "run.json").write_text(json.dumps(self.route))
        self.finish(self.start("derived", STA_SPEF="none"))
        out = self.record("derived", "sta-postroute-nospef", 4)
        self.assertEqual(json.loads((out / "run.json").read_text())["synth_record"], n4)
        self.assertIn(n4, (out / "inputs.sha256").read_text())

    def test_failed_sta_retains_engine_log(self):
        self.finish(self.start("failed", MODE="sta-fail", STA_SPEF="none"), 3)
        out = self.record("failed", "sta-postroute-nospef")
        rec = json.loads((out / "run.json").read_text())
        self.assertEqual((rec["outcome"], rec["klt_exit_code"]), ("did_not_finish", 3))
        self.assertEqual((out / "openroad-logs/fixture/stdout.log").read_text(), "STA for failed")
        self.assertIn("STA failed", (out / "klt.stderr.txt").read_text())

    def test_sta_without_report(self):
        self.finish(self.start("empty-sta", MODE="empty-report", STA_SPEF="none"), 1)
        rec = json.loads((self.record("empty-sta", "sta-postroute-nospef") / "run.json").read_text())
        self.assertEqual((rec["outcome"], rec["failed_stage"], rec["klt_exit_code"]), ("did_not_finish", "sta", 0))


if __name__ == "__main__":
    unittest.main()
