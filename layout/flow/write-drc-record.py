#!/usr/bin/env python3
"""Capture a batch DRC run. Finalize a failed run after its gap issue is filed."""

import argparse
import filecmp
import json
import math
import os
import socket
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python3 -I
from record_common import parse_gnu_time


def read_json(path):
    try:
        value = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def diagnostics(prefix, report):
    messages = [str(report.get("error", ""))]
    for suffix in (".stdout.txt", ".stderr.txt"):
        log = prefix.with_suffix(suffix)
        if log.is_file():
            messages.append(log.read_text(errors="replace"))
    return "\n".join(messages)


def outcome_of(rc, report, error_text, klayout_version=None):
    # The probed engine must be the one the report says ran the deck.
    ran = (report.get("provenance") or {}).get("klayout_version")
    if klayout_version is not None and ran is not None and klayout_version.split()[-1:] != [ran]:
        return "tool_error"
    status = report.get("status")
    if status in ("clean", "violations"):
        count = report.get("violation_count")
        rules = report.get("rule_counts")
        if (type(count) is int and isinstance(rules, dict)
                and all(type(n) is int and n >= 0 for n in rules.values())
                and sum(rules.values()) == count):
            if rc == 0 and status == "clean" and count == 0:
                return "finished_clean"
            if rc == 3 and status == "violations" and count > 0:
                return "finished_violations"
        return "tool_error"

    low = error_text.lower()
    if "klayout did not complete within" in low or "klayout timed out" in low:
        return "did_not_finish_timeout"
    if "bad_alloc" in low or "out of memory" in low:
        return "did_not_finish_oom"
    if rc in (129, 130, 137, 143) or "sigkill" in low:
        return "did_not_finish_other"  # a signal alone does not establish OOM
    return "tool_error"


def write_new(path, record):
    """Publish complete JSON without replacing any previous run."""
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent) as tmp:
        json.dump(record, tmp, indent=2)
        tmp.write("\n")
        tmp.flush()
        try:
            os.link(tmp.name, path)
        except FileExistsError:
            # A retry can find a complete record if publication stopped
            # between linking it and removing the pending file.
            if read_json(path) != record:
                sys.exit(f"record already exists: {path}")


def finalize(argv):
    p = argparse.ArgumentParser(description="Publish a failed DRC record with its filed gap issue.")
    p.add_argument("pending", type=Path)
    p.add_argument("--gap-issue", required=True)
    p.add_argument("--memory-limit-gib", type=float, help="memory ceiling confirmed for an OOM")
    a = p.parse_args(argv)
    url = urlsplit(a.gap_issue)
    if url.scheme not in ("https", "http") or not url.hostname or not url.path.strip("/"):
        p.error("--gap-issue needs the URL of the filed issue")
    record = read_json(a.pending)
    if a.pending.name != f"{record.get('record_id')}.pending.json" or record.get("outcome") not in (
            "did_not_finish_timeout", "did_not_finish_oom", "did_not_finish_other", "tool_error"):
        p.error("expected a pending failed DRC run")
    if a.memory_limit_gib is not None:
        if (record["outcome"] != "did_not_finish_oom" or not math.isfinite(a.memory_limit_gib)
                or a.memory_limit_gib <= 0):
            p.error("--memory-limit-gib requires an OOM and a positive finite limit")
        record["limit_hit"] = {"ram_gib": a.memory_limit_gib}
    record["gap_issue"] = a.gap_issue
    path = a.pending.with_name(record["record_id"] + ".json")
    write_new(path, record)
    a.pending.unlink(missing_ok=True)
    print(f"Published {path}")


def capture():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("out", "stem", "gds", "gds-sha256", "deck-sha256", "stats", "cells",
                 "klt-version", "klayout-version", "load", "command"):
        p.add_argument(f"--{name}", required=True)
    p.add_argument("--rc", type=int, required=True)
    p.add_argument("--timeout-s", type=int, required=True)
    a = p.parse_args()
    prefix = Path(a.out) / a.stem
    for suffix in (".json", ".pending.json"):
        if prefix.with_suffix(suffix).exists():
            sys.exit(f"record already exists: {prefix.with_suffix(suffix)}")
    report_path = prefix.with_suffix(".report.json")
    report = read_json(report_path)
    stdout = prefix.with_suffix(".stdout.txt")
    stderr = prefix.with_suffix(".stderr.txt")
    if report_path.is_file():
        if stdout.is_file() and (stdout.stat().st_size == 0 or filecmp.cmp(stdout, report_path, shallow=False)):
            stdout.unlink()
    else:
        report_path = stdout if stdout.is_file() and stdout.stat().st_size else stderr
    outcome = outcome_of(a.rc, report, diagnostics(prefix, report), a.klayout_version)
    finished = outcome.startswith("finished_")
    timing = prefix.with_suffix(".time-v.txt")
    wall, rss = parse_gnu_time(timing.read_text() if timing.is_file() else "")
    stats, cells = read_json(a.stats), read_json(a.cells)
    mem_kib = next(int(l.split()[1]) for l in Path("/proc/meminfo").read_text().splitlines()
                   if l.startswith("MemTotal:"))
    record = {
        "schema": "tool-scaling-record/1",
        "record_id": a.stem,
        "corrects": None,
        "tool": "drc",
        "array_size": "8x8",
        "mode": "flat",
        "layout": {
            "path": a.gds,
            "sha256": a.gds_sha256,
            "shape_count": (stats.get("total") or {}).get("flattened_polygon_count"),
            "cell_count": cells.get("cell_count"),
        },
        "deck": {
            "name": "asap7.drc",
            "content_hash": f"sha256:{a.deck_sha256}",
            "rules_missing": (report.get("coverage") or {}).get("rules_skipped", []),
        },
        "klt_version": a.klt_version,
        "klayout_version": a.klayout_version,
        "host": {
            "id": os.environ.get("RECORD_HOST_ID", socket.gethostname()),
            "cpu_cores": os.cpu_count(),
            "ram_gib": round(mem_kib / 1048576, 1),
            "load": a.load,
        },
        "command": a.command,
        "exit_code": a.rc,
        "wall_seconds": wall,
        "peak_rss_kib": rss,
        "outcome": outcome,
        "violations": report["violation_count"] if finished else None,
        "waivers": 0,
        "limit_hit": {"timeout_s": a.timeout_s} if outcome == "did_not_finish_timeout" else None,
        "gap_issue": None,
        "report": str(report_path),
        "notes": ("shape_count is klt stats' flattened_polygon_count, "
                  "cell_count the number of cells klt cells lists. peak_rss_kib is the largest "
                  "single process reported by GNU time. deck.content_hash identifies the deck file run."),
    }
    path = prefix.with_suffix(".json" if finished else ".pending.json")
    write_new(path, record)
    print(f"write-drc-record: {outcome}, wall {wall} s, peak RSS {rss} KiB")
    if not finished:
        print(f"After filing the gap, run: python3 -I layout/flow/write-drc-record.py finalize "
              f"{path} --gap-issue <issue-url>")


if __name__ == "__main__":
    if sys.argv[1:2] == ["finalize"]:
        finalize(sys.argv[2:])
    else:
        capture()
