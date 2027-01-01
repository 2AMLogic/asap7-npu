"""Run the timed stages of sta-postroute.sh in its reserved work and record directories."""
import json
import math
import os
import shutil
import signal
import subprocess
import sys
import time
import zlib
from contextlib import ExitStack, suppress
from datetime import datetime, timezone
from pathlib import Path

FLOW = Path(__file__).resolve().parent
sys.path.insert(0, str(FLOW))  # python3 -I omits the script directory
from record_common import copy_artifact, sha256, timing
from spef_common import spef_digests, unpack_spef

RULES_IMAGE = "openroad/orfs@sha256:bb7f31697fb8466ab61852fc796376cc16d9df38f762ccb733218b8a5e55824b"
RULES_PATH = "/OpenROAD-flow-scripts/flow/platforms/asap7/rcx_patterns.rules"
RULES_SHA = "32a117e5e866d3de1406e8f18d65b6f1857781f156638941a4769e25ef5252cc"
TECH_LEF = "asap7_tech_1x.lef"
CELL_LEF = "asap7sc7p5t_28_R.lef"
DATE_LINE = (b"*DATE ", b"*DATE\t")
GROUP_GRACE_S = 10  # for a wrapper's own cleanup helpers, before SIGKILL
CONTAINER_STOP_S = 60
DOCKER_CALL_S = 10


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def loadavg():
    return " ".join(Path("/proc/loadavg").read_text().split()[:3])


def version(stages, name, command, work):
    output = work / f"{name}.txt"
    try:
        stages.run(name, command, work / f"{name}.time", output, timeout=min(stages.timeout or 30, 30))
        with output.open(errors="replace") as stream:
            result = next((line.strip() for line in stream if line.strip()), "unavailable")
    except subprocess.CalledProcessError as error:
        if stages.unstopped or error.returncode in (124, 137):
            raise
        result = "unavailable"  # a launcher need not implement its version option
    stages.current = "inputs"
    return result


def record_inputs(stages, work, out, def_rec, def_sha, synth, pdk, klt, mode, source):
    macros = FLOW.parent / "macros"
    def_archive = def_rec / "npu_top.def.gz"
    files = [out / "sta-request.json", FLOW / "sta-postroute-request.json", FLOW / "sta-postroute-rcx.tcl",
             FLOW / "spef_common.py",
             macros / "npu_sram_bank.lef", *(macros / f"npu_sram_bank_{c}.lib" for c in ("ss", "tt", "ff")),
             def_archive, synth / "npu_top_synth.v"]
    if source is not None:
        files.extend(source / name for name in ("inputs.sha256", "tool-versions.txt",
                                                "spef-derivation/determinism.txt", "npu_top.spef.gz"))
    with (out / "inputs.sha256").open("w") as log:
        for path in files:
            # Record the compressed DEF digest verified in scratch during setup.
            digest = def_sha if path == def_archive else sha256(path)
            print(f"{digest}  {os.path.relpath(path, out)}", file=log)

    # bin/openroad is the thread-capping shim. Identify the launcher it execs.
    search = [p for p in os.get_exec_path() if p != str(FLOW / "bin")]
    launcher = shutil.which("openroad", path=os.pathsep.join(search))
    with (out / "tool-versions.txt").open("w") as log:
        print("klt:", version(stages, "klt-version", [*klt, "--version"], work), file=log)
        print("openroad:", version(stages, "openroad-version", ["openroad", "-version"], work), file=log)
        print("openroad-launcher:", launcher or "unavailable", file=log)
        if launcher:
            print("openroad-launcher-sha256:", sha256(launcher), file=log)
        if mode == "extracted":
            if os.environ.get("STA_RCX_RULES"):
                print("rcx-rules-file:", os.environ["STA_RCX_RULES"], file=log)
            else:
                print("rcx-rules-image:", RULES_IMAGE, file=log)
            print("rcx-rules-expected-sha256:", RULES_SHA, file=log)
        for label, pattern in (("pdk-liberty", "lib/*.lib"), ("pdk-lef", "views/*.lef")):
            for path in sorted(pdk.glob(pattern)):
                print(f"{label}: {sha256(path)}  {path.name}", file=log)
        print(f"def-sha256-decompressed: {sha256(work / 'sta-inputs/npu_top.def')}  npu_top.def", file=log)


def drain_group(pgid, deadline):
    """Let a cancelled stage's helpers finish; kill those still there after the grace."""
    deadline = min(deadline, time.monotonic() + GROUP_GRACE_S)
    with suppress(ProcessLookupError):
        while (remaining := deadline - time.monotonic()) > 0:
            os.killpg(pgid, 0)
            time.sleep(min(0.1, remaining))
        os.killpg(pgid, signal.SIGKILL)


