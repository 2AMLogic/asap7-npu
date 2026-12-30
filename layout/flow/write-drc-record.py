#!/usr/bin/env python3
"""Write one tool-scaling record (spec/tool-scaling-record.md) for a flat
`klt drc` run of batch-drc.sh. A run that does not finish is recorded too."""

import argparse
import json
import os
import socket
from pathlib import Path


def read_json(path):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {}


def time_v(path):
    """(wall seconds, peak RSS KiB) from GNU `time -v`; None if absent."""
    wall = rss = None
    try:
        lines = Path(path).read_text().splitlines()
    except OSError:
        return wall, rss
    for line in lines:
        key, _, value = line.strip().rpartition(": ")
        if key.startswith("Elapsed (wall clock) time"):
            wall = 0.0
            for part in value.split(":"):
                wall = wall * 60 + float(part)
        elif key == "Maximum resident set size (kbytes)":
            rss = int(value)
    return wall, rss


def outcome_of(rc, report, error_text):
    """rc 0/3 with a report is a finished run; anything else did not finish."""
    if rc in (0, 3) and report.get("status") in ("clean", "violations"):
        return "finished_clean" if report["status"] == "clean" else "finished_violations"
    low = error_text.lower()
    if "timed out" in low or "timeout" in low:
        return "did_not_finish_timeout"
    if "bad_alloc" in low or "out of memory" in low or "sigkill" in low or rc == 137:
        return "did_not_finish_oom"
    # A report with another status (coverage_unknown, error) is a tool error.
    return "tool_error"


def main():
    p = argparse.ArgumentParser()
    for name in ("out", "stem", "gds", "gds-sha256", "deck-sha256", "stats", "cells",
                 "klt-version", "klayout-version", "load", "command"):
        p.add_argument(f"--{name}", required=True)
    p.add_argument("--rc", type=int, required=True)
    p.add_argument("--timeout-s", type=int, required=True)
    a = p.parse_args()
    out = Path(a.out)
    report_path = out / f"{a.stem}.report.json"
    report = read_json(report_path)
    error_text = ""
    for suffix in ("stdout.txt", "stderr.txt"):
        f = out / f"{a.stem}.{suffix}"
        if f.is_file():
            error_text += f.read_text(errors="replace")
    if report_path.is_file():
        (out / f"{a.stem}.stdout.txt").unlink(missing_ok=True)  # repeats the report
    else:
        report_path = out / f"{a.stem}.stdout.txt"  # the error envelope
    outcome = outcome_of(a.rc, report, error_text)
    finished = outcome.startswith("finished_")
    wall, rss = time_v(out / f"{a.stem}.time-v.txt")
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
        "wall_seconds": wall,
        "peak_rss_kib": rss,
        "outcome": outcome,
        "violations": report.get("violation_count") if finished else None,
        "waivers": 0,
        "limit_hit": None if finished else {"timeout_s": a.timeout_s, "ram_gib": round(mem_kib / 1048576, 1)},
        "gap_issue": None,
        "report": str(report_path),
        "notes": (f"klt drc exit {a.rc}. shape_count is klt stats' flattened_polygon_count, "
                  "cell_count the number of cells klt cells lists. peak_rss_kib is the largest "
                  "single process under /usr/bin/time, not the sum of klt and klayout. "
                  "deck.content_hash is the hash of the deck file run, as in the report."),
    }
    (out / f"{a.stem}.json").write_text(json.dumps(record, indent=2) + "\n")
    print(f"write-drc-record: {outcome}, wall {wall} s, peak RSS {rss} KiB")


if __name__ == "__main__":
    main()
