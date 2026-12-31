#!/usr/bin/env python3
"""Replay one chip_v1p1 batch request and capture its client measurements on Linux."""

import argparse
import json
import os
import shlex
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python3 -I
from record_common import sha256


EXTERNAL = Path(__file__).resolve().parents[1] / "tool-scaling/external"


def measure(command, scratch, stderr):
    # wait4 accounts for this child alone, excluding the git and version probes.
    with stderr.open("xb") as diagnostic:
        start = time.monotonic_ns()
        with subprocess.Popen(command, cwd=scratch, stderr=diagnostic) as client:
            _, status, usage = os.wait4(client.pid, 0)
            elapsed_ns = time.monotonic_ns() - start
            client.returncode = os.waitstatus_to_exitcode(status)
    return {"exit_code": client.returncode, "elapsed_ns": elapsed_ns, "peak_rss_kib": usage.ru_maxrss}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("flat", "hierarchical"))
    parser.add_argument("scratch", type=Path, help="git root containing only the release and deck")
    parser.add_argument("prefix", type=Path, help="new sidecar prefix outside the input tree")
    args = parser.parse_args()
    original = EXTERNAL / f"2026-12-31-drc-chip-v1p1-{args.mode}-1.json"
    record = json.loads(original.read_text())
    report = json.loads(original.with_suffix(".report.json").read_text())
    command = shlex.split(record["command"])
    if command[:2] != ["klt", "drc"] or command[command.index("--backend") + 1] != "batch":
        parser.error("expected a klt drc batch request")
    # KLT packages the layout's whole worktree, while ls-files alone lists only the current subtree.
    root = args.scratch.resolve()
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=root, capture_output=True, text=True)
    if top.returncode != 0 or Path(top.stdout.rstrip("\n")) != root:
        parser.error("scratch must be the Git worktree root")
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=root).split(b"\0")
    if sorted(tracked[:-1]) != sorted(name.encode() for name in report["inputs"]):
        parser.error("expected exactly the two recorded inputs in the git index")
    inputs = {}
    for name in report["inputs"]:
        path = root / name
        inputs[name] = {"bytes": path.stat().st_size, "sha256": sha256(path)}
        if inputs[name] != report["inputs"][name]:
            parser.error(f"{name} differs from the recorded input")
    versions = {
        "klt_version": subprocess.check_output(["klt", "--version"], text=True).strip(),
        "klayout_version": subprocess.check_output(
            [os.environ.get("KLT_KLAYOUT_BINARY", "klayout"), "-v"], text=True).strip(),
    }
    for name, value in versions.items():
        if value != record["submission"][name]:
            parser.error(f"unexpected {name}: {value}")

    stderr = args.prefix.with_suffix(".stderr.txt")
    timing = args.prefix.with_suffix(".time.json")
    if timing.exists():
        parser.error(f"already exists: {timing}")
    result = measure(command, root, stderr)
    with timing.open("x") as output:
        json.dump({"command": record["command"], "inputs": inputs, **versions, **result}, output, indent=2)
        output.write("\n")
    # Match the recorded file count, byte total and cap without changing the captured stderr.
    expected = report["stderr"]
    expected["error"]["message"] = expected["error"]["message"].replace("<batch-root>", str(root))
    if result["exit_code"] != record["submission"]["exit_code"] or json.loads(stderr.read_bytes()) != expected:
        sys.exit(f"client outcome differs from the recorded refusal, see {stderr}")


if __name__ == "__main__":
    main()
