"""Run the timed stages of sta-postroute.sh in its reserved work and record directories."""
import hashlib
import json
import math
import os
import shutil
import signal
import subprocess
import sys
import time
from contextlib import ExitStack, suppress
from datetime import datetime, timezone
from pathlib import Path

FLOW = Path(__file__).resolve().parent
sys.path.insert(0, str(FLOW))  # python3 -I omits the script directory
from record_common import copy_artifact, sha256, timing

RULES_IMAGE = "openroad/orfs@sha256:bb7f31697fb8466ab61852fc796376cc16d9df38f762ccb733218b8a5e55824b"
RULES_PATH = "/OpenROAD-flow-scripts/flow/platforms/asap7/rcx_patterns.rules"
RULES_SHA = "32a117e5e866d3de1406e8f18d65b6f1857781f156638941a4769e25ef5252cc"
# Both `openroad` Docker wrappers forward OPENROAD_* into the container, so this
# variable identifies the containers this run started, whoever stops the client.
MARKER = "OPENROAD_RUNNER_INVOCATION"
GROUP_GRACE_S = 10  # for a wrapper's own cleanup helpers, before SIGKILL
CONTAINER_STOP_S = 60
DOCKER_CALL_S = 10


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def loadavg():
    return " ".join(Path("/proc/loadavg").read_text().split()[:3])


def version(command):
    try:
        result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, timeout=30, check=True)
        return result.stdout.strip().splitlines()[0]
    except (OSError, subprocess.SubprocessError, IndexError):
        return "unavailable"


def record_inputs(work, out, def_rec, synth, pdk, klt, extracted):
    macros = FLOW.parent / "macros"
    files = [out / "sta-request.json", FLOW / "sta-postroute-request.json", FLOW / "sta-postroute-rcx.tcl",
             macros / "npu_sram_bank.lef", *(macros / f"npu_sram_bank_{c}.lib" for c in ("ss", "tt", "ff")),
             def_rec / "npu_top.def.gz", synth / "npu_top_synth.v"]
    with (out / "inputs.sha256").open("w") as log:
        for path in files:
            print(f"{sha256(path)}  {os.path.relpath(path, out)}", file=log)

    # bin/openroad is the thread-capping shim. Identify the launcher it execs.
    search = [p for p in os.get_exec_path() if p != str(FLOW / "bin")]
    launcher = shutil.which("openroad", path=os.pathsep.join(search))
    with (out / "tool-versions.txt").open("w") as log:
        print("klt:", version([*klt, "--version"]), file=log)
        print("openroad:", version(["openroad", "-version"]), file=log)
        print("openroad-launcher:", launcher or "unavailable", file=log)
        if launcher:
            print("openroad-launcher-sha256:", sha256(launcher), file=log)
        if extracted:
            print("rcx-rules-image:", RULES_IMAGE, file=log)
            print("rcx-rules-expected-sha256:", RULES_SHA, file=log)
        for label, pattern in (("pdk-liberty", "lib/*.lib"), ("pdk-lef", "views/*.lef")):
            for path in sorted(pdk.glob(pattern)):
                print(f"{label}: {sha256(path)}  {path.name}", file=log)
        print(f"def-sha256-decompressed: {sha256(work / 'sta-inputs/npu_top.def')}  npu_top.def", file=log)


def drain_group(pgid):
    """Let a cancelled stage's helpers finish; kill those still there after the grace."""
    deadline = time.monotonic() + GROUP_GRACE_S
    with suppress(ProcessLookupError):
        while time.monotonic() < deadline:
            os.killpg(pgid, 0)
            time.sleep(0.1)
        os.killpg(pgid, signal.SIGKILL)


def docker(*args):
    # A new session: a repeated Ctrl-C must not cancel the cleanup itself.
    return subprocess.run(["docker", *args], capture_output=True, text=True, check=True,
                          timeout=DOCKER_CALL_S, start_new_session=True).stdout


