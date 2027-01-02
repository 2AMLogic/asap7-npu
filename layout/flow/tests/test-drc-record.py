#!/usr/bin/env python3
"""Check committed DRC records against the run diagnostics and timing sidecars."""

import importlib.util
import json
import re
import runpy
import shlex
import subprocess
import sys
import tempfile
from contextlib import contextmanager, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlsplit

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[3]
FIRST_RECORD = "2026-12-30-drc-8x8-flat-1"
spec = importlib.util.spec_from_file_location("writer", ROOT / "layout/flow/write-drc-record.py")
writer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(writer)
spec = importlib.util.spec_from_file_location(
    "external_writer", ROOT / "layout/flow/write-external-drc-record.py")
external_writer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(external_writer)


@contextmanager
def expect_timing_reads(count=1):
    """Count the reader and parser separately for each capture or verification."""
    with (patch.object(writer, "read_timing", wraps=writer.read_timing) as read,
          patch.object(writer, "parse_gnu_time", wraps=writer.parse_gnu_time) as parse):
        yield
    assert read.call_count == parse.call_count == count, (read.call_args_list, parse.call_count)


def check_capture_timing():
    """A finished capture uses the same GNU time result even with larger fallback values."""
    layout = writer.read_json(ROOT / "layout/tool-scaling" / f"{FIRST_RECORD}.json")["layout"]
    deck = writer.load_deck_spec(writer.DECK_SPEC)
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        (scratch / "report.json").write_text(json.dumps({
            "status": "clean", "violation_count": 0, "rule_counts": {},
            "provenance": {"input": {"content_hash": "sha256:" + layout["sha256"]}},
        }))
        (scratch / "time-v.txt").write_text(
            "Elapsed (wall clock) time (h:mm:ss or m:ss): 0:01.50\n"
            "Maximum resident set size (kbytes): 100\nExit status: 0\n")
        (scratch / "elapsed.txt").write_text("5.5\n")
        (scratch / "peak-rss.txt").write_text("200\n")
        argv = ["write-drc-record.py", "--out", tmp, "--stem", "run", "--scratch", tmp,
                "--gds", layout["path"], "--gds-sha256", layout["sha256"], "--deck-sha256", deck["sha256"],
                "--klt-version", "fixture", "--klayout-version", "fixture", "--load", "idle",
                "--executables", "time", "klt", "klayout", "--rc", "0", "--timeout-s", "10",
                "--command", "time", "klt", "drc", layout["path"]]
        provenance = SimpleNamespace(opaque_host_id=lambda _: "host-1234abcd")
        with (patch.dict(sys.modules, {"klayout_tools.env_provenance": provenance}),
              patch.object(sys, "argv", argv), redirect_stdout(None), expect_timing_reads()):
            writer.capture()
        record = writer.read_json(scratch / "run.json")
        assert record["outcome"] == "finished_clean"
        assert (record["wall_seconds"], record["peak_rss_kib"]) == (1.5, 100)


def check_external_timing():
    """A worker can disappear before recording its exit code or before launching DRC."""
    with tempfile.TemporaryDirectory() as tmp:
        prefix = Path(tmp) / "run"
        worker = {"mode": "flat", "facts": {"step": "drc", "command": "klt drc"}}

        def check_unfinished(wall, rss):
            with expect_timing_reads():
                got = external_writer.derive(writer, prefix, worker)
            assert got["outcome"] == "did_not_finish_other" and got["exit_code"] is None, got
            assert (got["wall_seconds"], got["peak_rss_kib"]) == (wall, rss), got

        check_unfinished(None, None)
        prefix.with_suffix(".elapsed.txt").write_text("5.5\n")
        prefix.with_suffix(".peak-rss.txt").write_text("200\n")
        check_unfinished(5.5, 200)
        timing = prefix.with_suffix(".time-v.txt")
        timing.write_text("Maximum resident set size (kbytes): 300\n")
        check_unfinished(5.5, 300)
        timing.write_text("Elapsed (wall clock) time (h:mm:ss or m:ss): 0:01.50\n"
                          "Maximum resident set size (kbytes): 100\n"
                          "Command terminated by signal 9\nExit status: 0\n")
        assert writer.read_timing(timing) == (1.5, 100, 137)
        check_unfinished(1.5, 200)

        with expect_timing_reads(0):
            got = external_writer.derive(writer, prefix, {"mode": "flat", "facts": {}})
        assert got["outcome"] == "not_started" and got["exit_code"] is None, got
        assert got["wall_seconds"] is None and got["peak_rss_kib"] is None, got