def stop_containers(cli, label, deadline):
    """Remove this run's containers. Return None once none is left, else why that is unconfirmed."""
    def docker(*args):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("container cleanup deadline expired")
        return subprocess.run([cli, *args], capture_output=True, text=True, check=True,
                              timeout=min(DOCKER_CALL_S, remaining), start_new_session=True).stdout

    problem = "container cleanup deadline expired"
    while time.monotonic() < deadline:
        try:
            ids = docker("ps", "--all", "--quiet", "--no-trunc", "--filter", f"label={label}").split()
            if not ids:
                return None
            docker("rm", "--force", *ids)
        except (OSError, subprocess.SubprocessError) as error:
            problem = str(error)  # a wrapper may have already removed it: list again
            time.sleep(min(0.5, max(0, deadline - time.monotonic())))
    return problem


class RunInterrupted(Exception):
    """The runner was cancelled by its caller."""


class Stages:
    """Keep the tool status and host timing of each command, including failed attempts."""

    def __init__(self, timeout, work):
        self.timeout = timeout
        self.docker_used = work / "docker-used"
        self.docker = shutil.which("docker")
        self.label = f"org.2amlogic.asap7-npu.sta-run={work}"
        self.env = dict(os.environ, LC_ALL="C", OPENROAD_RUNNER_INVOCATION=str(work))
        if self.docker:
            self.env.update(PATH=f"{FLOW / 'sta-postroute-bin'}:{self.env['PATH']}",
                            STA_DOCKER_CLI=os.path.abspath(self.docker), STA_DOCKER_LABEL=self.label)
        self.unstopped = None  # why a container may still be running
        self.current = "inputs"
        self.results = {}
        self.process = None
        self.interrupted = None
        self.interrupted_at = None
        self.in_command = False

    def interrupt(self, signum, frame):
        if self.interrupted is not None:
            return
        self.interrupted = signal.Signals(signum)
        self.interrupted_at = time.monotonic()
        if not self.in_command:
            self.check_interrupted()
        if self.process is not None:
            self.process.terminate()  # GNU timeout forwards TERM to the stage group.

    def check_interrupted(self):
        if self.interrupted is not None:
            raise RunInterrupted(f"runner received {self.interrupted.name}")

    def run(self, name, command, time_log, stdout, stderr=None, env=None, timeout=None):
        self.check_interrupted()
        self.current = name
        limit = self.timeout if timeout is None else timeout
        # timeout leads its own group. Keep GNU time alive to reap and measure
        # the tool when the group receives TERM, including on an inner deadline.
        argv = ["timeout", f"--kill-after={CONTAINER_STOP_S}", str(limit),
                "env", "--ignore-signal=TERM", "time", "-v", "-o", time_log,
                "env", "--default-signal=TERM", *command]
        # record_common parses the labels in GNU time's verbose output.
        env = {**self.env, **(env or {})}
        with ExitStack() as streams:
            output = streams.enter_context(stdout.open("wb"))
            errors = streams.enter_context(stderr.open("wb")) if stderr else subprocess.STDOUT
            self.in_command = True
            try:
                started = time.monotonic()
                with subprocess.Popen(argv, stdout=output, stderr=errors, env=env, start_new_session=True) as process:
                    self.process = process
                    if self.interrupted is not None:  # signal arrived during launch
                        process.terminate()
                    code = process.wait()
                    cancelled = self.interrupted is not None or code in (124, 137, -signal.SIGKILL)
                    if cancelled or code:
                        # The client may already have spent part of the stop budget exiting.
                        stopping = self.interrupted_at or time.monotonic()
                        if cancelled and limit and stopping - started >= limit:
                            stopping = started + limit
                        deadline = stopping + CONTAINER_STOP_S
                        if cancelled:
                            # A tool can exit on TERM before all of its helpers do.
                            drain_group(process.pid, deadline)
                        if self.docker_used.exists():
                            # The client can be gone while its engine still runs.
                            self.unstopped = stop_containers(self.docker, self.label, deadline)
            finally:
                self.process = None
                self.in_command = False
        wall, peak, _ = timing(time_log.parent, time_log.name)
        code = 128 - code if code < 0 else code
        self.results[name] = {"exit_code": code, "wall_seconds": wall, "host_peak_rss_kib": peak}
        self.check_interrupted()
        if code:
            raise subprocess.CalledProcessError(code, command)