def stop_containers(marker):
    """Remove this run's containers. Return None once none is left, else why that is unconfirmed."""
    entry = f"{MARKER}={marker}"
    deadline = time.monotonic() + CONTAINER_STOP_S
    while True:
        ids, found, problem = [], False, None
        try:
            ids = docker("ps", "--all", "--quiet", "--no-trunc").split()
        except FileNotFoundError:
            return None  # no Docker CLI, so no container of ours
        except (OSError, subprocess.SubprocessError) as error:
            problem = str(error)
        for cid in ids:
            try:
                if entry in (json.loads(docker("inspect", "--format", "{{json .Config.Env}}", cid)) or []):
                    found = True
                    docker("rm", "--force", cid)
            except (OSError, subprocess.SubprocessError, ValueError) as error:
                problem = str(error)  # it may have just exited: look again
        if not found and not problem:
            return None
        if time.monotonic() >= deadline:
            return problem or "container still present"
        time.sleep(0.5)


class RunInterrupted(Exception):
    """The runner was cancelled by its caller."""


class Stages:
    """Keep the tool status and host timing of each command, including failed attempts."""

    def __init__(self, timeout, marker):
        self.timeout = timeout
        self.marker = marker
        self.unstopped = None  # why a container may still be running
        self.current = "inputs"
        self.results = {}
        self.process = None
        self.interrupted = None
        self.in_command = False

    def interrupt(self, signum, frame):
        if self.interrupted is not None:
            return
        self.interrupted = signal.Signals(signum)
        if not self.in_command:
            self.check_interrupted()
        if self.process is not None:
            self.process.terminate()  # GNU timeout forwards TERM to the stage group.

    def check_interrupted(self):
        if self.interrupted is not None:
            raise RunInterrupted(f"runner received {self.interrupted.name}")

    def run(self, name, command, time_log, stdout, stderr=None, env=None):
        self.check_interrupted()
        self.current = name
        # timeout leads its own group. Keep GNU time alive to reap and measure
        # the tool when the group receives TERM, including on an inner deadline.
        argv = ["timeout", "--kill-after=60", str(self.timeout),
                "env", "--ignore-signal=TERM", "time", "-v", "-o", time_log,
                "env", "--default-signal=TERM", *command]
        # record_common parses the labels in GNU time's verbose output.
        env = {**(os.environ if env is None else env), "LC_ALL": "C", MARKER: self.marker}
        with ExitStack() as streams:
            output = streams.enter_context(stdout.open("wb"))
            errors = streams.enter_context(stderr.open("wb")) if stderr else subprocess.STDOUT
            self.in_command = True
            try:
                with subprocess.Popen(argv, stdout=output, stderr=errors, env=env, start_new_session=True) as process:
                    self.process = process
                    if self.interrupted is not None:  # signal arrived during launch
                        process.terminate()
                    code = process.wait()
                    cancelled = self.interrupted is not None or code in (124, -signal.SIGKILL)
                    if cancelled:
                        # A tool can exit on TERM before all of its helpers do.
                        drain_group(process.pid)
                    if cancelled or code:
                        # The Docker client can be gone while its engine still runs.
                        self.unstopped = stop_containers(self.marker)
            finally:
                self.process = None
                self.in_command = False
        wall, peak, _ = timing(time_log.parent, time_log.name)
        code = 128 - code if code < 0 else code
        self.results[name] = {"exit_code": code, "wall_seconds": wall, "host_peak_rss_kib": peak}
        self.check_interrupted()
        if code:
            raise subprocess.CalledProcessError(code, command)


def normalized_sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as spef:
        for line in spef:
            if not line.startswith((b"*DATE ", b"*DATE\t")):
                digest.update(line)
    return digest.hexdigest()