def check_record(root, path, record):
    assert record["record_id"] == path.stem, path
    size = writer.recorded_array_size(root, record["layout"]["sha256"])
    assert size is not None and record["array_size"] == size, f"{path}: unverified array size"
    # A correction describes the same execution. Follow its record IDs back
    # to the run that owns the report, diagnostics and GNU time sidecar.
    run, entry = path, record
    seen = {path}
    while entry["corrects"] is not None:
        run = run.with_name(entry["corrects"] + ".json")
        assert run not in seen and run.is_file(), f"{path}: invalid correction link to {run}"
        seen.add(run)
        entry = json.loads(run.read_text())
        assert entry["record_id"] == run.stem, run

    report_path = root / record["report"]
    assert report_path.is_file(), report_path
    report = writer.read_json(run.with_suffix(".report.json"))

    # The first record predates the structured exit_code. GNU time captured
    # the exit independently; when signalled, its trailing "Exit status" is 0.
    timing = writer.read_timing(run.with_suffix(".time-v.txt"))
    observed = timing[2]
    wall, rss = writer.measurements(run, timing, record["outcome"].startswith("finished_"))
    rc = record.get("exit_code", observed)
    assert type(rc) is int, f"{path}: missing exit code"
    assert record["wall_seconds"] == wall and type(record["wall_seconds"]) in (int, float, type(None)), (
        f"{path}: wall_seconds disagrees with the timing sidecars"
    )
    assert record["peak_rss_kib"] == rss and type(record["peak_rss_kib"]) in (int, type(None)), (
        f"{path}: peak_rss_kib disagrees with the timing sidecars"
    )
    # The requested mode is in the command and the record ID, report or no report.
    cmd = shlex.split(record["command"])
    requested = [arg.split("=", 1)[1] for arg in cmd if arg.startswith("execution_mode=")]
    assert (requested or ["flat"]) == [record["mode"]] and re.fullmatch(
        rf".+-drc-8x8-{record['mode']}-[1-9][0-9]*", record["record_id"]), (
        f"{path}: mode disagrees with the command or record ID"
    )
    expected, error = writer.classify(record["mode"], rc, report, writer.diagnostics(run, report),
                                      record["klayout_version"], timing, record["layout"]["sha256"])
    if not error:
        assert observed is None or rc == observed, f"{path}: exit code disagrees with GNU time"
    assert record["outcome"] == expected, f"{path}: expected {expected}, got {record['outcome']}"
    deck = record["deck"]
    if record["record_id"] != FIRST_RECORD:
        # A missing list is unknown, not empty.
        skipped = (report.get("coverage") or {}).get("rules_skipped")
        assert deck.get("rules_skipped") == skipped and ("rules_skipped" in deck) == (skipped is not None), (
            f"{path}: rules_skipped disagrees with the run report"
        )
        # Every recorded deck, adopted or candidate, keeps its pinned spec.
        specs = [writer.read_json(p) for p in sorted((root / "layout/flow").glob("asap7-drc-deck*.json"))]
        pinned = [s for s in specs if deck["content_hash"] == f"sha256:{s.get('sha256')}"]
        assert pinned, f"{path}: no pinned spec for this deck"
        assert all(deck["rules_missing"] == s["rules_missing"] for s in pinned), (
            f"{path}: rules_missing disagrees with the deck spec"
        )
        assert re.fullmatch(r"host-(?:[0-9a-f]{8}|unknown)", record["host"]["id"]), path
        assert not any(Path(arg).is_absolute() for arg in shlex.split(record["command"])), path
    if expected.startswith("finished_"):
        assert report_path == run.with_suffix(".report.json"), path
        provenance = report["provenance"]
        assert provenance["input"]["content_hash"] == f"sha256:{record['layout']['sha256']}", path
        assert provenance["deck"]["content_hash"] == record["deck"]["content_hash"], path
        assert report["violation_count"] == record["violations"], path
        assert record["gap_issue"] is None and record["limit_hit"] is None, path
    else:
        assert record["violations"] is None, path
        gap = urlsplit(record["gap_issue"] or "")
        assert gap.scheme in ("http", "https") and gap.hostname and gap.path.strip("/"), path
        limit = record["limit_hit"]
        if expected == "did_not_finish_timeout":
            assert limit == {"timeout_s": int(cmd[cmd.index("--timeout-s") + 1])}, path
        elif expected == "did_not_finish_oom" and limit is not None:
            assert set(limit) == {"ram_gib"} and limit["ram_gib"] > 0, path
        else:
            assert limit is None, path


