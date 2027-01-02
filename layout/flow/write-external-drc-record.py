#!/usr/bin/env python3
"""Worker-side DRC records for the external chip_v1p1 stream (issue #142).

host    print the worker's identity; run on the worker in the klt environment
record  turn one collected shard of batch-external-drc.sh into an appended
        record and its sidecars under layout/tool-scaling/external/
"""
import argparse
import importlib.util
import json
import os
import re
import shutil
import socket
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "layout/tool-scaling/external"
ASSET = "chip_v1p1.gds.gz"
ASSET_BYTES = 573625959
ASSET_SHA256 = "53f1bbb4385c9197728969f490652bc0c32a24938599e36c002bf0178fece900"
DECK_SPEC = "layout/flow/asap7-drc-deck-candidate.json"
EXTERNAL = {
    "repo": "https://github.com/AnonymousR2021/chip-design-by-conversation",
    "release": "v1.1",
    "commit": "e582e5c20a82673266040a487d5c3c2a2d2d4943",
    "asset": ASSET,
    "licence": "Apache-2.0",
    "licence_commit": "4cfd8883ac70bc4e0271b6ce88d1e8d5b99661ef",
}
# The full-stream study, section 6: flat shapes under npu_chip, defined structures.
SHAPE_COUNT, CELL_COUNT = 304778334989, 150
# job-out file -> committed sidecar suffix
SIDECARS = {"stdout.txt": ".stdout.txt", "stderr.txt": ".stderr.txt", "time-v.txt": ".time-v.txt",
            "elapsed.txt": ".elapsed.txt", "peak-rss.txt": ".peak-rss.txt",
            "deck-stdout.txt": ".deck-stdout.txt", "deck-stderr.txt": ".deck-stderr.txt",
            "job-stderr.txt": ".job-stderr.txt", "oom.txt": ".oom.txt"}
SIDECAR_BYTES = 16384


def host():
    from klayout_tools.env_provenance import opaque_host_id

    with open("/proc/meminfo", encoding="utf-8") as fh:
        mem_kib = next(int(line.split()[1]) for line in fh if line.startswith("MemTotal:"))
    with open("/proc/loadavg", encoding="utf-8") as fh:
        load = " ".join(fh.read().split()[:3])
    print(json.dumps({"id": opaque_host_id(socket.gethostname()), "cpu_cores": os.cpu_count(),
                      "ram_gib": round(mem_kib / 1048576, 1), "load": f"load average before {load}"}))


