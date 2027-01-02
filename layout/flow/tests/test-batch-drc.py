#!/usr/bin/env python3
"""Exercise reservation, scratch cleanup and failed-record publication without a fleet job.

A stream held in the artifact store (issue #212) is fetched with the job's
`klt artifact get` to its path in the tree, on the default path (the stream
attested for item 2) and on an explicit one. Verified 8x8 bytes run; a stream
that is missing from the store, corrupt, another design or another digest
stops before a sequence is reserved. tests/stub_artifact_klt.py stands in for
the artifact verbs.
"""

import hashlib
import json
import os
import re
import runpy
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import venv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
FLOW = Path(__file__).resolve().parents[1]
record_test = runpy.run_path(str(FLOW / "tests/test-drc-record.py"))
check_record, check_no_orphans = record_test["check_record"], record_test["check_no_orphans"]
DATE = "2026-12-30"


def executable(path, body):
    path.write_text("#!/usr/bin/env bash\nset -eu\n" + body)
    path.chmod(0o755)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_external_bootstrap(root, env):
    """Both external shards must check the deck's pin before fetching the asset."""
    flow = root / "layout/flow"
    batch = flow / "batch-external-drc.sh"
    shutil.copy2(FLOW / batch.name, batch)
    candidate = flow / "asap7-drc-deck-candidate.json"
    spec = json.loads((FLOW / candidate.name).read_text())
    shutil.copy2(FLOW.parents[1] / spec["requirements"], root / spec["requirements"])
    # Only the alternate requirements file asks for this (uninstalled) build.
    other_pin = "a" * 40
    (root / "alternate.txt").write_text(f"klayout-tools @ git+https://example.invalid/klt@{other_pin}\n")
    for requirements, error in (("alternate.txt", f"want {other_pin}"), ("bad path", "invalid requirements")):
        candidate.write_text(json.dumps({**spec, "requirements": requirements}))
        for mode in ("flat", "hierarchical"):
            result = subprocess.run([batch, mode, "5"], cwd=root, env=env,
                                    text=True, capture_output=True, timeout=10)
            assert result.returncode != 0 and error in result.stderr, result
            assert (root / "job-out/step.txt").read_text().strip() == "klt-bootstrap", result


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "checkout"
        flow = root / "layout/flow"
        out = root / "layout/tool-scaling"
        scratch = Path(tmp) / "private scratch"
        for directory in (flow, out, scratch):
            directory.mkdir(parents=True)
        for name in ("asap7-drc-deck.json", "batch-drc.sh", "batch-klt.sh", "batch-drc-requirements.txt",
                     "write-drc-record.py", "record_common.py", "layout_custody.py",
                     "sample-peak-rss.py", "supervise.py", "proc_scan.py"):
            shutil.copy2(FLOW / name, flow)
        shutil.copytree(FLOW / "klayout-sync", flow / "klayout-sync")
        batch = flow / "batch-drc.sh"
        writer = flow / "write-drc-record.py"

        # A small deck stands in for the pinned download. Keep the real
        # checksum verification and change only its expected fixture digest.
        deck = root / "fixture.drc"
        deck.write_text("fixture deck\n")
        metadata = flow / "asap7-drc-deck.json"
        spec = json.loads(metadata.read_text())
        assert len(set(spec["rules_missing"])) == 67 and "V1.M1.EN.1" in spec["rules_missing"]
        spec["sha256"] = sha(deck)
        metadata.write_text(json.dumps(spec))

        venv.EnvBuilder(with_pip=False).create(Path(tmp) / "private tools")
        bin_dir = Path(tmp) / "private tools/bin"
        site = Path(subprocess.check_output([bin_dir / "python3", "-Ic",
                    "import sysconfig; print(sysconfig.get_path('purelib'))"], text=True).strip())
        dist = site / "klayout_tools-1.dist-info"
        dist.mkdir()
        pin = (flow / "batch-drc-requirements.txt").read_text().strip().rsplit("@", 1)[1]
        (dist / "METADATA").write_text("Name: klayout-tools\nVersion: 1\n")
        (dist / "direct_url.json").write_text(json.dumps({"vcs_info": {"commit_id": pin}}))
        (dist / "RECORD").write_text(os.path.relpath(bin_dir / "klt", site) + ",,\n")
        private_host = socket.gethostname()
        env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "TMPDIR": str(scratch),
               "PRIVATE_HOST": private_host, "RECORD_HOST_ID": private_host,
               "STUB_STORE": str(Path(tmp) / "artifact store"),
               "STUB_ARTIFACT": str(FLOW / "tests/stub_artifact_klt.py")}
        env.pop("STUB_STORE_FAULT", None)
        package = site / "klayout_tools"
        package.mkdir()
        (package / "env_provenance.py").write_text(
            'import os\n'
            'def opaque_host_id(hostname):\n'
            '    assert hostname == os.environ["PRIVATE_HOST"]\n'
            '    return "host-1234abcd"\n'
        )
        env.pop("KLT_KLAYOUT_BINARY", None)
        executable(bin_dir / "klayout", 'echo "KLayout fixture"\n')
        executable(bin_dir / "curl", '[[ "${@: -2:1}" == -o ]]\ncp fixture.drc "${@: -1}"\n')
        # Emit deterministic GNU time evidence for the child we actually ran.
        executable(bin_dir / "time", '''[[ $1 == -v && $2 == -o ]]
log=$3
shift 3
rc=0
"$@" || rc=$?
if [[ $SCENARIO == missing_timing ]]; then exit "$rc"; fi
printf '	Command being timed: "%s"\\n' "$*" > "$log"
cat >> "$log" <<EOF
Elapsed (wall clock) time (h:mm:ss or m:ss): 0:01.50
Exit status: $rc
EOF
if [[ $SCENARIO != partial_timing ]]; then
    echo 'Maximum resident set size (kbytes): 456' >> "$log"
fi
exit "$rc"
''')
        executable(bin_dir / "klt", '''case "$1" in
--version) echo "klt fixture" ;;
artifact) exec python3 -I "$STUB_ARTIFACT" "$@" ;;
stats)
    if [[ $SCENARIO == slow_stats ]]; then
        exec python3 -c 'import os, pathlib, time; pathlib.Path("started").write_text(str(os.getpid())); time.sleep(15)'
    fi
    echo '{"total":{"flattened_polygon_count":7}}' ;;
cells) : > cells-called; echo '{"cell_count":3}' ;;
drc)
    : > drc-started
    gds=$2
    shift 2
    while [[ $1 != --deck-file ]]; do shift; done
    deck=$2
    args=("$@")
    for ((i = 0; i < ${#args[@]}; i++)); do
        if [[ ${args[i]} == --keep-deck-artifacts ]]; then
            mkdir -p "${args[i+1]}"
            if [[ $SCENARIO == unreadable_log || $SCENARIO == unsearchable_artifacts ]]; then
                ln -s /proc/self/mem "${args[i+1]}/deck-stdout.log"  # a file whose read fails
            else
                echo 'asap7 execution_mode: hierarchical (fixture)' > "${args[i+1]}/deck-stdout.log"
            fi
            if [[ $SCENARIO == unsearchable_artifacts ]]; then chmod 0600 "${args[i+1]}"; fi
        fi
    done
    [[ -f $deck ]]
    echo "engine on $PRIVATE_HOST read $deck using $KLT_KLAYOUT_BINARY (log /opt/private-run/trace)" >&2
    case "$SCENARIO" in
        timeout|unsearchable_artifacts)
            printf '{"error":{"message":"klayout did not complete within 5.0s on %s (deck %s)"}}\\n' "$PRIVATE_HOST" "$deck"
            exit 1 ;;
        oom) echo "std::bad_alloc" >&2; exit 1 ;;
        slow) : > started; sleep 1 ;;
        hang)  # klt over an engine in its own session, holding 60 MB so the sampled peak is its own
            python3 -c 'import os, pathlib, time; os.setsid(); hold = b"x" * 60_000_000; time.sleep(1.5); pathlib.Path("started").write_text(str(os.getpid())); time.sleep(15)' &
            wait ;;
        killed) exit 137 ;;
    esac
    while [[ $1 != -o ]]; do shift; done  # a --deck-var may follow it
    report=$2
    input_hash=$(sha256sum "$gds" | cut -d' ' -f1)
    skipped='["FIXTURE.SKIPPED"]'
    if [[ $SCENARIO == none_skipped ]]; then skipped='[]'; fi
    ran=
    if [[ $SCENARIO == fallback ]]; then ran='"deck_execution":{"requested_mode":"hierarchical","mode":"flat"},'; fi
    if [[ $SCENARIO == wrong_report_input ]]; then input_hash=$(printf other | sha256sum | cut -d' ' -f1); fi
    deck_hash=$(sha256sum "$deck" | cut -d' ' -f1)
    cat > "$report" <<EOF
{$ran"status":"clean","violation_count":0,"rule_counts":{},"message":"$PRIVATE_HOST read $deck","coverage":{"rules_skipped":$skipped},"provenance":{"input":{"content_hash":"sha256:$input_hash"},"deck":{"content_hash":"sha256:$deck_hash"}}}
EOF
    if [[ $SCENARIO == contradiction ]]; then exit 3; fi ;;
*) exit 99 ;;
esac
''')

        check_external_bootstrap(root, env)

        def run(scenario, gds, seq=None, expected_digest=None):
            args = ["--seq", str(seq)] if seq else []
            operand = str(gds.relative_to(root)) if gds.is_relative_to(root) else str(gds)
            digest = sha(gds) if expected_digest is None else expected_digest
            return subprocess.run([batch, *args, DATE, "5", operand, digest],
                                  cwd=root, env={**env, "SCENARIO": scenario},
                                  text=True, capture_output=True, timeout=20)

        def path(n, suffix):
            return out / f"{DATE}-drc-8x8-flat-{n}.{suffix}"

        def finish(pending, *args):
            return subprocess.run([sys.executable, "-I", writer, "finalize", pending, *args],
                                  cwd=root, text=True, capture_output=True, timeout=10)

        first = root / "first stream.gds"
        second = Path(tmp) / "npu_top.gds"  # external even with a record's basename
        first.write_bytes(b"one")
        # The historical design record binds the 8x8 size to this one digest.
        # Model that binding for the fixture without trusting the job's digest.
        synth = root / "rtl/synth/records/fixture-n8"
        synth.mkdir(parents=True)
        (synth / "synth-request.json").write_text(json.dumps({"parameters": {"ARRAY_N": 8}}))
        attestation = root / record_test["writer"].ATTESTED_LAYOUT
        attestation.parent.mkdir(parents=True)

        def publish(name, content, design):
            """A layout record for `content`, attested as the item 2 stream."""
            stream = root / "layout/records" / name / "npu_top.gds.gz"
            stream.parent.mkdir(parents=True)
            stream.write_bytes(content)
            stream.with_name("run.json").write_text(json.dumps(
                {"artifact_sha256": {stream.name: sha(stream)}, **design}))
            attestation.write_text(json.dumps({
                "source": str(stream.relative_to(root)),
                "attestation": {"checks": [{"content_hash": f"sha256:{sha(stream)}"}]}}))
            return stream

        gds = publish("route", first.read_bytes(), {"synth_record": "rtl/synth/records/fixture-n8"})
        second.write_bytes(b"different design")
        wrong = run("clean", second)
        assert wrong.returncode != 0 and "8x8" in wrong.stderr, wrong
        forged = run("clean", second, expected_digest=sha(first))
        assert forged.returncode != 0 and "8x8" in forged.stderr, forged
        wrong_pin = run("clean", first, expected_digest=sha(second))
        assert wrong_pin.returncode != 0 and "expected SHA-256" in wrong_pin.stderr, wrong_pin
        assert not list(out.iterdir()) and not list(scratch.iterdir())
        # A byte-identical copy at an external path is the same 8x8 design.
        second.write_bytes(first.read_bytes())
        # A grouped artifact from an interrupted run, with no final JSON.
        partial = path(1, "report.json")
        partial.write_bytes(b"partial output")
        assert run("clean", first, seq=1).returncode == 2
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda gds: run("clean", gds), (first, second)))
        assert all(r.returncode == 0 for r in results), results
        assert partial.read_bytes() == b"partial output"
        records = []
        for n in (2, 3):
            record = json.loads(path(n, "json").read_text())
            check_record(root, path(n, "json"), record)
            assert record["host"]["id"] == "host-1234abcd", record
            assert record["deck"]["rules_missing"] == spec["rules_missing"], record
            assert record["deck"]["rules_skipped"] == ["FIXTURE.SKIPPED"], record
            assert (record["layout"]["shape_count"], record["layout"]["cell_count"]) == (7, 3), record
            command = shlex.split(record["command"])
            assert command[:2] == ["env", "time"] and command[5:7] == ["klt", "drc"], command
            assert command[7] == (record["layout"]["path"] or "<external-layout>"), command
            assert command[command.index("--deck-file") + 1] == "<external-deck>/asap7.drc", command
            assert record["command"] in path(n, "time-v.txt").read_text()
            records.append(record)
        # The published command must reach an external `time` from Bash.
        shell = Path(tmp) / "replay tools"
        shell.mkdir()
        executable(shell / "time", 'echo "external time $1"\n')
        replay = subprocess.run(["bash", "-c", records[0]["command"]], text=True, capture_output=True,
                                env={**env, "PATH": f"{shell}:{env['PATH']}"}, timeout=10)
        assert replay.returncode == 0 and replay.stdout == "external time -v\n", replay
        assert {r["layout"]["sha256"] for r in records} == {sha(first)}
        assert {r["layout"]["path"] for r in records} == {first.name, None}
        assert all(r["outcome"] == "finished_clean" for r in records)
        assert run("clean", first, seq=2).returncode == 2

        for n, (scenario, outcome, limit) in enumerate((
                ("timeout", "did_not_finish_timeout", {"timeout_s": 5}),
                ("contradiction", "tool_error", None),
                ("oom", "did_not_finish_oom", None),
                ("killed", "did_not_finish_other", None)), start=4):
            result = run(scenario, first, seq=n)
            assert result.returncode == 0, result
            pending, final = path(n, "pending.json"), path(n, "json")
            draft = json.loads(pending.read_text())
            assert draft["outcome"] == outcome and draft["violations"] is None, draft
            # A report with a coverage list keeps it; an error supplies none.
            assert ("rules_skipped" in draft["deck"]) == (scenario == "contradiction"), draft
            assert (draft["limit_hit"], draft["wall_seconds"]) == (limit, 1.5) and draft["peak_rss_kib"] >= 456, draft
            assert (root / draft["report"]).exists()
            assert not final.exists() and finish(pending).returncode != 0
            assert finish(pending, "--gap-issue", "unknown").returncode != 0
            url = "https://example.org/issues/123"
            extra = ["--memory-limit-gib", "4"] if scenario == "oom" else []
            saved = pending.read_bytes()
            result = finish(pending, "--gap-issue", url, *extra)
            assert result.returncode == 0 and not pending.exists(), result
            record = json.loads(final.read_text())
            assert record["gap_issue"] == url, record
            if scenario == "oom":
                assert record["limit_hit"] == {"ram_gib": 4}
            check_record(root, final, record)
            # A replay of the retrieved draft cannot replace a published record.
            pending.write_bytes(saved)
            assert finish(pending, "--gap-issue", url + "4").returncode != 0
            assert json.loads(final.read_text()) == record
            assert finish(pending, "--gap-issue", url, *extra).returncode == 0
            assert not pending.exists()

        # The historical grader probes this repo-relative path. Downloads must
        # leave no copy there (or in the run's temporary directory), even on error.
        deck.write_text("wrong deck\n")
        assert run("clean", first).returncode != 0
        assert not path(8, "stderr.txt").exists()
        assert not (root / ".drc-deck/asap7.drc").exists()
        assert not list(scratch.iterdir())
        deck.write_text("fixture deck\n")

        # A fractional timeout is refused before anything is reserved.
        before = sorted(out.iterdir())
        result = subprocess.run([batch, DATE, "0.5", first.name, sha(first)], cwd=root,
                                env={**env, "SCENARIO": "clean"}, capture_output=True, timeout=20)
        assert result.returncode == 2 and sorted(out.iterdir()) == before, result

        # TERM to the wrapper alone lets the run finish; TERM to its process
        # group kills the run too. Both leave a record.
        for n, scenario, send, outcome, suffix in (
                (8, "slow", os.kill, "finished_clean", "json"),
                (9, "hang", os.killpg, "did_not_finish_other", "pending.json")):
            (root / "started").unlink(missing_ok=True)
            proc = subprocess.Popen([batch, "--seq", str(n), DATE, "5", first.name, sha(first)],
                                    cwd=root, env={**env, "SCENARIO": scenario},
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    start_new_session=True)
            deadline = time.monotonic() + 10
            while not (root / "started").exists():
                assert time.monotonic() < deadline and proc.poll() is None, scenario
                time.sleep(0.05)
            send(proc.pid, signal.SIGTERM)
            assert proc.wait(timeout=10) == 143, (scenario, proc.returncode)
            draft = json.loads(path(n, suffix).read_text())
            assert draft["outcome"] == outcome, draft
            if scenario == "hang":
                # GNU time died with the group; the runner's own measurements stand.
                assert not path(n, "time-v.txt").is_file() or not path(n, "time-v.txt").read_text(), draft
                assert draft["wall_seconds"] >= 1.5 and draft["peak_rss_kib"] >= 58_000, draft
        assert finish(path(9, "pending.json"), "--gap-issue", "https://example.org/issues/9").returncode == 0
        check_record(root, path(9, "json"), json.loads(path(9, "json").read_text()))

        # The batch harness signals the runner and its immediate children, then
        # collects the outputs after at most 1.5 s. Nothing below the runner may
        # survive, and a run that has finished DRC is already on disk.
        def harness_term(proc):
            os.kill(proc.pid, signal.SIGSTOP)
            subprocess.run(["pkill", "-TERM", "-P", str(proc.pid)], check=False)
            os.kill(proc.pid, signal.SIGTERM)
            os.kill(proc.pid, signal.SIGCONT)

        for n, scenario, suffix in ((16, "hang", "pending.json"), (17, "slow_stats", "json")):
            for marker in ("started", "cells-called"):
                (root / marker).unlink(missing_ok=True)
            proc = subprocess.Popen([batch, "--seq", str(n), DATE, "5", first.name, sha(first)],
                                    cwd=root, env={**env, "SCENARIO": scenario},
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    start_new_session=True)
            deadline = time.monotonic() + 10
            while not ((root / "started").is_file() and (root / "started").read_text()):
                assert time.monotonic() < deadline and proc.poll() is None, scenario
                time.sleep(0.05)
            workload = int((root / "started").read_text())
            assert path(n, "json").exists() == (scenario == "slow_stats"), scenario
            harness_term(proc)
            assert proc.wait(timeout=1.5) == 143, (scenario, proc.returncode)
            assert not Path(f"/proc/{workload}").exists(), f"{scenario}: workload outlived the record"
            assert not (root / "cells-called").exists(), scenario
            record = json.loads(path(n, suffix).read_text())
            assert record["layout"]["cell_count"] is None, record
            if scenario == "hang":
                assert record["outcome"] == "did_not_finish_other", record
                assert record["wall_seconds"] >= 1.5 and record["peak_rss_kib"] >= 58_000, record
                assert finish(path(n, suffix), "--gap-issue", "https://example.org/issues/16").returncode == 0
            check_record(root, path(n, "json"), json.loads(path(n, "json").read_text()))

        # A reported empty list is a measurement and stays one.
        assert run("none_skipped", first, seq=18).returncode == 0
        assert json.loads(path(18, "json").read_text())["deck"]["rules_skipped"] == []

        # The recorded version comes from the engine KLT_KLAYOUT_BINARY selects.
        executable(bin_dir / "other-klayout", 'echo "KLayout override"\n')
        env["KLT_KLAYOUT_BINARY"] = str(bin_dir / "other-klayout")
        assert run("clean", first, seq=10).returncode == 0
        assert json.loads(path(10, "json").read_text())["klayout_version"] == "KLayout override"

        # A valid clean report without both measurements stays pending. Keep
        # the partial wall reading and diagnostics for the issue and record.
        for n, scenario, wall in ((11, "missing_timing", None), (12, "partial_timing", 1.5)):
            result = run(scenario, first, seq=n)
            assert result.returncode == 0, result
            assert not path(n, "json").exists()
            pending = path(n, "pending.json")
            record = json.loads(pending.read_text())
            assert record["outcome"] == "tool_error", record
            # What GNU time left out comes from the runner's own measurements.
            assert record["wall_seconds"] == (wall or float(path(n, "elapsed.txt").read_text())), record
            sampled = int(path(n, "peak-rss.txt").read_text()) if path(n, "peak-rss.txt").is_file() else 0
            assert record["peak_rss_kib"] == (sampled or None), record
            assert "GNU time did not record" in path(n, "stderr.txt").read_text()
            assert finish(pending, "--gap-issue", "https://example.org/issues/11").returncode == 0
            check_record(root, path(n, "json"), json.loads(path(n, "json").read_text()))

        # A hierarchical request whose deck fell back to flat is no verdict,
        # and the record published for it passes the committed-record check.
        result = subprocess.run([batch, "--seq", "19", "--mode", "hierarchical", DATE, "5", first.name, sha(first)],
                                cwd=root, env={**env, "SCENARIO": "fallback"},
                                text=True, capture_output=True, timeout=20)
        stem = f"{DATE}-drc-8x8-hierarchical-19"
        assert result.returncode == 0 and not (out / f"{stem}.json").exists(), result
        pending = out / f"{stem}.pending.json"
        draft = json.loads(pending.read_text())
        assert draft["outcome"] == "tool_error" and draft["violations"] is None, draft
        assert "the deck ran flat" in (out / f"{stem}.stderr.txt").read_text()
        # The report outranks the deck log in the published note.
        assert "the report says the deck ran flat." in draft["notes"], draft
        assert finish(pending, "--gap-issue", "https://example.org/issues/19").returncode == 0
        check_record(root, out / f"{stem}.json", json.loads((out / f"{stem}.json").read_text()))

        # The optional deck stdout cannot cost the run its record: not by a
        # copy step dying, a log that cannot be read, or a TERM arriving as the
        # writer starts.
        shims = Path(tmp) / "handoff shims"
        shims.mkdir()
        executable(shims / "cp", 'case "$*" in *deck-stdout*) exit 143 ;; esac\n'
                                 f'exec {shlex.quote(shutil.which("cp"))} "$@"\n')
        executable(shims / "python3", 'case "$*" in *write-drc-record.py\\ --out*) : > started; sleep 0.3 ;; esac\n'
                                      f'exec {shlex.quote(str(bin_dir / "python3"))} "$@"\n')
        handoff = {**env, "PATH": f"{shims}:{env['PATH']}"}
        for n, scenario, outcome in (
                (20, "timeout", "did_not_finish_timeout"),
                (21, "unreadable_log", "tool_error"),
                (22, "unsearchable_artifacts", "did_not_finish_timeout")):
            (root / "started").unlink(missing_ok=True)
            proc = subprocess.Popen([batch, "--seq", str(n), "--mode", "hierarchical", DATE, "5",
                                     first.name, sha(first)], cwd=root, env={**handoff, "SCENARIO": scenario},
                                    stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                                    start_new_session=True)
            if scenario == "timeout":
                deadline = time.monotonic() + 10
                while not (root / "started").exists():
                    assert time.monotonic() < deadline and proc.poll() is None, scenario
                    time.sleep(0.01)
                harness_term(proc)
            _, stderr = proc.communicate(timeout=10)
            assert proc.returncode == (143 if scenario == "timeout" else 0), (scenario, stderr)
            assert not list(scratch.iterdir()), scenario
            stem = f"{DATE}-drc-8x8-hierarchical-{n}"
            pending = out / f"{stem}.pending.json"
            record = json.loads(pending.read_text())
            assert record["outcome"] == outcome, record
            assert record["wall_seconds"] == 1.5 and record["peak_rss_kib"] >= 456, record
            sidecar = out / f"{stem}.deck-stdout.txt"
            if scenario == "timeout":
                assert "asap7 execution_mode: hierarchical" in sidecar.read_text()
                assert "the deck printed" in record["notes"], record
            else:
                assert not sidecar.exists(), sidecar
                assert "does not establish whether the deck ran hierarchically" in record["notes"], record
            assert finish(pending, "--gap-issue", f"https://example.org/issues/{n}").returncode == 0
            final = out / f"{stem}.json"
            check_record(root, final, json.loads(final.read_text()))

        # A deck spec lacking what the record needs is refused before anything runs.
        broken = root / "broken-spec.json"
        broken.write_text(json.dumps({k: v for k, v in spec.items() if k != "rules_missing"}))
        before = sorted(out.iterdir())
        result = subprocess.run([batch, "--deck-spec", broken.name, DATE, "5", first.name, sha(first)],
                                cwd=root, env={**env, "SCENARIO": "clean"},
                                text=True, capture_output=True, timeout=20)
        assert result.returncode != 0 and "rules_missing" in result.stderr, result
        assert sorted(out.iterdir()) == before, result

        # The default input is the recorded layout. A report identifying
        # other bytes cannot publish a finished run even after preflight.
        result = subprocess.run([batch, "--seq", "13", DATE], cwd=root,
                                env={**env, "SCENARIO": "wrong_report_input"},
                                text=True, capture_output=True, timeout=20)
        assert result.returncode == 0 and not path(13, "json").exists(), result
        pending = path(13, "pending.json")
        draft = json.loads(pending.read_text())
        assert draft["outcome"] == "tool_error" and draft["violations"] is None, draft
        assert root / draft["layout"]["path"] == gds, draft
        assert "report input digest disagrees" in path(13, "stderr.txt").read_text()
        assert finish(pending, "--gap-issue", "https://example.org/issues/13").returncode == 0
        check_record(root, path(13, "json"), json.loads(path(13, "json").read_text()))

        # Re-attesting a new stream moves the default. The new record takes its
        # size through the DEF it replayed; the earlier ones still verify.
        rotated = publish("merge", b"re-attested", {"def_record": "layout/records/route"})
        result = subprocess.run([batch, "--seq", "14", DATE], cwd=root,
                                env={**env, "SCENARIO": "clean"}, text=True, capture_output=True, timeout=20)
        assert result.returncode == 0, result
        newest = json.loads(path(14, "json").read_text())
        assert newest["layout"]["sha256"] == sha(rotated) and newest["array_size"] == "8x8", newest
        for n in (2, 14):
            check_record(root, path(n, "json"), json.loads(path(n, "json").read_text()))
        # An unrelated layout with its own checksum is still rejected.
        second.write_bytes(b"different design")
        assert "8x8" in run("clean", second, seq=15).stderr and not path(15, "stderr.txt").exists()

        # A stream its record holds in the artifact store. The checkout has the
        # manifest and run.json only; the store has the bytes.
        def store_record(name, content, design):
            record = root / "layout/records" / name
            record.mkdir(parents=True)
            source = Path(tmp) / "produced.gds"
            source.write_bytes(content)
            logical = f"layout/records/{name}/npu_top.gds"
            subprocess.run([sys.executable, "-I", env["STUB_ARTIFACT"], "artifact", "put", source,
                            "--name", logical, "--media-type", "application/x-gdsii",
                            "--manifest", record / "npu_top.gds.manifest.json"],
                           env=env, check=True, capture_output=True)
            (record / "run.json").write_text(json.dumps({"artifact_sha256": {"npu_top.gds": sha(source)}, **design}))
            return logical, sha(source)

        def drc(*args, **variables):
            return subprocess.run([batch, *args], cwd=root, env={**env, "SCENARIO": "clean", **variables},
                                  text=True, capture_output=True, timeout=20)

        logical, digest = store_record("stored", b"stored 8x8 stream", {"def_record": "layout/records/route"})
        attestation.write_text(json.dumps({
            "source": logical, "attestation": {"checks": [{"content_hash": f"sha256:{digest}"}]}}))
        fetched = root / logical
        reserved = sorted(out.iterdir())
        started = root / "drc-started"
        started.unlink()
        # Missing from the store, corrupt in transit, or a local copy that is
        # not the stream: each stops before a sequence is reserved.
        for variables, message in (({"STUB_STORE_FAULT": "get_missing"}, "klt artifact get exited 1"),
                                   ({"STUB_STORE_FAULT": "get_corrupt"}, "do not re-hash to the manifest entry")):
            for args in ((DATE,), (DATE, "5", logical, digest)):  # the default path and an explicit one
                result = drc("--seq", "20", *args, **variables)
                assert result.returncode != 0 and message in result.stderr, result
                assert not started.exists() and sorted(out.iterdir()) == reserved and not fetched.exists(), result
        # Another valid 8x8 record has different bytes of the same length. Even
        # its correct digest cannot authorize those bytes under the first path.
        alternate = b"second 8x8 stream"
        _, alternate_digest = store_record("alternate", alternate, {"def_record": "layout/records/route"})
        fetched.write_bytes(alternate)

        def reject_cache(*args, message="do not re-hash to the manifest entry"):
            result = drc("--seq", "20", DATE, *args)
            assert result.returncode != 0 and message in result.stderr, result
            assert not started.exists() and sorted(out.iterdir()) == reserved, result

        reject_cache("5", logical, alternate_digest)
        reject_cache("5", logical)
        reject_cache()

        # Attribution must stop before probing KLayout or opening any logs.
        attribution = root / "layout/drc-attribution"
        shutil.copytree(FLOW.parent / "drc-attribution", attribution, ignore=shutil.ignore_patterns("records"))
        engine = bin_dir / "attribution-klayout"
        executable(engine, ': > attribution-started\n')
        logs = root / "attribution-logs"

        def attribute(stream):
            return subprocess.run([attribution / "run-stream.sh", stream, logs], cwd=root,
                                  env={**env, "KLAYOUT": str(engine), "KLT_ARTIFACT": "/bin/false"},
                                  text=True, capture_output=True, timeout=20, check=False)

        # Removing the manifest must not turn the cache into an external
        # input, even when another valid record recognizes its digest.
        manifest = fetched.with_name("npu_top.gds.manifest.json")
        original = manifest.read_bytes()
        manifest.unlink()
        reject_cache("5", logical, alternate_digest, message=manifest.name)
        reject_cache("5", fetched, message=manifest.name)
        alias = root / "cached.gds"
        alias.symlink_to(fetched)
        reject_cache("5", alias, message=manifest.name)
        result = attribute(logical)
        assert result.returncode == 2 and manifest.name in result.stderr, result
        assert not (root / "attribution-started").exists() and not logs.exists(), result
        fetched.write_bytes(b"stored 8x8 stream")
        reject_cache(message=manifest.name)  # correct attested digest alone is insufficient

        # The attested digest is correct, but the size in the manifest is wrong.
        changed = json.loads(original)
        changed["entries"][0]["size"] += 1
        manifest.write_text(json.dumps(changed))
        reject_cache()
        manifest.write_bytes(original)
        fetched.unlink()
        # The wrong pin: the stream is the recorded one, the caller expected another.
        result = drc("--seq", "20", DATE, "5", logical, sha(first))
        assert result.returncode != 0 and "expected SHA-256" in result.stderr, result
        assert sorted(out.iterdir()) == reserved, result
        fetched.unlink()
        # Another design: a stored stream whose record does not lead to the 8x8 netlist.
        other, other_digest = store_record("stored-other", b"another design", {})
        result = drc("--seq", "20", DATE, "5", other, other_digest)
        assert result.returncode != 0 and "8x8" in result.stderr and sorted(out.iterdir()) == reserved, result
        # Verified bytes run by default and by name. A valid cached copy also
        # runs when the store cannot answer a fresh request.
        for n, args, cached in ((20, (DATE,), False), (21, (DATE, "5", logical, digest), False),
                                (22, (DATE, "5", logical), True)):
            if not cached:
                fetched.unlink(missing_ok=True)
            result = drc("--seq", str(n), *args, STUB_STORE_FAULT="get_missing" if cached else "")
            assert result.returncode == 0 and started.exists(), result
            started.unlink()
            stored_run = json.loads(path(n, "json").read_text())
            assert stored_run["outcome"] == "finished_clean" and stored_run["array_size"] == "8x8", stored_run
            assert stored_run["layout"] == {"path": logical, "sha256": digest, "shape_count": 7, "cell_count": 3}
            assert fetched.read_bytes() == b"stored 8x8 stream"
            check_record(root, path(n, "json"), stored_run)
        result = attribute(fetched)
        assert result.returncode == 0 and (root / "attribution-started").exists(), result
        assert digest in (logs / "inputs.txt").read_text()
        fetched.unlink()

        # Inspect all new artifacts, including diagnostics and GNU time's
        # command echo. The checkout, external layout, scratch and tool paths
        # are distinct; only the repo-relative layout name is published.
        for artifact in out.iterdir():
            text = artifact.read_text()
            assert not re.search(rf"(?<![\w-]){re.escape(private_host)}(?![\w-])", text, re.I), artifact
            assert str(tmp) not in text and "/opt/private-run" not in text, artifact
        assert "<external-deck>/asap7.drc" in path(4, "stdout.txt").read_text()
        assert "engine on host-1234abcd" in path(12, "stderr.txt").read_text()

        # The committed-record check rejects a run that left only sidecars.
        orphans = root / "orphans"
        orphans.mkdir()
        (orphans / f"{DATE}-drc-8x8-flat-1.stderr.txt").write_text("")
        try:
            check_no_orphans(orphans)
        except AssertionError:
            pass
        else:
            raise AssertionError("accepted an orphaned run")
    print("PASS: repeat and concurrent runs, partial outputs, gap finalization and deck cleanup")


if __name__ == "__main__":
    main()
