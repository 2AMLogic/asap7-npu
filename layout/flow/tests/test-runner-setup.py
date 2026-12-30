#!/usr/bin/env python3
"""Run run.sh and sta-preroute.sh, stubbed, through the klt call each makes.

    python3 -I layout/flow/tests/test-runner-setup.py

Plain asserts, standard library only. Run by .github/workflows/flow-tests.yml.

Both runners source layout/flow/runner-setup.sh. Each used to carry its own
copy of the record validation, the append-only guard, the environment
defaults and the PDK-root check, and the copies had drifted: run.sh took a
literal absolute KLT path (what batch-route.sh passes) and sta-preroute.sh
word-split it. This test builds a stand-in checkout -- the real runners, the
setup they source and the view generators, stand-ins for everything that
needs a tool or the PDK -- and runs each runner for real, from its first line
to its last, with a stub `klt` that writes down the arguments and the
environment it was given. Pinned, for both runners:

1. The environment klt is given: what the runner was given, with the three
   defaults or the caller's PDK_ROOT, KLT_CACHE_DIR and OPENROAD_THREADS and
   bin/ first on PATH -- and no other change.
2. The klt command: the PATH default; a word-split override that keeps its
   arguments; and a literal absolute path -- one with a space in it, as
   batch-route.sh passes -- taken as the one command. The record's klt version
   is one probe of that same command.
3. Argument 1 is the synthesis record: N comes from its name, a trailing
   slash is tolerated, and a missing record or a name that does not end in
   -asap7-n<N> stops the runner with exit 2 and a message naming the runner.
4. An existing record directory is refused with exit 2 before the runner
   calls a tool or clears its scratch directory: records are append-only.
5. A cold PDK root is built by make-pdk-root.sh once; a warm one is left
   alone.
6. The record carries the wall time and peak RSS GNU time measured for the
   stub klt, decoded by the code both runners share
   (tests/test-record-common.py).
7. A committed macro view the generators no longer reproduce -- one changed
   byte in any of the LEF and the three Liberty views -- stops the runner
   with exit 1 and its own diagnostic before klt is called and before a
   record exists; with several stale, the LEF is reported before any
   Liberty view and SS before FF (check_macro_views in runner-setup.sh).
8. sta-preroute.sh's request reads the macro views under sta-inputs/: every
   path it names resolves to a file with the committed bytes.
9. One `klt --version` probe per run, counted apart from the stage call, and
   both record outputs (tool-versions.txt and run.json) read it: the stub
   answers each version call with its number, so a second probe would make
   them disagree. A probe that prints nothing, fails or hangs is bounded and
   best effort -- the record carries the empty version and the run still
   succeeds -- and a stage that fails or times out keeps its exit code for
   the caller and its outcome in the record, beside the version.

No PDK, klt, OpenROAD, Yosys or batch-fleet job is involved: the stand-in
synthesis records hold two small files each and the stub klt answers from
PATH. ASAP7 is a predictive PDK, and nothing here is a result.
"""
import datetime
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

FLOW = Path(__file__).resolve().parents[1]
MACROS = FLOW.parent / "macros"
N8 = "rtl/synth/records/2026-10-27-asap7-n8"
N16 = "rtl/synth/records/2026-11-02-asap7-n16"
# Copied from layout/flow into the stand-in checkout: the runners, the setup
# they source, the view generators whose output they compare, and the
# scratch tools they run.
REAL = ("run.sh", "sta-preroute.sh", "runner-setup.sh", "gen-macro-lef.py",
        "gen-macro-lib.py", "macro-lib-params.json", "sample-peak-rss.py",
        "proc_scan.py", "write-record.py", "record_common.py", "bin/openroad")