def check_shape_counts(records):
    """Current DRC and LVS records of one stream give one shape count."""
    superseded = {record["corrects"] for record in records}
    counts = {}
    for record in records:
        if record["record_id"] in superseded:
            continue
        assert re.fullmatch(r"host-(?:[0-9a-f]{8}|unknown)", record["host"]["id"]), record["record_id"]
        layout = record["layout"]
        first = counts.setdefault(layout["sha256"], (layout["shape_count"], record["record_id"]))
        assert layout["shape_count"] == first[0], (
            f"{record['record_id']}: shape_count {layout['shape_count']} disagrees with {first}")


def check_deck_grid_hierarchy():
    """Decision 0011 compares cell-local SDT edges with their flat occurrences."""
    directory = ROOT / "layout/tool-scaling"
    flat = writer.read_json(directory / "2027-01-01-drc-8x8-flat-3.report.json")
    deep = writer.read_json(directory / "2027-01-02-drc-8x8-hierarchical-1.report.json")
    for field in ("input", "deck"):
        assert flat["provenance"][field]["content_hash"] == deep["provenance"][field]["content_hash"], field
    assert flat["provenance"]["klt_git_commit"] == deep["provenance"]["klt_git_commit"]
    assert flat["deck_execution"]["mode"] == "flat"
    assert deep["deck_execution"]["mode"] == "hierarchical"
    rule = "SDT.ACTIVE.AUX.2"
    assert rule not in deep["deck_execution"]["flat_rules"]
    # Both reports are truncated. Only expand the rule with all its entries present.
    edges = [v for v in deep["violations"] if v["rule"] == rule]
    assert len(edges) == deep["rule_counts"][rule] == 26
    assert len({v["cell"] for v in edges}) == 8
    occurrences = sum(v["placement_count"] for v in edges)
    assert occurrences == flat["rule_counts"][rule] == 8465
    assert {**deep["rule_counts"], rule: occurrences} == flat["rule_counts"]


def check_no_orphans(directory):
    """Every file of a run belongs to a published record."""
    for path in sorted(directory.glob("*-drc-*")):
        stem = path.name.split(".", 1)[0]
        assert (directory / f"{stem}.json").is_file(), f"orphaned run file, no {stem}.json: {path}"


def check_rejects(path, record, mutations, validator=check_record):
    """Negative controls: each change to the published JSON alone must be refused."""
    for field, value, message in mutations:
        try:
            validator(ROOT, path, {**record, field: value})
        except AssertionError as exc:
            assert message in str(exc), exc
        else:
            raise AssertionError(f"{path}: accepted a change to {field}, expected {message!r}")


def check_mode_note():
    """An unfinished hierarchical record claims only what the deck printed."""
    with tempfile.TemporaryDirectory() as tmp:
        prefix = Path(tmp) / "run"
        assert writer.unfinished_mode_note("flat", {}, prefix) == ""
        assert "does not establish" in writer.unfinished_mode_note("hierarchical", {}, prefix)
        report = {"deck_execution": {"mode": "flat"}}
        assert "report says the deck ran flat" in writer.unfinished_mode_note("hierarchical", report, prefix)
        log = prefix.with_suffix(".deck-stdout.txt")
        log.write_text("unrelated\n")
        assert "does not establish" in writer.unfinished_mode_note("hierarchical", {}, prefix)
        for line in ("asap7 execution_mode: hierarchical",
                     "asap7 execution_mode: flat (magnified_or_non_orthogonal_placement)"):
            log.write_text(line + "\n")
            assert f"'{line}'" in writer.unfinished_mode_note("hierarchical", {}, prefix)