def drc_writer():
    spec = importlib.util.spec_from_file_location("drc_writer", ROOT / "layout/flow/write-drc-record.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def text_of(path):
    return path.read_text(errors="replace") if path.is_file() else ""


def derive(writer, prefix, worker):
    """Every record field that the committed sidecars establish."""
    facts = worker["facts"]
    report = writer.read_json(prefix.with_suffix(".report.json"))
    rc = facts.get("exit_code")
    launched = facts.get("step") in ("drc", "done") and bool(facts.get("command"))
    timing = writer.read_timing(prefix.with_suffix(".time-v.txt")) if launched else None
    logs = "\n".join([str(report.get("error", ""))] + [
        text_of(prefix.with_suffix(s))
        for s in (".stdout.txt", ".stderr.txt", ".deck-stderr.txt", ".oom.txt")])
    if not launched:
        outcome, error = "not_started", None
    elif rc is None:
        outcome, error = "did_not_finish_other", None  # the job ended around the run
    else:
        outcome, error = writer.classify(
            worker["mode"], rc, report, logs, facts.get("klayout_version"), timing, ASSET_SHA256)
    finished = outcome.startswith("finished_")
    wall, rss = writer.measurements(prefix, timing, finished) if launched else (None, None)
    ran = (report.get("deck_execution") or {}).get("mode")
    if ran is None:
        line = re.search(r"^asap7 execution_mode: (flat|hierarchical)\b",
                         text_of(prefix.with_suffix(".deck-stdout.txt")), re.M)
        ran = line[1] if line else None
    return {"outcome": outcome, "error": error, "executed_mode": ran, "exit_code": rc,
            "wall_seconds": wall, "peak_rss_kib": rss,
            "violations": report.get("violation_count") if finished else None,
            "rules_skipped": (report.get("coverage") or {}).get("rules_skipped")}


def record(argv):
    p = argparse.ArgumentParser(description="Append one worker record from a collected shard.")
    p.add_argument("shard", type=Path, help="collected <out>/sNN directory")
    p.add_argument("--mode", choices=("flat", "hierarchical"), required=True)
    p.add_argument("--date", required=True)
    p.add_argument("--seq", type=int, required=True)
    p.add_argument("--job-id", required=True)
    p.add_argument("--submit-command", required=True)
    p.add_argument("--timeout-s", type=int, required=True)
    p.add_argument("--gap-issue")
    p.add_argument("--note", default="")
    a = p.parse_args(argv)
    writer = drc_writer()
    deck = writer.load_deck_spec(ROOT / DECK_SPEC)
    stem = f"{a.date}-drc-chip-v1p1-{a.mode}-{a.seq}"
    prefix = OUT / stem
    if list(OUT.glob(stem + ".*")):
        sys.exit(f"record already exists: {stem}")
    job = a.shard / "files/job-out"

    def read(name):
        return text_of(job / name).strip()

    hostinfo = writer.read_json(job / "host.json") or None

    def portable(text):
        text = re.sub(r"\bip-\d+-\d+-\d+-\d+\b", (hostinfo or {}).get("id", "<host>"), text)
        return writer.ABSOLUTE_PATH.sub("<external-path>", text)

    for name, suffix in SIDECARS.items():
        text = portable(text_of(job / name))
        if not text:
            continue
        if len(text) > SIDECAR_BYTES:
            text = "[head dropped]\n" + text[-SIDECAR_BYTES:]
        prefix.with_suffix(suffix).write_text(text)
    report = writer.read_json(job / "report.json")
    if report:
        # Rule-name lists repeat the deck; per-instance violations are omitted.
        kept = {k: report[k] for k in ("schema_version", "deck", "engine", "deck_execution", "status",
                                       "violation_count", "rule_counts", "coverage_assertion",
                                       "provenance", "dbu_um", "error") if k in report}
        coverage = report.get("coverage") or {}
        if coverage:
            kept["coverage"] = {k: coverage[k] for k in ("rules_skipped", "unmodeled_rules") if k in coverage}
        prefix.with_suffix(".report.json").write_text(portable(json.dumps(kept, indent=2)) + "\n")
    if (a.shard / "run.json").is_file():
        shutil.copyfile(a.shard / "run.json", prefix.with_suffix(".batch-run.json"))
    rc = read("exit-code.txt")
    worker = {
        "mode": a.mode, "job_id": a.job_id, "submit_command": a.submit_command,
        "timeout_s": a.timeout_s,
        "facts": {
            "step": read("step.txt") or None,
            "exit_code": int(rc) if rc else None,
            "command": read("command.txt") or None,
            "klt_version": read("klt-version.txt") or None,
            "klayout_version": read("klayout-version.txt") or None,
            "host": hostinfo,
            "asset": writer.read_json(job / "asset.json") or None,
            "deck": writer.read_json(job / "deck.json") or None,
        },
    }
    prefix.with_suffix(".worker.json").write_text(json.dumps(worker, indent=2) + "\n")
    facts = worker["facts"]
    got = derive(writer, prefix, worker)
    finished = got["outcome"].startswith("finished_")
    if not finished and not a.gap_issue:
        sys.exit(f"{stem}: {got['outcome']} needs --gap-issue (sidecars written; remove {stem}.* to retry)")
    report_path = prefix.with_suffix(".report.json")
    if not report_path.is_file():
        report_path = next((s for s in (prefix.with_suffix(".stderr.txt"),
                                        prefix.with_suffix(".job-stderr.txt")) if s.is_file()),
                           prefix.with_suffix(".worker.json"))
    skipped = got.pop("rules_skipped")
    error = got.pop("error")
    value = {
        "schema": "tool-scaling-record/1", "record_id": stem, "corrects": None, "tool": "drc",
        "array_size": None, "mode": a.mode, "executed_mode": got["executed_mode"],
        "layout": {"path": None, "sha256": ASSET_SHA256, "external": EXTERNAL,
                   "shape_count": SHAPE_COUNT, "cell_count": CELL_COUNT},
        "deck": {"name": "asap7.drc", "content_hash": "sha256:" + deck["sha256"], "spec": DECK_SPEC,
                 "rules_missing": deck["rules_missing"],
                 **({} if skipped is None else {"rules_skipped": skipped})},
        "klt_version": facts["klt_version"], "klayout_version": facts["klayout_version"],
        "host": facts["host"], "command": facts["command"],
        "exit_code": got["exit_code"], "wall_seconds": got["wall_seconds"],
        "peak_rss_kib": got["peak_rss_kib"], "outcome": got["outcome"],
        "violations": got["violations"], "waivers": 0,
        "limit_hit": {"timeout_s": a.timeout_s} if got["outcome"] == "did_not_finish_timeout" else None,
        "gap_issue": a.gap_issue, "report": str(report_path.relative_to(ROOT)),
        "notes": ("The worker fetched and verified the release asset; flat shape and structure counts "
                  "are the full-stream study's (layout/studies/2026-12-26-arxiv-2612.36377-comparison.md, "
                  "section 6). Partial deck, successor to the one in spec/decisions/0003. No black-box "
                  "exclusions: standard-cell interiors were included. Seven referenced SRAM masters have "
                  "empty footprints. No evidence about the 8x8 block." +
                  (f" Verdict refused: {error}." if error else "") + (f" {a.note}" if a.note else "")),
    }
    writer.write_new(prefix.with_suffix(".json"), value)
    print(f"{stem}: {got['outcome']}, mode confirmed {got['executed_mode']}, "
          f"wall {got['wall_seconds']} s, peak RSS {got['peak_rss_kib']} KiB")


if __name__ == "__main__":
    if sys.argv[1:] == ["host"]:
        host()
    elif sys.argv[1:2] == ["record"]:
        record(sys.argv[2:])
    else:
        sys.exit(__doc__)