# bash sets these on the way to a command; they are not the runners' doing.
BASH_OWN = ("SHLVL", "_", "PWD", "OLDPWD")
# runner: its scratch directory, its record directory, the klt verb, the request,
# and what run.json's klt_version is when the probe printed nothing
RUNNERS = {
    "run.sh": ("work", "layout/records/{}-asap7-n{}", "place-and-route", "work/request.json", None),
    "sta-preroute.sh": ("sta-work", "rtl/synth/records/{}-sta-preroute-n{}", "sta", "sta-work/sta-request.json", ""),
}
# The committed macro views the runners regenerate and compare, LEF first as
# runner-setup.sh checks them.
VIEWS = ("npu_sram_bank.lef", "npu_sram_bank_ss.lib", "npu_sram_bank_tt.lib", "npu_sram_bank_ff.lib")
# A version call is counted in its own file and answered with its number; a
# stage call writes down the command, arguments and environment it was given.
# STUB_VERSION_MODE: empty, fail or hang. STUB_STAGE_MODE: fail or hang.
STUB_KLT = r"""if [ "${!#}" = --version ]; then
  n="$(cat "${STUB_KLT_DIR}/version-calls" 2>/dev/null)"
  n=$(( ${n:-0} + 1 ))
  echo "${n}" >"${STUB_KLT_DIR}/version-calls"
  case "${STUB_VERSION_MODE:-}" in
    empty) exit 0 ;;
    fail) echo "stub-klt: no version here" >&2; exit 3 ;;
    hang) exec sleep 1000 ;;
  esac
  echo "stub-klt 0.0.${n}"
  exit 0
fi
printf '%s' "$0" >"${STUB_KLT_DIR}/command"
printf '%s\0' "$@" >"${STUB_KLT_DIR}/argv"
env -0 >"${STUB_KLT_DIR}/env"
case "${STUB_STAGE_MODE:-}" in
  fail) exit 3 ;;
  hang) exec sleep 1000 ;;
esac
echo '{}'
"""
STUB_MAKE_PDK_ROOT = r"""printf '%s\n' "$1" >>"${STUB_DIR}/make-pdk-root.argv"
mkdir -p "$1/asap7/klayout/tech"
echo '{"views": {}}' >"$1/asap7/klt-pdk.json"
: >"$1/asap7/klayout/tech/asap7.map"
"""