def check_client_capture():
    """An exit 1 must still leave the client's exact stderr and its own resource usage."""
    measure = runpy.run_path(str(ROOT / "layout/flow/measure-drc-submission.py"))["measure"]
    with tempfile.TemporaryDirectory() as tmp:
        stderr = Path(tmp) / "client.stderr.txt"
        command = [sys.executable, "-I", "-c", "import sys; sys.stderr.buffer.write(b'error\\n'); sys.exit(1)"]
        measured = measure(command, tmp, stderr)
        assert stderr.read_bytes() == b"error\n"
        assert measured["exit_code"] == 1
        assert measured["elapsed_ns"] > 0 and measured["peak_rss_kib"] > 0


def check_replay_root():
    """Git lists two files in inputs/, but KLT would package all three from the root."""
    harness = ROOT / "layout/flow/measure-drc-submission.py"
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "repo"
        scratch = repo / "inputs"
        scratch.mkdir(parents=True)
        subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
        for path in (repo / "empty", scratch / "chip_v1p1.gds.gz", scratch / "asap7.drc"):
            path.touch()
        subprocess.run(["git", "add", "-f", "-N", "--", "."], cwd=repo, check=True)
        for mode in ("flat", "hierarchical"):
            prefix = Path(tmp) / mode
            result = subprocess.run([sys.executable, "-I", harness, mode, scratch, prefix],
                                    capture_output=True, text=True)
            assert result.returncode == 2 and "scratch must be the Git worktree root" in result.stderr, result
            assert not prefix.with_suffix(".stderr.txt").exists()
            assert not prefix.with_suffix(".time.json").exists()


def check_submission(root, path, record, original):
    """Only the first pair predates the independent timing and stderr captures."""
    submission = record["submission"]
    diagnostic = root / record["report"]
    if original:
        assert diagnostic == path.with_suffix(".report.json")
        measured = json.loads(diagnostic.read_text())
        stderr = measured["stderr"]
        wall = measured["wall_seconds"]
        assert record["limit_hit"] is None
    else:
        assert diagnostic == path.with_suffix(".stderr.txt"), f"{path}: expected native stderr"
        stderr = json.loads(diagnostic.read_bytes())
        timing = root / submission.get("measurement", "")
        assert timing == path.with_suffix(".time.json"), f"{path}: missing submission.measurement"
        measured = json.loads(timing.read_text())
        assert type(measured["elapsed_ns"]) is int
        wall = measured["elapsed_ns"] / 1_000_000_000
        for field in ("klt_version", "klayout_version"):
            assert submission[field] == measured[field], f"{path}: {field} disagrees with the probe"

    assert record["command"] == measured["command"]
    assert submission["exit_code"] == measured["exit_code"] == 1
    assert submission["wall_seconds"] == wall > 0, f"{path}: wall_seconds disagrees with the sidecar"
    assert type(measured["peak_rss_kib"]) is int
    assert submission["peak_rss_kib"] == measured["peak_rss_kib"] > 0, (
        f"{path}: peak_rss_kib disagrees with the sidecar"
    )
    error = stderr["error"]
    assert error["command"] == "drc" and error["code"] == "batch_input_too_large"
    sizes = re.search(r" is (\d+) bytes uncompressed across (\d+) git-tracked files, "
                      r"above the (\d+)-byte cap", error["message"])
    assert sizes, f"{path}: missing batch input sizes in stderr"
    total, count, cap = map(int, sizes.groups())
    inputs = measured["inputs"]
    assert count == len(inputs) == 2 and total == sum(item["bytes"] for item in inputs.values())
    assert total > cap == 64 * 1024**2, f"{path}: unexpected batch cap"
    if not original:
        assert record["limit_hit"] == {"batch_input_cap_bytes": cap}, f"{path}: limit_hit disagrees with stderr"
    return inputs


