#!/usr/bin/env python3
"""Restore the exact routed DEF pinned by a post-route STA record.

Run from the repository root. Supply an archived gzip file or the batch
jobs prefix. Only the DEF is fetched. Verify both pins before publishing
the file beside the route's run.json, without replacing an existing file.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from record_common import sha256


def restore(sta, archive, jobs_uri):
    records = Path("layout/records")
    run = json.loads((sta / "run.json").read_text())
    route = Path(run["def_record"])
    if route.parent != records or route.name in ("", ".", ".."):
        raise ValueError(f"expected a route under {records}, got {route}")
    target = route / "npu_top.def.gz"
    expected = json.loads((route / "run.json").read_text())["artifact_sha256"][target.name]
    pins = (sta / "inputs.sha256").read_text().splitlines()
    relative = os.path.relpath(target, sta)
    def_pins = [pin for pin in pins if pin.partition("  ")[2] == relative]
    if def_pins != [f"{expected}  {relative}"]:
        raise ValueError(f"{sta}/inputs.sha256 disagrees with {route}/run.json on {target.name}")

    if target.exists():
        if sha256(target) != expected:
            raise ValueError(f"existing {target} has the wrong SHA-256")
    else:
        with tempfile.TemporaryDirectory(dir=route) as work:
            candidate = Path(work) / target.name
            if archive:
                shutil.copyfile(archive, candidate)
            else:
                job = json.loads((route / "batch-status.json").read_text())["job_id"]
                if not re.fullmatch(r"rs-[a-zA-Z0-9-]+-s[0-9]+", job):
                    raise ValueError(f"invalid batch job ID: {job!r}")
                uri = f"{jobs_uri.rstrip('/')}/{job}/outputs/files/{target}"
                subprocess.run(["aws", "s3", "cp", "--only-show-errors", uri, candidate], check=True)
            actual = sha256(candidate)
            if actual != expected:
                raise ValueError(f"{target} has SHA-256 {actual}, expected {expected}")
            os.link(candidate, target)
    print(f"{expected}  {target}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sta", type=Path, help="post-route STA record")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--from", dest="archive", type=Path, help="archived npu_top.def.gz")
    source.add_argument("--jobs-uri", help="S3 jobs prefix for the original batch run")
    args = parser.parse_args()
    try:
        restore(args.sta, args.archive, args.jobs_uri)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"restore-route-def: {error}\n")
