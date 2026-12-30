#!/usr/bin/env python3
"""Each committed flat DRC record matches its report, and write-drc-record.py
does not label a run that did not finish as finished."""

import importlib.util
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location(
    "writer", ROOT / "layout/flow/write-drc-record.py")
writer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(writer)

assert writer.outcome_of(0, {"status": "clean"}, "") == "finished_clean"
assert writer.outcome_of(3, {"status": "violations"}, "") == "finished_violations"
assert writer.outcome_of(1, {}, "klayout timed out") == "did_not_finish_timeout"
assert writer.outcome_of(137, {}, "") == "did_not_finish_oom"
assert writer.outcome_of(1, {}, "bad deck") == "tool_error"
assert writer.outcome_of(4, {"status": "coverage_unknown"}, "") == "tool_error"

records = [p for p in sorted((ROOT / "layout/tool-scaling").glob("*-drc-*.json"))
           if not p.name.endswith((".report.json", ".batch-run.json"))]
assert records, "no DRC records"
for path in records:
    record = json.loads(path.read_text())
    assert record["record_id"] == path.stem, path
    if not record["outcome"].startswith("finished_"):
        assert record["violations"] is None and record["gap_issue"], path
        continue
    report = json.loads((ROOT / record["report"]).read_text())
    provenance = report["provenance"]
    assert provenance["input"]["content_hash"] == f"sha256:{record['layout']['sha256']}", path
    assert provenance["deck"]["content_hash"] == record["deck"]["content_hash"], path
    assert report["violation_count"] == record["violations"], path
    assert sum(report["rule_counts"].values()) == record["violations"], path
print(f"PASS: {len(records)} record(s)")