def check_external_refusal(root, path, record):
    """Check a pre-launch refusal for chip_v1p1."""
    stem = path.stem
    mode = record["mode"]
    assert mode in ("flat", "hierarchical")
    assert record["record_id"] == stem
    assert re.fullmatch(rf"\d{{4}}-\d{{2}}-\d{{2}}-drc-chip-v1p1-{mode}-[1-9]\d*", stem)
    original = stem == f"2026-12-31-drc-chip-v1p1-{mode}-1"
    layout = record["layout"]
    assert layout["path"] is None and record["array_size"] is None
    # The release tag predates the revision that supplies its licence.
    external = layout["external"]
    for field, expected in {
        "repo": "https://github.com/AnonymousR2021/chip-design-by-conversation",
        "release": "v1.1",
        "commit": "e582e5c20a82673266040a487d5c3c2a2d2d4943",
        "asset": "chip_v1p1.gds.gz",
        "licence": "Apache-2.0",
        "licence_commit": "4cfd8883ac70bc4e0271b6ce88d1e8d5b99661ef",
    }.items():
        assert external.get(field) == expected, f"{path}: external.{field} must be {expected!r}"
    submission = record["submission"]
    for field, expected in (("klt_version", "klt 0.10.17.dev440+gf5b1a5d94653"),
                            ("klayout_version", "KLayout 0.30.12")):
        assert submission.get(field) == expected, f"{path}: submission.{field} must be {expected!r}"
    inputs = check_submission(root, path, record, original)
    asset = external["asset"]
    assert layout["sha256"] == external_writer.ASSET_SHA256, f"{path}: wrong asset digest"
    assert inputs[asset] == {"sha256": layout["sha256"], "bytes": 573625959}
    deck = writer.load_deck_spec(root / record["deck"]["spec"])
    assert inputs[record["deck"]["name"]] == {"sha256": deck["sha256"], "bytes": 57181}
    assert record["deck"]["content_hash"] == "sha256:" + deck["sha256"]
    cmd = shlex.split(record["command"])
    assert cmd[:3] == ["klt", "drc", asset]
    for flag, value in (("--backend", "batch"), ("--wait-for-capacity", "600"),
                        ("--deck-var", f"execution_mode={mode}"), ("--max-violations", "0"),
                        ("--deck-file", record["deck"]["name"]),
                        ("--expect-rule-categories", str(deck["rule_categories"])),
                        ("--expect-deck-hash", record["deck"]["content_hash"])):
        assert cmd[cmd.index(flag) + 1] == value
    assert record["outcome"] == "not_started" and record["gap_issue"].startswith(
        "https://github.com/2AMLogic/klayout-tools/issues/")
    for field in ("executed_mode", "host", "klt_version", "klayout_version", "wall_seconds",
                  "peak_rss_kib", "violations"):
        assert record[field] is None, f"{stem}: preflight cannot establish {field}"


def check_external_batch_refusals():
    directory = ROOT / "layout/tool-scaling/external"
    check_no_orphans(directory)
    # Worker attempts carry a .worker.json sidecar and have their own check.
    paths = [p for p in sorted(directory.glob("*-drc-chip-v1p1-*.json"))
             if not p.name.endswith((".report.json", ".time.json", ".worker.json", ".batch-run.json"))
             and not p.with_suffix(".worker.json").is_file()]
    for mode in ("flat", "hierarchical"):
        for seq in (1, 2):
            assert directory / f"2026-12-31-drc-chip-v1p1-{mode}-{seq}.json" in paths
    for path in paths:
        record = json.loads(path.read_text())
        check_external_refusal(ROOT, path, record)

        mutations = []
        for field in ("repo", "release", "commit", "asset", "licence", "licence_commit"):
            external = record["layout"]["external"].copy()
            del external[field]
            layout = {**record["layout"], "external": external}
            mutations.append(("layout", layout, f"external.{field} must"))
        for field in ("klt_version", "klayout_version"):
            submission = record["submission"].copy()
            del submission[field]
            mutations.append(("submission", submission, f"submission.{field} must"))
        if "measurement" in record["submission"]:
            submission = record["submission"]
            for field in ("wall_seconds", "peak_rss_kib"):
                mutations.append(("submission", {**submission, field: 1}, f"{field} disagrees"))
            mutations.extend([
                ("submission", {**submission, "measurement": ""}, "missing submission.measurement"),
                ("report", record["report"].replace(".stderr.txt", ".time.json"), "expected native stderr"),
                ("limit_hit", {"batch_input_cap_bytes": 1}, "limit_hit disagrees"),
            ])
        mutations.append(("layout", {**record["layout"], "sha256": "0" * 64}, "wrong asset digest"))
        for field in ("wall_seconds", "peak_rss_kib", "violations"):
            mutations.append((field, 1, f"preflight cannot establish {field}"))
        check_rejects(path, record, mutations, validator=check_external_refusal)
    return len(paths)


