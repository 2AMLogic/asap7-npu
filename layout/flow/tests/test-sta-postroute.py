#!/usr/bin/env python3
"""Exercise the post-route evidence runner with small routed inputs and stand-in tools."""
import gzip
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import contextmanager, suppress
from pathlib import Path
from unittest.mock import patch

FLOW = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FLOW))  # python3 -I omits the script directory
import record_common

DEF_RECORD = "layout/records/fixture-route"
SYNTH = "rtl/synth/records/2026-10-27-asap7-n8"
RULES = b"fixture rules\n"

KLT = """#!/usr/bin/env python3
import json, os, signal, sys, time
from pathlib import Path
if sys.argv[1:] == ["--version"]:
    if os.environ.get("BLOCK_STAGE") == "klt-version":
        os.execlp("docker", "docker", "run", "klt-fixture")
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
# Check the LEF and three Liberty views generated in sta-inputs/ at the
# paths the post-route STA request reads.
for view in (req["macros"][0]["lef"], *req["macros"][0]["lib"].values()):
    assert (request.parent / view).read_bytes() == (Path(os.environ["MACROS"]) / Path(view).name).read_bytes(), view
if "spef" in req:
    assert (request.parent / req["spef"]).read_text().endswith("net 1\\n")
if os.environ.get("MODE") == "empty-report":
    sys.exit()
print(json.dumps({"status": "ok", "period": req["constraints"]["clock_period_ns"]}))
"""

OPENROAD = """#!/bin/bash
set -eu
if [[ " $* " == *' -version '* ]]; then
    if [[ "${BLOCK_STAGE:-}" == openroad-version ]]; then exec cleanup-wrapper; fi
    if [[ "${MODE:-}" == no-version ]]; then exit 2; fi
    echo 'local OpenROAD'
    exit 0
fi
echo "extracting ${OPENROAD_RCX_SPEF##*/}"
echo rcx >> "$CALLS"
[[ "$(cat "$OPENROAD_RCX_DEF")" == "routed design" ]]
case "${ENGINE:-}" in
    wrapper) exec cleanup-wrapper ;;
    client) exec docker run -e OPENROAD_RUNNER_INVOCATION fixture ;;
esac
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

DOCKER = """#!/usr/bin/env python3
import json, os, signal, subprocess, sys, time
from pathlib import Path
state = Path(os.environ["DOCKER_STATE"])
verb, args = sys.argv[1], sys.argv[2:]
rules = args[-1:] == ["/OpenROAD-flow-scripts/flow/platforms/asap7/rcx_patterns.rules"]
if verb == "run" and rules and os.environ.get("BLOCK_STAGE") != "rcx-rules":
    assert any(a.startswith("openroad/orfs@sha256:") for a in args)
    print("unexpected rules" if os.environ.get("MODE") == "bad-rules" else "fixture rules")