def check_extraction_pin(source, pins, path, actual, recorded_name=None):
    recorded_name = recorded_name or path.name
    hashes = []
    for pin in pins:
        digest, _, filename = pin.partition("  ")
        if Path(filename).name == recorded_name:
            hashes.append(digest)
    if hashes != [actual]:
        raise ValueError(f"{path.name} has SHA-256 {actual}, but {source} records {hashes} for {recorded_name}")


def restore_spef(source, target, def_rec, def_sha, macro_lef, pdk):
    """Bind the archived first pass to the extraction geometry and both normalized passes."""
    pins = (source / "inputs.sha256").read_text().splitlines()
    check_extraction_pin(source, pins, def_rec / "npu_top.def.gz", def_sha)
    check_extraction_pin(source, pins, macro_lef, sha256(macro_lef))
    versions = (source / "tool-versions.txt").read_text().splitlines()
    pdk_pins = [line.removeprefix("pdk-lef: ") for line in versions if line.startswith("pdk-lef: ")]
    # OpenRCX reads the named files below. STA uses the replay PDK's mapped views.
    descriptor = pdk.parent / "klt-pdk.json"
    try:
        views = json.loads(descriptor.read_text())["views"][pdk.name]
        tech_lef = pdk.parent / views["tech_lef"]["nom"]
        cell_lef = pdk.parent / views["cell_lef"]
    except (KeyError, TypeError) as error:
        raise ValueError(f"{descriptor} lacks the nominal technology and cell LEF mapping for {pdk.name}") from error
    check_extraction_pin(source, pdk_pins, tech_lef, sha256(tech_lef), TECH_LEF)
    check_extraction_pin(source, pdk_pins, cell_lef, sha256(cell_lef), CELL_LEF)
    raw, normalized = unpack_spef(source / "npu_top.spef.gz", target, DATE_LINE)
    evidence = (source / "spef-derivation/determinism.txt").read_text().splitlines()
    expected = [f"pass 1: {raw}  npu_top.spef",
                *(f"pass {i} without *DATE: {normalized}" for i in (1, 2))]
    if not all(pin in evidence for pin in expected):
        raise ValueError(f"{source} SPEF does not match the recorded OpenRCX passes")


def extract_spef(stages, work, out, pdk):
    inputs = work / "sta-inputs"
    logs = out / "spef-derivation"
    logs.mkdir()
    rules = work / "rcx_patterns.rules"
    time_log = logs / "time-v-rules.txt"
    local_rules = os.environ.get("STA_RCX_RULES")
    command = (["cat", "--", local_rules] if local_rules else
               ["docker", "run", "--rm", "--platform", "linux/amd64", RULES_IMAGE, "cat", RULES_PATH])
    stages.run("rcx-rules", command, time_log, rules, logs / "rules.stderr.txt")
    actual = sha256(rules)
    if actual != RULES_SHA:
        raise ValueError(f"rcx_patterns.rules sha256 {actual}, expected {RULES_SHA}")

    env = dict(OPENROAD_RCX_TECH_LEF=str(pdk / "views" / TECH_LEF),
               OPENROAD_RCX_CELL_LEF=str(pdk / "views" / CELL_LEF),
               OPENROAD_RCX_MACRO_LEF=str(inputs / "npu_sram_bank.lef"),
               OPENROAD_RCX_DEF=str(inputs / "npu_top.def"), OPENROAD_RCX_RULES=str(rules))
    hashes = []
    with (logs / "determinism.txt").open("w") as log:
        print(f"rules: {actual}  rcx_patterns.rules ({local_rules or RULES_IMAGE})", file=log)
        for i in (1, 2):
            spef = work / f"npu_top-pass{i}.spef"
            env["OPENROAD_RCX_SPEF"] = str(spef)
            time_log = logs / f"time-v-{i}.txt"
            stages.run(f"rcx-pass-{i}", ["openroad", "-no_init", "-exit", FLOW / "sta-postroute-rcx.tcl"],
                       time_log, logs / f"rcx-{i}.log", env=env)
            if not spef.is_file() or spef.stat().st_size == 0:
                raise ValueError("OpenRCX exited 0 without a nonempty SPEF")
            with spef.open("rb") as stream:
                raw, normalized = spef_digests(stream, DATE_LINE)
            hashes.append(normalized)
            print(f"pass {i}: {raw}  npu_top.spef", file=log)
            print(f"pass {i} without *DATE: {normalized}", file=log)

    stages.current = "spef-compare"
    if hashes[0] != hashes[1]:
        raise ValueError("OpenRCX passes differ after removing *DATE")
    stages.current = "spef-archive"
    spef = inputs / "npu_top.spef"
    (work / "npu_top-pass1.spef").rename(spef)
    # Publish the accepted stream only after compression completes.
    archive = work / "npu_top.spef.gz"
    copy_artifact(spef, archive, gz=True)
    shutil.move(archive, out / archive.name)