def executable(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/bash\n" + body, encoding="utf-8")
    path.chmod(0o755)


class Checkout:
    """A stand-in repository holding both runners, and a way to run them."""

    def __init__(self, root):
        self.root = root
        self.repo = repo = root / "repo"
        flow = self.flow = repo / "layout" / "flow"
        (flow / "bin").mkdir(parents=True)
        for rel in REAL:
            shutil.copy2(FLOW / rel, flow / rel)
        shutil.copytree(MACROS, repo / "layout" / "macros")
        for rec in (N8, N16):
            (repo / rec).mkdir(parents=True)
            (repo / rec / "npu_top_synth.v").write_text("module npu_top(); endmodule\n", encoding="utf-8")
            (repo / rec / "envelope.json").write_text("{}\n", encoding="utf-8")
        # prep-netlist.sh (Yosys) and make-request.py have their own tests; here
        # each only has to leave the files its runner copies into its record.
        executable(flow / "prep-netlist.sh",
                   'mkdir -p "$3"; cp "$1" "$3/npu_top_pnr.v"; echo "{}" >"$3/renames.json"; '
                   'echo y >"$3/tie.ys"\n')
        (flow / "make-request.py").write_text('import sys\nopen(sys.argv[4], "w").write("{}\\n")\n',
                                              encoding="utf-8")
        executable(flow / "sta-add-corners.sh", 'printf \'%s\\n\' "$1" >>"${STUB_DIR}/sta-add-corners.argv"\n')
        # The committed request names the real netlist's macro instances; the
        # stand-in netlist has none, and the runner checks the two agree. Its
        # macro views are kept: they are the paths item 8 resolves.
        committed_request = json.loads((FLOW / "sta-request.json").read_text(encoding="utf-8"))
        (flow / "sta-request.json").write_text(
            json.dumps({"constraints": {"report_instances": []}, "macros": committed_request["macros"]}),
            encoding="utf-8")
        (flow / "sta-constraints.sdc").write_text("", encoding="utf-8")
        # The real script fetches the PDK: record the call, and leave a root the
        # runners' check accepts as built.
        executable(flow / "make-pdk-root.sh", STUB_MAKE_PDK_ROOT)
        executable(root / "fake-bin" / "openroad", 'echo "stub-openroad 2.0"\n')
        executable(root / "fake-bin" / "yosys", 'echo "Yosys (stub)"\n')
        # klt as the PATH default finds it, and as batch-route.sh passes it: a
        # job venv path has a space in it (test-batch-route.py).
        self.path_klt = root / "fake-bin" / "klt"
        self.job_klt = root / "job venv" / "bin" / "klt"
        executable(self.path_klt, STUB_KLT)
        executable(self.job_klt, STUB_KLT)
        self.stub = root / "stub"
        self.stub.mkdir()
        self.tmp = root / "tmp"
        self.tmp.mkdir()
        self.env = {"PATH": f"{root / 'fake-bin'}:{os.environ['PATH']}",
                    "TMPDIR": str(self.tmp), "STUB_DIR": str(self.stub),
                    "STUB_KLT_DIR": str(self.stub)}

    def warm(self, name):
        """A PDK root the runners' check accepts as already built."""
        pdk = self.tmp / name
        (pdk / "asap7" / "klayout" / "tech").mkdir(parents=True)
        (pdk / "asap7" / "klt-pdk.json").write_text('{"views": {}}\n', encoding="utf-8")
        (pdk / "asap7" / "klayout" / "tech" / "asap7.map").touch()
        return pdk

    def run(self, runner, *args, **variables):
        self.given = {**self.env, **{k: str(v) for k, v in variables.items()}}
        return subprocess.run([self.flow / runner, *args], cwd=self.root, env=self.given,
                              capture_output=True, text=True, timeout=120)

    def klt_call(self):
        """The script that ran as klt, the arguments it was given, and its
        environment."""
        command = self.stub.joinpath("command").read_text(encoding="utf-8")
        argv = self.stub.joinpath("argv").read_bytes().split(b"\0")[:-1]
        entries = (kv.decode().split("=", 1) for kv in self.stub.joinpath("env").read_bytes().split(b"\0")[:-1])
        return command, [a.decode() for a in argv], {k: v for k, v in entries if k not in BASH_OWN}

    def environment_klt_should_get(self, pdk_root, cache_dir, threads):
        """What the runner was given, as the setup hands it to klt: bin/ first
        on PATH, the three variables at their defaults or the given values, and
        no KLT (a bash array, which is not passed to commands)."""
        env = {k: v for k, v in self.given.items() if k != "KLT"}
        env["PATH"] = f"{self.flow / 'bin'}:{env['PATH']}"
        env.update(PDK_ROOT=str(pdk_root), KLT_CACHE_DIR=str(cache_dir), OPENROAD_THREADS=str(threads))
        return env

    def pdk_builds(self):
        """The PDK roots make-pdk-root.sh was asked to build, in order."""
        log = self.stub / "make-pdk-root.argv"
        return log.read_text(encoding="utf-8").splitlines() if log.exists() else []

    def version_calls(self):
        """How many times klt was asked for its version."""
        log = self.stub / "version-calls"
        return int(log.read_text(encoding="utf-8")) if log.exists() else 0

    def reset_stubs(self):
        """Forget what the stubs recorded."""
        for f in self.stub.iterdir():
            f.unlink()


def check_version(checkout, runner, record, text, json_version, calls=1):
    """A record's two outputs carry the same klt version, from `calls` probes:
    tool-versions.txt's `klt:` line is the probe's stdout as it stood, and
    run.json's klt_version is what the runner's writer makes of it. Returns
    run.json."""
    out = checkout.repo / record
    line = next(l for l in (out / "tool-versions.txt").read_text(encoding="utf-8").splitlines()
                if l.startswith("klt:"))
    meta = json.loads((out / "run.json").read_text(encoding="utf-8"))
    assert checkout.version_calls() == calls, \
        f"{runner}: {checkout.version_calls()} klt --version calls in {record}, want {calls}"
    assert line == f"klt: {text}", f"{runner}: tool-versions.txt has {line!r}, want 'klt: {text}'"
    assert meta["klt_version"] == json_version, \
        f"{runner}: run.json has klt_version {meta['klt_version']!r}, want {json_version!r}"
    return meta


def check_reaches_klt(checkout, runner, result, command, klt_arguments, pdk_root, cache_dir, threads, record):
    """A run that should have reached klt: which klt ran with what arguments,
    its environment and its record."""
    _, _, verb, request, _ = RUNNERS[runner]
    assert result.returncode == 0, f"{runner}: rc={result.returncode}\n{result.stderr}"
    ran, argv, environ = checkout.klt_call()
    assert (ran, argv) == (str(command), [*klt_arguments, verb, str(checkout.flow / request), "--pdk", "asap7",
                                         "--pdk-root", str(pdk_root), "--format", "json"]), (ran, argv)
    want = checkout.environment_klt_should_get(pdk_root, cache_dir, threads)
    difference = {k: (environ.get(k), want.get(k)) for k in sorted(set(environ) | set(want))
                  if environ.get(k) != want.get(k)}
    assert not difference, f"{runner}: the environment at klt differs (got, want): {difference}"
    corners = (checkout.stub / "sta-add-corners.argv").read_text(encoding="utf-8").splitlines()
    assert corners[-1] == str(pdk_root), f"{runner}: SS/FF corners not added to {pdk_root}: {corners}"
    run_json = checkout.repo / record / "run.json"
    assert run_json.is_file(), f"{runner}: no run.json in {record}\n{result.stderr}"
    meta = check_version(checkout, runner, record, "stub-klt 0.0.1", "stub-klt 0.0.1")
    # GNU time's wall and peak RSS of the stub klt reached the record through
    # the shared decoding (tests/test-record-common.py checks the decoding).
    assert type(meta["wall_seconds"]) is float and meta["wall_seconds"] >= 0, meta
    assert type(meta["peak_rss_kib"]) is int and meta["peak_rss_kib"] > 0, meta
    if runner == "sta-preroute.sh":
        check_sta_views(checkout)


def check_refused(checkout, runner, result, message):
    """A run the setup stopped: exit 2, the message naming the runner, and no
    tool called and no scratch cleared before it."""
    scratch = checkout.flow / RUNNERS[runner][0]
    assert result.returncode == 2, f"{runner}: rc={result.returncode}\n{result.stderr}"
    assert result.stderr.strip() == f"{runner}: {message}", result.stderr
    assert not (checkout.stub / "argv").exists(), f"{runner} called klt first"
    assert checkout.version_calls() == 0, f"{runner} asked klt for its version first"
    assert not checkout.pdk_builds(), f"{runner} built the PDK root first"
    assert (scratch / "keep").is_file(), f"{runner} cleared {scratch.name} first"


def check_stale_views(checkout, runner):
    """Item 7. Change each committed macro view in turn, then several at once,
    and find the runner stopped by check_macro_views before klt and before a
    record: exit 1, and the runner's diagnostic for the first stale view in
    the check's order (die prints the exit status after the message)."""
    record_fmt = RUNNERS[runner][1]
    lef, ss, tt, ff = VIEWS
    for stale, first in [((view,), view) for view in VIEWS] + [(VIEWS, lef), ((ss, tt, ff), ss), ((tt, ff), tt)]:
        checkout.reset_stubs()
        saved = {view: (checkout.repo / "layout/macros" / view).read_bytes() for view in stale}
        try:
            for view in stale:
                (checkout.repo / "layout/macros" / view).write_bytes(saved[view] + b"\n")
            result = checkout.run(runner, RECORD_DATE="stale-view")
        finally:
            for view, content in saved.items():
                (checkout.repo / "layout/macros" / view).write_bytes(content)
        generator = "lef" if first == lef else "lib"
        assert result.returncode == 1, f"{runner}: stale {stale}: rc={result.returncode}\n{result.stderr}"
        assert result.stderr.strip() == (f"{runner}: layout/macros/{first} differs from gen-macro-{generator}.py "
                                         f"output: regenerate and commit it 1"), result.stderr
        assert not (checkout.stub / "argv").exists(), f"{runner}: stale {stale}: called klt"
        assert checkout.version_calls() == 0, f"{runner}: stale {stale}: probed the klt version"
        assert not (checkout.repo / record_fmt.format("stale-view", 8)).exists(), \
            f"{runner}: stale {stale}: wrote a record"


def check_sta_views(checkout):
    """Item 8. sta-preroute.sh's request reads the macro views under sta-inputs/
    -- the LEF regenerated there and the three validated Liberty files copied
    in beside it -- so every path it names resolves to the committed bytes."""
    work = checkout.flow / RUNNERS["sta-preroute.sh"][0]
    macro = json.loads((work / "sta-request.json").read_text(encoding="utf-8"))["macros"][0]
    for rel in (macro["lef"], *macro["lib"].values()):
        staged, committed = work / rel, checkout.repo / "layout/macros" / Path(rel).name
        assert staged.is_file() and staged.read_bytes() == committed.read_bytes(), \
            f"sta-preroute.sh: {rel} does not hold the committed {committed.name}"


def main():
    with tempfile.TemporaryDirectory() as tmp:
        checkout = Checkout(Path(tmp))
        default_pdk = checkout.warm("asap7-npu-pdkroot")
        default_cache = checkout.tmp / "asap7-npu-klt-cache"
        misnamed = "rtl/synth/records/not-a-record"
        (checkout.repo / misnamed).mkdir()
        for name in ("npu_top_synth.v", "envelope.json"):
            shutil.copy2(checkout.repo / N8 / name, checkout.repo / misnamed / name)
        for runner, (scratch, record_fmt, _, _, empty_json) in RUNNERS.items():
            other_pdk = checkout.warm(f"{scratch}-other-root")
            cold_pdk = checkout.tmp / f"{scratch}-cold-root"
            # 1, 2 and 5, one run each: the defaults; a word-split KLT with its
            # arguments and the caller's values, on the n16 record named with a
            # trailing slash; the batch job's literal path, on a cold PDK root
            # and then again on the root it built. Each run starts with the
            # stubs cleared, so its counts are its own.
            checkout.reset_stubs()
            before = datetime.datetime.now(datetime.timezone.utc).date()
            result = checkout.run(runner)
            after = datetime.datetime.now(datetime.timezone.utc).date()
            dated = {d for d in (before, after) if (checkout.repo / record_fmt.format(d, 8)).is_dir()}
            assert len(dated) == 1, f"{runner}: no record dated today under {record_fmt}"
            check_reaches_klt(checkout, runner, result, checkout.path_klt, [], default_pdk, default_cache, 2,
                              record_fmt.format(dated.pop(), 8))
            assert checkout.pdk_builds() == [], f"{runner} rebuilt a warm PDK root"

            checkout.reset_stubs()
            check_reaches_klt(checkout, runner, checkout.run(
                runner, f"{N16}/", KLT="klt --trace", PDK_ROOT=other_pdk,
                KLT_CACHE_DIR=checkout.tmp / "cache-here", OPENROAD_THREADS=8, RECORD_DATE="2000-01-02"),
                checkout.path_klt, ["--trace"], other_pdk, checkout.tmp / "cache-here", 8,
                record_fmt.format("2000-01-02", 16))
            assert checkout.pdk_builds() == [], f"{runner} rebuilt a warm PDK root"

            for date, builds in (("2000-01-03", [str(cold_pdk)]), ("2000-01-04", [])):
                checkout.reset_stubs()
                check_reaches_klt(checkout, runner, checkout.run(
                    runner, KLT=checkout.job_klt, PDK_ROOT=cold_pdk, RECORD_DATE=date),
                    checkout.job_klt, [], cold_pdk, default_cache, 2, record_fmt.format(date, 8))
                assert checkout.pdk_builds() == builds, \
                    f"{runner}: make-pdk-root.sh calls: {checkout.pdk_builds()}"

            # 3 and 4: what the setup refuses, before the runner does anything
            missing = "rtl/synth/records/2026-10-27-asap7-n9"
            existing = record_fmt.format("2000-01-05", 8)
            (checkout.repo / existing).mkdir(parents=True)
            for args, variables, message in (
                    ((missing,), {}, f"not a synthesis record: {missing}"),
                    ((misnamed,), {}, f"record name must end in -asap7-n<N>: {misnamed}"),
                    ((), {"RECORD_DATE": "2000-01-05"},
                     f"{existing} exists; records are append-only: set RECORD_DATE to a new label")):
                checkout.reset_stubs()
                (checkout.flow / scratch).mkdir(exist_ok=True)
                (checkout.flow / scratch / "keep").touch()
                check_refused(checkout, runner, checkout.run(runner, *args, **variables), message)

            # 7 (8 rides on every sta-preroute.sh run that reaches klt)
            check_stale_views(checkout, runner)

            # 9: the one version probe, and a stage that does not finish; each
            #    run writes its own record. A probe that prints nothing, fails
            #    or hangs past its bound leaves the version empty as this
            #    runner spells it, and the stage's exit code the runner's. A
            #    stage that fails or outlives the timeout keeps its exit code
            #    for the caller and in the record, beside the version. (The
            #    stub's report names no artifact, so no record is finished.)
            day = 6
            for variables, rc, text in (
                    ({"STUB_VERSION_MODE": "empty"}, 0, ""),
                    ({"STUB_VERSION_MODE": "fail"}, 0, ""),
                    ({"STUB_VERSION_MODE": "hang", "FLOW_TIMEOUT_S": "2"}, 0, ""),
                    ({"STUB_STAGE_MODE": "fail"}, 3, "stub-klt 0.0.1"),
                    ({"STUB_STAGE_MODE": "hang", "FLOW_TIMEOUT_S": "2"}, 124, "stub-klt 0.0.1")):
                checkout.reset_stubs()
                result = checkout.run(runner, PDK_ROOT=default_pdk, RECORD_DATE=f"2000-01-{day:02d}", **variables)
                record = record_fmt.format(f"2000-01-{day:02d}", 8)
                day += 1
                assert result.returncode == rc, f"{runner} {variables}: rc={result.returncode}, want {rc}\n{result.stderr}"
                meta = check_version(checkout, runner, record, text, text or empty_json)
                assert meta["klt_exit_code"] == rc, f"{runner} {variables}: {meta}"
                if variables.get("STUB_VERSION_MODE") in ("fail", "hang"):
                    code = "3" if variables["STUB_VERSION_MODE"] == "fail" else "124"
                    assert f"{runner}: klt --version exited {code}" in result.stderr, f"{runner} {variables}: {result.stderr}"

    print("test-runner-setup: all checks passed")


if __name__ == "__main__":
    main()