elif verb == "run":
    # The engine has its own session: killing the client does not stop it.
    engine = subprocess.Popen(["sleep", "60"], start_new_session=True,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    # Docker imports host variables only for explicit -e arguments.
    env = []
    labels = {}
    for i, arg in enumerate(args):
        if arg == "-e":
            key, sep, value = args[i + 1].partition("=")
            if sep or key in os.environ:
                env.append(f"{key}={value if sep else os.environ[key]}")
        if arg == "--label":
            key, value = args[i + 1].split("=", 1)
            labels[key] = value
    cid = f"{engine.pid:064x}"
    if "--cidfile" in args:
        Path(args[args.index("--cidfile") + 1]).write_text(cid)
    if "CLIENT_TERM_DELAY" in os.environ:
        def stop(signum, frame):
            time.sleep(float(os.environ["CLIENT_TERM_DELAY"]))
            sys.exit(143)
        signal.signal(signal.SIGTERM, stop)
    ready = state.parent / (cid + ".tmp")
    ready.write_text(json.dumps({"pid": engine.pid, "client": os.getpid(), "env": env, "labels": labels}))
    ready.replace(state / cid)
    engine.wait()
elif verb == "ps":
    if os.environ.get("MODE") == "no-version":
        sys.exit("daemon unavailable")
    match = args[args.index("--filter") + 1] if "--filter" in args else None
    for path in state.iterdir():
        labels = json.loads(path.read_text()).get("labels", {})
        if match is None or any(match == f"label={k}={v}" for k, v in labels.items()):
            print(path.name)
elif verb in ("inspect", "container"):
    info = json.loads((state / args[-1]).read_text())
    time.sleep(info.get("inspect_delay", 0.3))  # wrapper exits before its helper finishes
    fmt = args[args.index("--format") + 1]
    print(info["labels"].get(fmt.split('"')[1], "") if ".Config.Labels" in fmt else json.dumps(info["env"]))
elif verb in ("kill", "rm"):
    time.sleep(float(os.environ.get("RM_DELAY", 0)))
    if "STUCK" in os.environ:
        sys.exit("daemon refused")
    os.kill(json.loads((state / args[-1]).read_text())["pid"], signal.SIGKILL)
    (state / args[-1]).unlink()
else:
    sys.exit("unexpected docker " + verb)
"""

# The cancellation half of klt's pinned wrapper: the client is waited on, and a
# background helper checks ownership and kills the container.
CLEANUP_WRAPPER = """#!/bin/bash
set -eu
cid_file="$DOCKER_STATE.cid"
cleanup() {
    cid=$(cat "$cid_file")
    (
        owner=$(docker container inspect --format '{{ index .Config.Labels "org.klayout-tools.openroad-invocation" }}' "$cid")
        [[ "$owner" == mine ]] && docker kill "$cid"
    ) >/dev/null 2>&1 &
    kill "$client" 2>/dev/null || true
}
trap 'cleanup; exit 143' TERM
trap 'cleanup; exit 130' INT
docker run --label org.klayout-tools.openroad-invocation=mine --cidfile "$cid_file" -e OPENROAD_RUNNER_INVOCATION fixture &
client=$!
wait "$client"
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
                       FLOW / "spef_common.py", FLOW / "gen-macro-lef.py", FLOW / "gen-macro-lib.py",
                       FLOW / "macro-lib-params.json"):
            dest = self.flow / source.name
            shutil.copy2(source, dest)
            if source.suffix in {".sh", ".py"}:
                # Substitute only the digest of the miniature rules fixture in this copy.
                dest.write_text(dest.read_text().replace(
                    "32a117e5e866d3de1406e8f18d65b6f1857781f156638941a4769e25ef5252cc",
                    hashlib.sha256(RULES).hexdigest()))
        shutil.copytree(FLOW / "bin", self.flow / "bin")
        shutil.copytree(FLOW / "sta-postroute-bin", self.flow / "sta-postroute-bin")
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
        self.pdk_descriptor = pdk / "asap7/klt-pdk.json"
        self.pdk_descriptor.write_text(json.dumps({"views": {"asap7sc7p5t_28": {
            "tech_lef": {"nom": "asap7sc7p5t_28/views/asap7_tech_1x.lef"},
            "cell_lef": "asap7sc7p5t_28/views/asap7sc7p5t_28_R.lef",
        }}}))
        for rel in ("views/asap7_tech_1x.lef", "views/asap7sc7p5t_28_R.lef", "lib/test.lib"):
            path = pdk / "asap7/asap7sc7p5t_28" / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(path.name)

        bins = self.root / "tools"
        bins.mkdir()
        executable(bins / "klt", KLT)
        executable(bins / "openroad", OPENROAD)
        executable(bins / "docker", DOCKER)
        executable(bins / "cleanup-wrapper", CLEANUP_WRAPPER)
        self.containers = self.root / "containers"
        self.containers.mkdir()
        self.calls = self.root / "calls"
        self.env = {"PATH": f"{bins}:{os.environ['PATH']}", "PDK_ROOT": str(pdk),
                    "DEF_RECORD": DEF_RECORD, "DOCKER_STATE": str(self.containers), "CALLS": str(self.calls),
                    "MACROS": str(self.flow.parent / "macros"), "FLOW_TIMEOUT_S": "15"}

    def start(self, label, *args, prefix=(), **env):
        return subprocess.Popen([*prefix, self.flow / "sta-postroute.sh", *args], cwd=self.root,
                                env={**self.env, "RECORD_DATE": label, **env},
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def finish(self, proc, code=0):
        stdout, stderr = proc.communicate(timeout=25)
        self.assertEqual(proc.returncode, code, stdout + stderr)
        return stderr

    def record(self, label, kind="sta-postroute", size=8):
        return self.root / f"layout/records/{label}-{kind}-asap7-n{size}"

    def test_route_def_pin(self):
        for label, pins in (("missing-pin", {}), ("wrong-pin", {"npu_top.def.gz": "0" * 64})):
            with self.subTest(label=label):
                self.route["artifact_sha256"] = pins
                (self.routed / "run.json").write_text(json.dumps(self.route))
                stderr = self.finish(self.start(label), 1)
                self.assertIn(f"SHA-256 mismatch against {DEF_RECORD}/run.json: {DEF_RECORD}/npu_top.def.gz", stderr)
                self.assertFalse(self.calls.exists())
                self.assertFalse(self.record(label).exists())
                self.assertFalse(list((self.flow / "sta-postroute-work").glob("*")))

    def test_route_pin_checks_snapshot_bytes(self):
        name = "npu_top.def.gz"
        snapshot = self.root / "snapshot"
        snapshot.mkdir()
        damaged = gzip.compress(b"different design", mtime=0)
        copy = record_common.copy_artifact

        def damage_copy(src, dest, gz):
            copy(src, dest, gz)
            Path(dest).write_bytes(damaged)

        # The source still matches run.json. Only the copy is wrong.
        with patch.object(record_common, "copy_artifact", side_effect=damage_copy):
            with self.assertRaisesRegex(ValueError, hashlib.sha256(damaged).hexdigest()):
                record_common.verify_route_artifacts(
                    self.routed, (name,), supplied=self.route["artifact_sha256"], snapshot_dir=snapshot)

    def test_route_refresh_during_setup(self):
        # A valid extraction of the original DEF is also available for replay.
        self.finish(self.start("source"))
        source = self.record("source")
        archive = self.routed / "npu_top.def.gz"
        original = archive.read_bytes()
        pin = self.route["artifact_sha256"]["npu_top.def.gz"]
        replacement = gzip.compress(b"refreshed design", mtime=0)
        refreshed = {**self.route, "artifact_sha256": {
            "npu_top.def.gz": hashlib.sha256(replacement).hexdigest(),
        }}

        # Refresh the route at a deterministic point in PDK setup, after the
        # runner has validated its inputs but before it starts the tools.
        corners = self.flow / "sta-add-corners.sh"
        corners.write_text(corners.read_text() +
                           'mv -- "$REFRESH/npu_top.def.gz" "$DEF_RECORD/npu_top.def.gz"\n'
                           'mv -- "$REFRESH/run.json" "$DEF_RECORD/run.json"\n')
        refresh = self.root / "refresh"
        refresh.mkdir()
        for label, mode, kind, calls in (
            ("extract", "extracted", "sta-postroute", ["rcx", "rcx", "sta"]),
            ("replay", str(source), "sta-postroute", ["sta"]),
            ("no-spef", "none", "sta-postroute-nospef", ["sta"]),
        ):
            with self.subTest(mode=mode):
                archive.write_bytes(original)
                (self.routed / "run.json").write_text(json.dumps(self.route))
                (refresh / archive.name).write_bytes(replacement)
                (refresh / "run.json").write_text(json.dumps(refreshed))
                self.calls.write_text("")
                self.finish(self.start(label, STA_SPEF=mode, REFRESH=str(refresh)))
                self.assertEqual(archive.read_bytes(), replacement)
                self.assertEqual(self.calls.read_text().splitlines(), calls)
                out = self.record(label, kind)
                self.assertEqual(json.loads((out / "run.json").read_text())["outcome"], "finished")
                self.assertIn(f"{pin}  {os.path.relpath(archive, out)}",
                              (out / "inputs.sha256").read_text().splitlines())
                decompressed = hashlib.sha256(b"routed design").hexdigest()
                self.assertIn(f"def-sha256-decompressed: {decompressed}  npu_top.def",
                              (out / "tool-versions.txt").read_text().splitlines())
                self.assertFalse(list((self.flow / "sta-postroute-work").iterdir()))

    def test_native_extraction_requires_the_pinned_rules(self):
        (self.root / "tools/docker").unlink()
        rules = self.root / "local rules"
        rules.write_bytes(RULES)
        self.finish(self.start("native", STA_RCX_RULES=str(rules)))
        out = self.record("native")
        self.assertIn(f"rcx-rules-file: {rules}", (out / "tool-versions.txt").read_text())
        self.assertIn(str(rules), (out / "spef-derivation/determinism.txt").read_text())
        rules.write_bytes(RULES + b"changed")
        self.finish(self.start("wrong-rules", STA_RCX_RULES=str(rules)), 1)
        failed = json.loads((self.record("wrong-rules") / "run.json").read_text())
        self.assertEqual(failed["failed_stage"], "rcx-rules")
        self.assertIn("sha256", failed["failure_reason"])
        self.assertEqual(self.calls.read_text().splitlines(), ["rcx", "rcx", "sta"])

    def test_reuse_extracted_spef(self):
        self.finish(self.start("source"))
        source = self.record("source")
        self.finish(self.start("target", STA_SPEF=str(source), PERIOD_NS="1.0"))
        out = self.record("target")
        run = json.loads((out / "run.json").read_text())
        self.assertEqual(run["spef_record"], str(source.relative_to(self.root)))
        self.assertEqual(run["clock_period_ns"], 1.0)
        self.assertFalse((out / "npu_top.spef.gz").exists())
        self.assertIn(os.path.relpath(source / "tool-versions.txt", out), (out / "inputs.sha256").read_text())
        self.assertIn("spef_common.py", (out / "inputs.sha256").read_text())
        subprocess.run(["sha256sum", "--check", "inputs.sha256"], cwd=out, check=True,
                       stdout=subprocess.DEVNULL)
        self.assertEqual(self.calls.read_text().splitlines(), ["rcx", "rcx", "sta", "sta"])

        # Replay pins the raw first pass as well as both normalized digests, and
        # drops only OpenRCX's own *DATE line. The SDF export asks for less and
        # drops more (test-postroute-sdf.py) and accepts all three of these: a
        # record reduced to its lone `without *DATE:` line, an archive whose
        # *DATE line differs from the recorded first pass, and one whose
        # *DATE-prefixed line the export's filter drops.
        archive = (source / "npu_top.spef.gz").read_bytes()
        determinism = source / "spef-derivation/determinism.txt"
        evidence = determinism.read_text()
        normalized = re.search(r"without \*DATE: ([0-9a-f]{64})", evidence).group(1)
        determinism.write_text(f"without *DATE: {normalized}\n")
        self.finish(self.start("lone-entry", STA_SPEF=str(source)), 1)
        determinism.write_text(evidence)
        (source / "npu_top.spef.gz").write_bytes(gzip.compress(b'*DATE "npu_top-pass2.spef"\nnet 1\n', mtime=0))
        self.finish(self.start("other-date", STA_SPEF=str(source)), 1)
        dated = b'*DATEX "npu_top-pass1.spef"\nnet 1\n'
        (source / "npu_top.spef.gz").write_bytes(gzip.compress(dated, mtime=0))
        first = hashlib.sha256(b'*DATE "npu_top-pass1.spef"\nnet 1\n').hexdigest()
        determinism.write_text(evidence.replace(first, hashlib.sha256(dated).hexdigest()))
        self.finish(self.start("date-like", STA_SPEF=str(source)), 1)
        determinism.write_text(evidence)
        (source / "npu_top.spef.gz").write_bytes(archive)
        for label in ("lone-entry", "other-date", "date-like"):
            failure = json.loads((self.record(label) / "run.json").read_text())
            self.assertEqual((failure["outcome"], failure["failed_stage"]), ("did_not_finish", "spef-restore"))
        self.assertEqual(self.calls.read_text().splitlines(), ["rcx", "rcx", "sta", "sta"])

        # An intact archive paired with a different DEF, then a changed archive
        # paired with the correct DEF. Neither may reach the timing engine.
        pins = source / "inputs.sha256"
        original = pins.read_text()
        pins.write_text(original.replace(self.route["artifact_sha256"]["npu_top.def.gz"], "0" * 64))
        self.finish(self.start("wrong-def", STA_SPEF=str(source)), 1)
        pins.write_text(original)
        (source / "npu_top.spef.gz").write_bytes(gzip.compress(b"different net 1\n"))
        self.finish(self.start("wrong-spef", STA_SPEF=str(source)), 1)
        # A valid gzip header followed by an invalid deflate block.
        archive = gzip.compress(b"net 1\n")
        (source / "npu_top.spef.gz").write_bytes(archive[:10] + b"\x07" + archive[11:])
        self.finish(self.start("damaged", STA_SPEF=str(source)), 1)
        failure = json.loads((self.record("damaged") / "run.json").read_text())
        self.assertEqual((failure["outcome"], failure["failed_stage"]), ("did_not_finish", "spef-restore"))
        self.assertEqual(self.calls.read_text().splitlines().count("sta"), 2)

    def test_replay_requires_extracted_lefs(self):
        self.finish(self.start("source"))
        source = self.record("source")
        views = Path(self.env["PDK_ROOT"]) / "asap7/asap7sc7p5t_28/views"
        macro = self.flow.parent / "macros/npu_sram_bank.lef"
        generator = self.flow / "gen-macro-lef.py"
        for lef in (views / "asap7_tech_1x.lef", views / "asap7sc7p5t_28_R.lef", macro):
            original = lef.read_bytes()
            with self.subTest(lef=lef.name):
                if lef == macro:
                    generator.write_text(generator.read_text().replace("STUB = 0.576", "STUB = 0.720"))
                    lef.write_bytes(subprocess.check_output(["python3", "-I", generator]))
                else:
                    lef.write_bytes(original + b"\nchanged view\n")
                self.assertNotEqual(lef.read_bytes(), original)
                self.finish(self.start(lef.stem, STA_SPEF=str(source)), 1)
                failure = json.loads((self.record(lef.stem) / "run.json").read_text())
                self.assertEqual((failure["outcome"], failure["failed_stage"]), ("did_not_finish", "spef-restore"))
                self.assertIn(lef.name, failure["failure_reason"])
            lef.write_bytes(original)
        self.assertEqual(self.calls.read_text().splitlines(), ["rcx", "rcx", "sta"])

    def test_replay_checks_the_cell_lef_selected_by_sta(self):
        self.finish(self.start("source"))
        source = self.record("source")
        descriptor = json.loads(self.pdk_descriptor.read_text())
        views = descriptor["views"]["asap7sc7p5t_28"]
        cell = self.pdk_descriptor.parent / views["cell_lef"]
        alternate = cell.with_name("alternate.lef")
        shutil.copyfile(cell, alternate)
        views["cell_lef"] = str(alternate.relative_to(self.pdk_descriptor.parent))
        self.pdk_descriptor.write_text(json.dumps(descriptor))
        self.finish(self.start("same-bytes", STA_SPEF=str(source)))
        alternate.write_text("different cell geometry")
        self.finish(self.start("changed-geometry", STA_SPEF=str(source)), 1)
        failure = json.loads((self.record("changed-geometry") / "run.json").read_text())
        self.assertEqual(failure["failed_stage"], "spef-restore")
        self.assertIn(alternate.name, failure["failure_reason"])
        self.assertEqual(self.calls.read_text().splitlines(), ["rcx", "rcx", "sta", "sta"])

    def test_archive_paths_named_after_modes(self):
        self.finish(self.start("source"))
        source = self.record("source")
        for name in ("none", "extracted"):
            with self.subTest(name=name):
                # Relocate the extraction record, keeping its relative input pins valid.
                archive = self.root / name
                shutil.copytree(source, archive)
                with (archive / "inputs.sha256").open("w") as relocated:
                    for line in (source / "inputs.sha256").read_text().splitlines():
                        digest, path = line.split("  ", 1)
                        print(f"{digest}  {os.path.relpath(source / path, archive)}", file=relocated)
                subprocess.run(["sha256sum", "--quiet", "-c", "inputs.sha256"], cwd=archive, check=True)

                self.calls.write_text("")
                explicit = str(archive) if name == "none" else "./extracted"
                self.finish(self.start("replay-" + name, STA_SPEF=explicit))
                self.assertEqual(self.calls.read_text().splitlines(), ["sta"])
                out = self.record("replay-" + name)
                self.assertIn("spef", json.loads((out / "sta-request.json").read_text()))
                self.assertEqual(json.loads((out / "run.json").read_text())["spef_record"], name)

                self.calls.write_text("")
                self.finish(self.start("bare-" + name, STA_SPEF=name))
                expected = ["sta"] if name == "none" else ["rcx", "rcx", "sta"]
                self.assertEqual(self.calls.read_text().splitlines(), expected)
                kind = "sta-postroute-nospef" if name == "none" else "sta-postroute"
                request = json.loads((self.record("bare-" + name, kind) / "sta-request.json").read_text())
                self.assertEqual("spef" in request, name == "extracted")

    def test_extracted(self):
        self.finish(self.start("success", SYNTH))
        out = self.record("success")
        self.assertEqual(json.loads((out / "run.json").read_text())["outcome"], "finished")
        spef = gzip.decompress((out / "npu_top.spef.gz").read_bytes())
        self.assertEqual(spef, b'*DATE "npu_top-pass1.spef"\nnet 1\n')
        normalized = hashlib.sha256(b"net 1\n").hexdigest()
        evidence = (out / "spef-derivation/determinism.txt").read_text().splitlines()
        self.assertEqual([line for line in evidence if line.startswith("pass ")], [
            f"pass 1: {hashlib.sha256(spef).hexdigest()}  npu_top.spef",
            f"pass 1 without *DATE: {normalized}",
            f"pass 2: {hashlib.sha256(spef.replace(b'pass1', b'pass2')).hexdigest()}  npu_top.spef",
            f"pass 2 without *DATE: {normalized}",
        ])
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

    def test_invalid_timeout_allows_corrected_retry(self):
        for value in ("2.5", "-1"):
            with self.subTest(timeout=value):
                self.finish(self.start("retry", FLOW_TIMEOUT_S=value), 2)
                self.assertFalse(self.record("retry").exists())
                self.assertFalse(list((self.flow / "sta-postroute-work").glob("*")))
        self.finish(self.start("retry", FLOW_TIMEOUT_S="5"))

    def test_native_version_option_is_optional(self):
        self.finish(self.start("native", STA_SPEF="none", MODE="no-version"))
        versions = self.record("native", "sta-postroute-nospef") / "tool-versions.txt"
        self.assertIn("openroad: unavailable", versions.read_text())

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

    @contextmanager
    def running_engine(self, label, engine, **env):
        peers = set(self.containers.iterdir())
        proc = self.start(label, ENGINE=engine, **env)
        try:
            deadline = time.monotonic() + 12
            while not (found := set(self.containers.iterdir()) - peers):
                if proc.poll() is not None or time.monotonic() >= deadline:
                    self.fail("stage never started a container")
                time.sleep(0.02)
            self.assertEqual(len(found), 1)
            yield proc, json.loads(found.pop().read_text())
        finally:
            # A failed assertion must still release the independent fixture worker.
            for container in set(self.containers.iterdir()) - peers:
                with suppress(ProcessLookupError):
                    os.kill(json.loads(container.read_text())["pid"], signal.SIGKILL)
                container.unlink(missing_ok=True)
            proc.kill()
            proc.communicate(timeout=20)

    def assert_stopped(self, pid):
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            try:
                if Path(f"/proc/{pid}/stat").read_text().rsplit(") ", 1)[1].startswith("Z"):
                    return
            except FileNotFoundError:
                return
            time.sleep(0.02)
        self.fail("the engine is still running")

    def test_cancelled_extraction_stops_its_container(self):
        # A wrapper with its own cleanup helper, and a bare client that exits
        # while its engine stays active; each by signal and by stage deadline.
        for engine in ("wrapper", "client"):
            for path, limit, code in (("signal", "15", 143), ("deadline", "5", 124)):
                label = f"{engine}-{path}"
                with self.subTest(label=label):
                    other = self.containers / ("f" * 64)
                    other.write_text(json.dumps({"env": ["OPENROAD_RUNNER_INVOCATION=other"], "labels": {}}))
                    with self.running_engine(label, engine, FLOW_TIMEOUT_S=limit) as (proc, container):
                        if path == "signal":
                            proc.send_signal(signal.SIGTERM)
                        self.finish(proc, code)
                        self.assert_stopped(container["pid"])
                    self.assertEqual(list(self.containers.iterdir()), [other])
                    other.unlink()
                    rec = json.loads((self.record(label) / "run.json").read_text())
                    self.assertEqual((rec["failed_stage"], rec["exit_code"]), ("rcx-pass-1", code))
                    self.assertNotIn("unconfirmed_container_stop", rec)
                    self.assertFalse(list((self.flow / "sta-postroute-work").iterdir()))

    def test_cancelled_probes_and_rules_stop_their_containers(self):
        for stage in ("klt-version", "openroad-version", "rcx-rules"):
            for cause, limit, code in (("signal", "15", 143), ("deadline", "2", 124)):
                label = f"{stage}-{cause}"
                with self.subTest(label=label), self.running_engine(
                    label, "", BLOCK_STAGE=stage, FLOW_TIMEOUT_S=limit
                ) as (proc, container):
                    if cause == "signal":
                        proc.terminate()
                    self.finish(proc, code)
                    self.assert_stopped(container["pid"])
                    self.assert_stopped(container["client"])
                    rec = json.loads((self.record(label) / "run.json").read_text())
                    self.assertEqual((rec["failed_stage"], rec["exit_code"]), (stage, code))
                    self.assertNotIn("retained_scratch", rec)
                    self.assertFalse(list((self.flow / "sta-postroute-work").iterdir()))

    def test_cleanup_deadline_on_shared_daemon(self):
        runner = self.flow / "sta-postroute.py"
        runner.write_text(runner.read_text().replace("CONTAINER_STOP_S = 60", "CONTAINER_STOP_S = 2"))
        for i in range(8):
            (self.containers / f"{i:064x}").write_text(json.dumps({"labels": {}, "env": [], "inspect_delay": 1}))
        peers = set(self.containers.iterdir())
        for label, delay in (("responsive", "0"), ("slow-remove", "8")):
            with self.subTest(label=label), self.running_engine(
                label, "client", RM_DELAY=delay, CLIENT_TERM_DELAY="0.5"
            ) as (proc, container):
                start = time.monotonic()
                proc.terminate()
                self.finish(proc, 143)
                self.assertLess(time.monotonic() - start, 4)
                rec = json.loads((self.record(label) / "run.json").read_text())
                self.assertTrue(peers <= set(self.containers.iterdir()))
                if label == "responsive":
                    self.assert_stopped(container["pid"])
                    self.assertNotIn("retained_scratch", rec)
                else:
                    self.assertIn("unconfirmed_container_stop", rec)
                    self.assertTrue(Path(rec["retained_scratch"]).is_dir())

    def test_unstoppable_container_keeps_scratch(self):
        runner = self.flow / "sta-postroute.py"
        runner.write_text(runner.read_text().replace("CONTAINER_STOP_S = 60", "CONTAINER_STOP_S = 2"))
        with self.running_engine("stuck", "client", STUCK="1") as (proc, _):
            proc.send_signal(signal.SIGTERM)
            self.finish(proc, 143)
        rec = json.loads((self.record("stuck") / "run.json").read_text())
        self.assertIn("unconfirmed_container_stop", rec)
        self.assertTrue((Path(rec["retained_scratch"]) / "sta-inputs/npu_top.def").is_file())

    def test_stale_macro_views(self):
        """A committed macro view the generators no longer reproduce (one
        changed byte in any of the four) stops the runner with exit 1 before
        klt or OpenROAD runs, and releases the label it reserved. With several
        stale, the diagnostic names the first in the check's order: the LEF,
        then SS, TT, FF."""
        macros = self.flow.parent / "macros"
        views = ("npu_sram_bank.lef", "npu_sram_bank_ss.lib", "npu_sram_bank_tt.lib", "npu_sram_bank_ff.lib")
        lef, ss, tt, ff = views
        for stale, first in [((view,), view) for view in views] + [(views, lef), ((ss, tt, ff), ss), ((tt, ff), tt)]:
            with self.subTest(stale=stale):
                saved = {name: (macros / name).read_bytes() for name in stale}
                try:
                    for name in stale:
                        (macros / name).write_bytes(saved[name] + b"\n")
                    proc = self.start(first, STA_SPEF="none")
                    stdout, stderr = proc.communicate(timeout=25)
                finally:
                    for name, content in saved.items():
                        (macros / name).write_bytes(content)
                generator = "lef" if first == lef else "lib"
                self.assertEqual(proc.returncode, 1, stdout + stderr)
                self.assertEqual(stderr.strip(), f"sta-postroute.sh: layout/macros/{first} differs from "
                                 f"gen-macro-{generator}.py output: regenerate and commit it 1", stderr)
                self.assertFalse(self.calls.exists())
                self.assertFalse(self.record(first).exists())
                self.assertFalse(list((self.flow / "sta-postroute-work").iterdir()))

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