def run(stages, work, out, def_rec, synth):
    def_sha, period, mode, record, *klt = sys.argv[5:]
    source = Path(record) if mode == "replay" else None
    timeout = stages.timeout
    pdk_root = Path(os.environ["PDK_ROOT"])
    request = json.loads((FLOW / "sta-postroute-request.json").read_text())
    pdk = pdk_root / "asap7" / request["pdk"]["cell_library"]
    period = float(period)
    if not math.isfinite(period) or period <= 0:
        sys.exit("PERIOD_NS must be positive and finite")
    request["constraints"]["clock_period_ns"] = period
    if mode == "none":
        del request["spef"]
    request_path = work / "sta-request.json"
    meta = {
        "schema": "sta-postroute-record/1", "record_id": out.name,
        "def_record": str(def_rec), "synth_record": str(synth), "clock_period_ns": period,
        "spef": "none" if mode == "none" else "extracted",
        "corners_requested": request["pdk"]["corners"], "flow_timeout_s": timeout,
        "started_utc": utc_now(), "loadavg_before": loadavg(),
    }
    if source is not None:
        meta["spef_record"] = str(source)
    rc = 0
    try:
        with ExitStack() as handlers:
            for sig in (signal.SIGTERM, signal.SIGINT):
                handlers.callback(signal.signal, sig, signal.SIG_IGN)  # finish archiving after cancellation
                signal.signal(sig, stages.interrupt)
            request_path.write_text(json.dumps(request, indent=2) + "\n")
            shutil.copyfile(request_path, out / request_path.name)
            record_inputs(stages, work, out, def_rec, def_sha, synth, pdk, klt, mode, source)
            if mode == "extracted":
                extract_spef(stages, work, out, pdk)
            elif source is not None:
                stages.current = "spef-restore"
                restore_spef(source, work / request["spef"], def_rec, def_sha, work / request["macros"][0]["lef"], pdk)

            report = out / "sta.json"
            stages.run("sta", [*klt, "sta", request_path, "--pdk", "asap7", "--pdk-root", pdk_root, "--format", "json"],
                       out / "time-v.txt", report, out / "klt.stderr.txt")
            response = json.loads(report.read_bytes())
            if not isinstance(response, dict) or response.get("status") != "ok":
                raise ValueError("klt sta returned a report without status ok")
    except (RunInterrupted, subprocess.CalledProcessError, ValueError, OSError, EOFError, zlib.error) as error:
        rc = error.returncode if isinstance(error, subprocess.CalledProcessError) else 1
        if stages.interrupted is not None:
            rc = 128 + stages.interrupted
        meta.update(failed_stage=stages.current, failure_reason=str(error))
        print(f"{stages.current}: {error}", file=sys.stderr)

    engine_logs = work / ".klt/sta/openroad-logs"
    if engine_logs.is_dir():
        shutil.copytree(engine_logs, out / "openroad-logs")
    report = out / "sta.json"
    if report.is_file() and report.stat().st_size == 0:
        report.unlink()
    last = stages.results.get(stages.current, {})
    meta.update(outcome="did_not_finish" if rc else "finished", exit_code=rc, ended_utc=utc_now(),
                loadavg_after=loadavg(), stages=stages.results, timed_stage=stages.current if last else None,
                wall_seconds=last.get("wall_seconds"), host_peak_rss_kib=last.get("host_peak_rss_kib"),
                klt_exit_code=stages.results.get("sta", {}).get("exit_code"),
                peak_rss_note="GNU time measures the timed host process tree. Container memory is external.")
    if stages.unstopped:
        meta.update(unconfirmed_container_stop=stages.unstopped, retained_scratch=str(work))
        print(f"a container may still be running; scratch kept in {work}: {stages.unstopped}", file=sys.stderr)
    (out / "run.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")
    print(f"sta-postroute.sh: {meta['outcome']} in {out} (exit {rc})", file=sys.stderr)
    return rc


if __name__ == "__main__":
    work, out, def_rec, synth = map(Path, sys.argv[1:5])
    if work.resolve().parent != FLOW / "sta-postroute-work" or out.resolve().parent != FLOW.parent / "records":
        sys.exit("expected private scratch and record directories from sta-postroute.sh")
    stages = Stages(int(os.environ["FLOW_TIMEOUT_S"]), work)
    try:
        sys.exit(run(stages, work, out, def_rec, synth))
    finally:
        if not stages.unstopped:  # an engine that may be live still owns its files
            shutil.rmtree(work)
        if not any(out.iterdir()):
            out.rmdir()
