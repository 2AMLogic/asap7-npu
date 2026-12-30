#!/usr/bin/env python3
"""Exercise reservation, scratch cleanup and failed-record publication without a fleet job."""

import hashlib
import json
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
import venv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
FLOW = Path(__file__).resolve().parents[1]
check_record = runpy.run_path(str(FLOW / "tests/test-drc-record.py"))["check_record"]
DATE = "2026-12-30"


def executable(path, body):
    path.write_text("#!/usr/bin/env bash\nset -eu\n" + body)
    path.chmod(0o755)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        flow = root / "layout/flow"
        out = root / "layout/tool-scaling"
        scratch = root / "scratch"
        for directory in (flow, out, scratch):
            directory.mkdir(parents=True)
        for name in ("batch-drc.sh", "batch-klt.sh", "batch-drc-requirements.txt",
                     "write-drc-record.py", "record_common.py"):
            shutil.copy2(FLOW / name, flow)
        batch = flow / "batch-drc.sh"
        writer = flow / "write-drc-record.py"

        # A small deck stands in for the pinned download. Keep the real
        # checksum verification and change only its expected fixture digest.
        deck = root / "fixture.drc"
        deck.write_text("fixture deck\n")
        adopted_hash = "08dba3ee047a3ec68b3cd761f982809c62a0d128b8d34ef4e76a28f61221aa6a"
        assert adopted_hash in batch.read_text()
        batch.write_text(batch.read_text().replace(adopted_hash, sha(deck)))

        venv.EnvBuilder(with_pip=False).create(root / "venv")
        bin_dir = root / "venv/bin"
        site = Path(subprocess.check_output([bin_dir / "python3", "-Ic",
                    "import sysconfig; print(sysconfig.get_path('purelib'))"], text=True).strip())
        dist = site / "klayout_tools-1.dist-info"
        dist.mkdir()
        pin = (flow / "batch-drc-requirements.txt").read_text().strip().rsplit("@", 1)[1]
        (dist / "METADATA").write_text("Name: klayout-tools\nVersion: 1\n")
        (dist / "direct_url.json").write_text(json.dumps({"vcs_info": {"commit_id": pin}}))
        (dist / "RECORD").write_text(os.path.relpath(bin_dir / "klt", site) + ",,\n")
        env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "TMPDIR": str(scratch)}
        executable(bin_dir / "klayout", 'echo "KLayout fixture"\n')
        executable(bin_dir / "curl", '[[ "${@: -2:1}" == -o ]]\ncp fixture.drc "${@: -1}"\n')
        # Emit deterministic GNU time evidence for the child we actually ran.
        executable(bin_dir / "time", '''[[ $1 == -v && $2 == -o ]]
log=$3
shift 3
rc=0
"$@" || rc=$?
cat > "$log" <<EOF
Elapsed (wall clock) time (h:mm:ss or m:ss): 0:01.50
Maximum resident set size (kbytes): 456
Exit status: $rc
EOF
exit "$rc"
''')
        executable(bin_dir / "klt", '''case "$1" in
--version) echo "klt fixture" ;;
stats|cells) echo '{}' ;;
drc)
    gds=$2
    shift 2
    while [[ $1 != --deck-file ]]; do shift; done
    deck=$2
    [[ -f $deck ]]
    case "$SCENARIO" in
        timeout)
            echo '{"error":{"message":"klayout did not complete within 5.0s (raise --timeout-s)"}}'
            exit 1 ;;
        oom) echo "std::bad_alloc" >&2; exit 1 ;;
        killed) exit 137 ;;
    esac
    report="${@: -1}"
    input_hash=$(sha256sum "$gds" | cut -d' ' -f1)
    deck_hash=$(sha256sum "$deck" | cut -d' ' -f1)
    cat > "$report" <<EOF
{"status":"clean","violation_count":0,"rule_counts":{},"provenance":{"input":{"content_hash":"sha256:$input_hash"},"deck":{"content_hash":"sha256:$deck_hash"}}}
EOF
    if [[ $SCENARIO == contradiction ]]; then exit 3; fi ;;
*) exit 99 ;;
esac
''')

        def run(scenario, gds, seq=None):
            args = ["--seq", str(seq)] if seq else []
            return subprocess.run([batch, *args, DATE, "5", gds.name, sha(gds)],
                                  cwd=root, env={**env, "SCENARIO": scenario},
                                  text=True, capture_output=True, timeout=20)

        def path(n, suffix):
            return out / f"{DATE}-drc-8x8-flat-{n}.{suffix}"

        def finish(pending, *args):
            return subprocess.run([sys.executable, "-I", writer, "finalize", pending, *args],
                                  cwd=root, text=True, capture_output=True, timeout=10)

        first = root / "first stream.gds"
        second = root / "second.gds"
        first.write_bytes(b"one")
        second.write_bytes(b"two")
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
            records.append(record)
        assert {r["layout"]["sha256"] for r in records} == {sha(first), sha(second)}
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
            assert (draft["limit_hit"], draft["wall_seconds"], draft["peak_rss_kib"]) == (limit, 1.5, 456)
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
    print("PASS: repeat and concurrent runs, partial outputs, gap finalization and deck cleanup")


if __name__ == "__main__":
    main()
