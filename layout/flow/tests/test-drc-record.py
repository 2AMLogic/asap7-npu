#!/usr/bin/env python3
"""Check committed flat DRC records against the tool's verdict and timed exit."""

import importlib.util
import json
import re
import shlex
import sys
from pathlib import Path
from urllib.parse import urlsplit

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("writer", ROOT / "layout/flow/write-drc-record.py")
writer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(writer)


def check_record(root, path, record):
    assert record["record_id"] == path.stem, path
    report_path = root / record["report"]
    assert report_path.is_file(), report_path
    report = writer.read_json(path.with_suffix(".report.json"))

    # The first record predates the structured exit_code. GNU time captured
    # the exit independently; when signalled, its trailing "Exit status" is 0.
    timing = path.with_suffix(".time-v.txt")
    rc = record.get("exit_code")
    if timing.exists():
        raw = timing.read_text()
        signal = re.search(r"^Command terminated by signal (\d+)$", raw, re.M)
        exit_status = re.search(r"^\s*Exit status: (\d+)$", raw, re.M)
        if signal or exit_status:
            observed = 128 + int(signal[1]) if signal else int(exit_status[1])
            assert rc is None or rc == observed, path
            rc = observed
    assert type(rc) is int, f"{path}: missing exit code"
    expected = writer.outcome_of(rc, report, writer.diagnostics(path, report),
                                 record["klayout_version"])
    assert record["outcome"] == expected, f"{path}: expected {expected}, got {record['outcome']}"
    if expected.startswith("finished_"):
        assert report_path == path.with_suffix(".report.json"), path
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
            cmd = shlex.split(record["command"])
            assert limit == {"timeout_s": int(cmd[cmd.index("--timeout-s") + 1])}, path
        elif expected == "did_not_finish_oom" and limit is not None:
            assert set(limit) == {"ram_gib"} and limit["ram_gib"] > 0, path
        else:
            assert limit is None, path


def check_no_orphans(directory):
    """Every file of a run belongs to a published record."""
    for path in sorted(directory.glob("*-drc-*-flat-*")):
        stem = path.name.split(".", 1)[0]
        assert (directory / f"{stem}.json").is_file(), f"orphaned run file, no {stem}.json: {path}"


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


def main():
    check_outcomes()
    paths = sorted((ROOT / "layout/tool-scaling").glob("*-drc-*-flat-*.json"))
    records = [p for p in paths if not p.name.endswith((".report.json", ".batch-run.json"))]
    assert records, "no flat DRC records"
    for path in records:
        assert not path.name.endswith(".pending.json"), f"finalize {path} with the filed gap URL"
    check_no_orphans(ROOT / "layout/tool-scaling")
    for path in records:
        record = json.loads(path.read_text())
        check_record(ROOT, path, record)
        if record["outcome"] == "finished_violations":
            # The review's negative control: change only the claimed outcome.
            try:
                check_record(ROOT, path, {**record, "outcome": "finished_clean"})
            except AssertionError as exc:
                assert "expected finished_violations, got finished_clean" in str(exc), exc
            else:
                raise AssertionError(f"{path}: accepted a false clean result")
    print(f"PASS: verdict controls and {len(records)} flat DRC record(s)")


if __name__ == "__main__":
    main()