def check_external_run(root, path, record):
    """Check a worker attempt on chip_v1p1 against its sidecars."""
    stem, mode = path.stem, record["mode"]
    assert record["record_id"] == stem and f"-drc-chip-v1p1-{mode}-" in stem
    assert record["array_size"] is None and record["layout"]["path"] is None
    assert record["layout"]["external"] == external_writer.EXTERNAL, f"{path}: wrong release identity"
    assert record["layout"]["sha256"] == external_writer.ASSET_SHA256, f"{path}: wrong asset digest"
    worker = json.loads(path.with_suffix(".worker.json").read_text())
    facts = worker["facts"]
    assert worker["mode"] == mode and worker["job_id"] and "--wait-for-capacity 600" in worker["submit_command"]
    deck = writer.load_deck_spec(root / record["deck"]["spec"])
    assert record["deck"]["content_hash"] == "sha256:" + deck["sha256"]
    assert record["deck"]["rules_missing"] == deck["rules_missing"], f"{path}: rules_missing disagrees"
    for field in ("klt_version", "klayout_version", "host", "command"):
        assert record[field] == facts[field], f"{path}: {field} disagrees with the worker facts"
    if facts["command"]:  # DRC was launched, so both inputs were verified first
        assert facts["asset"] == {"bytes": external_writer.ASSET_BYTES, "sha256": record["layout"]["sha256"]}
        assert facts["deck"]["sha256"] == deck["sha256"]
        cmd = shlex.split(facts["command"])
        assert cmd[:3] == ["klt", "drc", external_writer.ASSET]
        assert cmd[cmd.index("--deck-var") + 1] == f"execution_mode={mode}"
    got = external_writer.derive(writer, path.with_suffix(""), worker)
    for field in ("outcome", "executed_mode", "exit_code", "wall_seconds", "peak_rss_kib", "violations"):
        assert record[field] == got[field], f"{path}: {field} disagrees with the sidecars"
    if not record["outcome"].startswith("finished_"):
        assert record["gap_issue"].startswith("https://github.com/2AMLogic/klayout-tools/issues/")
    assert (root / record["report"]).is_file()


def check_external_runs():
    directory = ROOT / "layout/tool-scaling/external"
    paths = [directory / f"{p.name.removesuffix('.worker.json')}.json"
             for p in sorted(directory.glob("*.worker.json"))]
    for mode in ("flat", "hierarchical"):
        assert any(f"-{mode}-" in p.name for p in paths), f"no worker attempt for {mode}"
    for path in paths:
        record = json.loads(path.read_text())
        with expect_timing_reads(0 if record["outcome"] == "not_started" else 1):
            check_external_run(ROOT, path, record)
        check_rejects(path, record, [
            ("layout", {**record["layout"], "sha256": "0" * 64}, "wrong asset digest"),
            ("wall_seconds", 1.5, "wall_seconds disagrees"),
            ("peak_rss_kib", 1, "peak_rss_kib disagrees"),
            ("violations", 7, "violations disagrees"),
        ], validator=check_external_run)
    return len(paths)