def extract_spef(stages, work, out, pdk):
    inputs = work / "sta-inputs"
    logs = out / "spef-derivation"
    logs.mkdir()
    rules = work / "rcx_patterns.rules"
    time_log = logs / "time-v-rules.txt"
    stages.run("rcx-rules", ["docker", "run", "--rm", "--platform", "linux/amd64", RULES_IMAGE, "cat", RULES_PATH],
               time_log, rules, logs / "rules.stderr.txt")
    actual = sha256(rules)
    if actual != RULES_SHA:
        raise ValueError(f"rcx_patterns.rules sha256 {actual}, expected {RULES_SHA}")

    env = dict(os.environ, OPENROAD_RCX_TECH_LEF=str(pdk / "views/asap7_tech_1x.lef"),
               OPENROAD_RCX_CELL_LEF=str(pdk / "views/asap7sc7p5t_28_R.lef"),
               OPENROAD_RCX_MACRO_LEF=str(inputs / "npu_sram_bank.lef"),
               OPENROAD_RCX_DEF=str(inputs / "npu_top.def"), OPENROAD_RCX_RULES=str(rules))
    hashes = []
    with (logs / "determinism.txt").open("w") as log:
        print(f"rules: {actual}  rcx_patterns.rules ({RULES_IMAGE})", file=log)
        for i in (1, 2):
            spef = work / f"npu_top-pass{i}.spef"
            env["OPENROAD_RCX_SPEF"] = str(spef)
            time_log = logs / f"time-v-{i}.txt"
            stages.run(f"rcx-pass-{i}", ["openroad", "-no_init", "-exit", FLOW / "sta-postroute-rcx.tcl"],
                       time_log, logs / f"rcx-{i}.log", env=env)
            if not spef.is_file() or spef.stat().st_size == 0:
                raise ValueError("OpenRCX exited 0 without a nonempty SPEF")
            hashes.append(normalized_sha(spef))
            print(f"pass {i}: {sha256(spef)}  npu_top.spef", file=log)
            print(f"pass {i} without *DATE: {hashes[-1]}", file=log)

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
    period, mode, *klt = sys.argv[5:]
    timeout = stages.timeout
    pdk_root = Path(os.environ["PDK_ROOT"])
    pdk = pdk_root / "asap7/asap7sc7p5t_28"
    request = json.loads((FLOW / "sta-postroute-request.json").read_text())
    period = float(period)
    if not math.isfinite(period) or period <= 0:
        sys.exit("PERIOD_NS must be positive and finite")
    if timeout < 0:
        sys.exit("FLOW_TIMEOUT_S must be nonnegative")
    request["constraints"]["clock_period_ns"] = period
    if mode == "none":
        del request["spef"]
    request_path = work / "sta-request.json"
    meta = {
        "schema": "sta-postroute-record/1", "record_id": out.name,
        "def_record": str(def_rec), "synth_record": str(synth), "clock_period_ns": period,
        "spef": mode, "corners_requested": request["pdk"]["corners"], "flow_timeout_s": timeout,
        "started_utc": utc_now(), "loadavg_before": loadavg(),
    }
    rc = 0
    try:
        with ExitStack() as handlers:
            for sig in (signal.SIGTERM, signal.SIGINT):
                handlers.callback(signal.signal, sig, signal.SIG_IGN)  # finish archiving after cancellation
                signal.signal(sig, stages.interrupt)
            request_path.write_text(json.dumps(request, indent=2) + "\n")
            shutil.copyfile(request_path, out / request_path.name)
            record_inputs(work, out, def_rec, synth, pdk, klt, mode == "extracted")
            if mode == "extracted":
                extract_spef(stages, work, out, pdk)

            report = out / "sta.json"
            stages.run("sta", [*klt, "sta", request_path, "--pdk", "asap7", "--pdk-root", pdk_root, "--format", "json"],
                       out / "time-v.txt", report, out / "klt.stderr.txt")
            response = json.loads(report.read_bytes())
            if not isinstance(response, dict) or response.get("status") != "ok":
                raise ValueError("klt sta returned a report without status ok")
    except (RunInterrupted, subprocess.CalledProcessError, ValueError, OSError) as error:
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
    stages = Stages(int(os.environ.get("FLOW_TIMEOUT_S") or 3600), str(work))
    try:
        sys.exit(run(stages, work, out, def_rec, synth))
    finally:
        if not stages.unstopped:  # an engine that may be live still owns its files
            shutil.rmtree(work)
        if not any(out.iterdir()):
            out.rmdir()
