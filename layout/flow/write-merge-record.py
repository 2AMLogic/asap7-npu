#!/usr/bin/env python3
"""write-merge-record.py WORK OUT RC START END LOAD_BEFORE LOAD_AFTER DEF_RECORD DEF_GZ_SHA256 KLT TIMEOUT_S

Called by merge-def.sh: writes OUT/report.json (klt's report with the artifact
paths rewritten), OUT/stack-samples.txt and OUT/run.json from the scratch
directory WORK. A run that did not finish still gets run.json and the samples.

`outcome` is `finished` only when klt exited 0 with `status: ok` and the merged
GDS it wrote was copied into OUT (npu_top.gds.gz); anything else is
`did_not_finish` and claims no GDS.

`samples` in run.json summarizes the stack samples (stack-sampler/): for each
sample the chain of klayout_tools functions of the main thread, outermost
first, run-length encoded over time. It says where the samples were, not why.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

# `python3 -I` leaves the script's directory off sys.path.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from record_common import copy_artifact, sha256, timing  # noqa: E402

FRAME = re.compile(r'^  File "(.*)", line (\d+) in (\S+)$')


def parse_samples(text):
    """The main thread's frames of each dump, outermost first."""
    samples = []
    for dump in re.split(r"(?m)^Timeout \([^)]*\)!\n", text)[1:]:
        # faulthandler lists the main (oldest) thread last, innermost first.
        threads = [t for t in re.split(r"(?m)^(?=(?:Current thread|Thread) 0x)", dump) if t.strip()]
        frames = [m.groups() for m in map(FRAME.match, threads[-1].splitlines()) if m] if threads else []
        samples.append(frames[::-1])
    return samples


def summarize(samples, interval):
    runs = []
    for frames in samples:
        chain = [f"{os.path.basename(path)}:{line} {func}"
                 for path, line, func in frames if "klayout_tools" in path and "/cli/" not in path]
        if runs and runs[-1]["klayout_tools_frames"] == chain:
            runs[-1]["samples"] += 1
        else:
            runs.append({"samples": 1, "klayout_tools_frames": chain})
    return {"method": "faulthandler.dump_traceback_later watchdog thread inside the klt process "
                      "(layout/flow/stack-sampler/sitecustomize.py)",
            "interval_s": interval, "count": len(samples), "runs": runs}


def main():
    work, out, rc, start, end, load_before, load_after, def_rec, def_gz_sha, klt, timeout_s = sys.argv[1:12]
    try:
        rep = json.load(open(os.path.join(work, "report.json")))
    except Exception:
        rep = {}
    secs, peak, peak_source = timing(out)

    copied = {}
    # The report's gds_path is rewritten under portable_paths (a {path, scope}
    # object, or a null path), so take the file from the fresh scratch directory.
    merged = list(Path(work).rglob("*_from_def.gds"))
    if rc == "0" and rep.get("status") == "ok" and len(merged) == 1:
        copied["npu_top.gds.gz"] = copy_artifact(merged[0], os.path.join(out, "npu_top.gds.gz"), True)
    if "gds_path" in rep:
        rep["gds_path"] = "npu_top.gds.gz" if copied else None
    if "def_path" in rep:
        rep["def_path"] = os.path.join("..", os.path.basename(def_rec), "npu_top.def.gz")
    json.dump(rep, open(os.path.join(out, "report.json"), "w"), indent=2, sort_keys=True)

    try:
        text = open(os.path.join(work, "stack-samples.txt"), errors="replace").read()
    except OSError:
        text = ""
    # Drop the host's install prefix: it names a throwaway venv.
    text = re.sub(r'File "[^"]*/site-packages/', 'File "', text)
    open(os.path.join(out, "stack-samples.txt"), "w").write(text)
    interval = float(os.environ.get("KLT_STACK_INTERVAL_S", "30"))

    klt_args = [klt] if os.path.isabs(klt) and os.path.isfile(klt) else klt.split()
    try:
        version = subprocess.run([*klt_args, "--version"], capture_output=True, text=True,
                                 timeout=60).stdout.strip().splitlines()[0]
    except Exception:
        version = None

    batch = os.environ.get("RS_SYNTHETIC_HEAD") == "1"
    meta = {
        "schema": "layout-merge-record/1",
        "record_id": os.path.basename(out),
        "def_record": def_rec,
        "def_sha256": {"committed_npu_top.def.gz": def_gz_sha,
                       "unpacked_npu_top.def": sha256(os.path.join(work, "npu_top.def"))},
        "outcome": "finished" if copied else "did_not_finish",
        "klt_exit_code": int(rc),
        "klt_version": version,
        # batch-route.sh exports the commit it verified the installed klt against.
        "klt_commit": os.environ.get("KLT_COMMIT") or None,
        "timeout_seconds": int(timeout_s),
        "wall_seconds": secs,
        "peak_rss_kib": peak,
        "peak_rss_source": peak_source,
        "started_utc": start,
        "ended_utc": end,
        "host": {
            "id": os.uname().nodename,
            "cpu_cores": os.cpu_count(),
            "load_avg_before": load_before,
            "load_avg_after": load_after,
            "note": ("batch fleet repo-script job; this instance runs no other job"
                     if batch else "shared dispatch host; other jobs run concurrently"),
        },
        "samples": summarize(parse_samples(text), interval),
        "artifact_sha256": copied,
    }
    if batch:
        meta["source"] = {"commit": os.environ.get("RS_COMMIT") or None,
                          "tarball_sha256": os.environ.get("RS_SRC_SHA256")}
    json.dump(meta, open(os.path.join(out, "run.json"), "w"), indent=2)
    print(json.dumps({k: meta[k] for k in ("outcome", "wall_seconds", "peak_rss_kib")}))


if __name__ == "__main__":
    main()