def check_outcomes():
    clean = {"status": "clean", "violation_count": 0, "rule_counts": {}}
    hits = {"status": "violations", "violation_count": 2, "rule_counts": {"M1.S.4": 2}}
    outcome = writer.outcome_of
    assert outcome(0, clean, "") == "finished_clean"
    assert outcome(3, hits, "") == "finished_violations"
    assert outcome(3, clean, "") == outcome(0, hits, "") == "tool_error"
    assert outcome(0, {**hits, "status": "clean"}, "") == "tool_error"
    assert outcome(3, {**clean, "status": "violations"}, "") == "tool_error"
    for bad in (None, -1, False, 2.5, "2", 3):
        assert outcome(3, {**hits, "violation_count": bad}, "") == "tool_error"
    assert outcome(3, {**hits, "rule_counts": {"r": -1, "s": 3}}, "") == "tool_error"
    assert outcome(0, {}, "") == outcome(4, {"status": "coverage_unknown"}, "") == "tool_error"
    assert outcome(1, {}, "klayout did not complete within 1.0s") == "did_not_finish_timeout"
    assert outcome(1, {}, "invalid --timeout-s argument") == "tool_error"
    assert outcome(1, {}, "version probe timed out") == "tool_error"
    for rc in (129, 130, 137, 143):
        assert outcome(rc, {}, "") == "did_not_finish_other"
    ran = {**hits, "provenance": {"klayout_version": "0.30.12"}}
    assert outcome(3, ran, "", "KLayout 0.30.12") == "finished_violations"
    assert outcome(3, ran, "", "KLayout 0.28.5") == "tool_error"
    assert outcome(1, {}, "std::bad_alloc") == "did_not_finish_oom"
    deep = {"deck_execution": {"mode": "hierarchical"}}
    assert writer.mode_error("hierarchical", deep) is None and writer.mode_error("flat", {}) is None
    # A deck with no execution_mode, or one that fell back, ran flat.
    for fell_back in ({}, {"deck_execution": {"mode": "flat"}}):
        assert "ran flat" in writer.mode_error("hierarchical", fell_back)
    assert "ran hierarchical" in writer.mode_error("flat", deep)


def main():
    check_outcomes()
    check_capture_timing()
    check_external_timing()
    check_mode_note()
    check_deck_grid_hierarchy()
    check_client_capture()
    check_replay_root()
    external_count = check_external_batch_refusals()
    external_runs = check_external_runs()
    paths = sorted((ROOT / "layout/tool-scaling").glob("*-drc-*.json"))
    records = [p for p in paths if not p.name.endswith((".report.json", ".batch-run.json"))]
    assert records, "no DRC records"
    for path in records:
        assert not path.name.endswith(".pending.json"), f"finalize {path} with the filed gap URL"
    check_no_orphans(ROOT / "layout/tool-scaling")
    check_shape_counts([json.loads(path.read_text()) for path in sorted([
        *records, *(ROOT / "layout/tool-scaling").glob("*-lvs-*.json")])])
    assert any(json.loads(path.read_text())["corrects"] == FIRST_RECORD for path in records), (
        "missing coverage correction for the first run"
    )
    for path in records:
        record = json.loads(path.read_text())
        with expect_timing_reads():
            check_record(ROOT, path, record)
        if record["outcome"] == "finished_violations":
            # The review's negative controls change only the published JSON.
            mutations = [
                ("array_size", "16x16", "unverified array size"),
                ("outcome", "finished_clean", "expected finished_violations, got finished_clean"),
                ("wall_seconds", None, "wall_seconds disagrees with the timing sidecars"),
                ("peak_rss_kib", 0, "peak_rss_kib disagrees with the timing sidecars"),
            ]
            if record["corrects"] == FIRST_RECORD:
                deck = record["deck"]
                mutations.extend([
                    ("deck", {**deck, "rules_missing": []}, "rules_missing disagrees"),
                    ("deck", {**deck, "rules_skipped": deck["rules_missing"]}, "rules_skipped disagrees"),
                ])
            check_rejects(path, record, mutations)
        elif record["outcome"] == "did_not_finish_timeout":
            other = "flat" if record["mode"] == "hierarchical" else "hierarchical"
            check_rejects(path, record, [
                ("mode", other, "mode disagrees with the command or record ID"),
                ("deck", {**record["deck"], "rules_missing": []}, "rules_missing disagrees"),
            ])
    print(f"PASS: verdict controls, {len(records)} block DRC records and {external_count} external batch refusals, "
          f"{external_runs} external worker runs")


if __name__ == "__main__":
    main()
