#!/usr/bin/env python3
"""write-record.py REPORT OUT RC START END LOAD_BEFORE LOAD_AFTER SYNTH_RECORD KLT THREADS

Called by run.sh: copies the routed GDS, DEF and post-route netlist that the klt
report names into OUT, rewrites the report without host paths, and writes
OUT/run.json (outcome, wall time and peak memory, host and load). A run that
did not finish still gets run.json with the elapsed time and last peak memory
-- or with null timings, if /usr/bin/time was itself killed and never wrote
time-v.txt. The peak memory is the larger of `/usr/bin/time -v`'s figure and the
process-tree sample of peak-rss.txt (sample-peak-rss.py), because `/usr/bin/time`
never accounts a process the timeout killed; `peak_rss_source` names which.

The GDS and the DEF are stored gzip-compressed, as npu_top.gds.gz and
npu_top.def.gz: the n8 stream is over GitHub's 100 MB per-file limit raw, and
KLayout reads a compressed stream by content. The compression is deterministic
(no mtime, no file name in the header), so two records of one stream hold
byte-identical files, and artifact_sha256 is the sha256 of the file in the
record.

`outcome` is `finished` only when klt exited 0 with `status: ok` and all three
artifacts (GDS, DEF, post-route netlist) were copied into OUT; anything else,
including a report that names a file that is not on disk, is `did_not_finish`.
In the saved report.json each of the three paths names the copy in OUT, so a
path that resolves there means the artifact is in the record.
"""
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

report_p, out, rc, start, end, load_before, load_after, rec_in, klt, threads = sys.argv[1:11]
try:
    rep = json.load(open(report_p))
except Exception:
    rep = {}

# Absent when /usr/bin/time was killed before writing it: a run that did not
# finish still gets run.json, with null timings.
try:
    tv = open(os.path.join(out, "time-v.txt")).read()
except Exception:
    tv = ""


def tv_get(pattern):
    m = re.search(pattern, tv)
    return m.group(1) if m else None


wall = tv_get(r"Elapsed \(wall clock\) time \(h:mm:ss or m:ss\): (\S+)")
secs = None
if wall:
    secs = sum(float(v) * 60 ** i for i, v in enumerate(reversed(wall.split(":"))))
peak = int(tv_get(r"Maximum resident set size \(kbytes\): (\d+)") or 0)
# /usr/bin/time never accounts a process the timeout killed without a reap, so
# take the larger of its figure and the tree's sampled VmHWM (sample-peak-rss.py).
try:
    sampled = int(open(os.path.join(out, "peak-rss.txt")).read().strip() or 0)
except (OSError, ValueError):
    sampled = 0
if sampled > peak:
    peak, peak_source = sampled, "process-tree VmHWM sampler (layout/flow/sample-peak-rss.py)"
elif peak:
    peak_source = "/usr/bin/time -v"
else:
    peak_source = None


def as_path(v):
    return v.get("path") if isinstance(v, dict) else v


ARTIFACTS = (("gds_path", "npu_top.gds.gz", True), ("def_path", "npu_top.def.gz", True),
             ("verilog_path", "npu_top_postroute.v", False))
copied = {}
for key, name, gz in ARTIFACTS:
    p = as_path(rep.get(key))
    dest = None
    if p and os.path.isfile(p):
        with open(p, "rb") as src, open(os.path.join(out, name), "wb") as dst:
            if gz:
                # filename="": GzipFile would otherwise take the name from the
                # open file and embed it in the header.
                with gzip.GzipFile(filename="", fileobj=dst, mode="wb", mtime=0) as z:
                    shutil.copyfileobj(src, z)
            else:
                shutil.copyfileobj(src, dst)
        h = hashlib.sha256()
        with open(os.path.join(out, name), "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        copied[name] = h.hexdigest()
        dest = name
    if key in rep:
        rep[key] = dest
status = "finished" if rc == "0" and rep.get("status") == "ok" and len(copied) == len(ARTIFACTS) \
    else "did_not_finish"
json.dump(rep, open(os.path.join(out, "report.json"), "w"), indent=2, sort_keys=True)

# A batch-fleet `repo-script` job (layout/flow/batch-route.sh) exports these;
# its instance runs one job, unlike a shared dispatch worker.
batch = os.environ.get("RS_SYNTHETIC_HEAD") == "1"
note = ("batch fleet repo-script job; this instance runs no other job"
        if batch else "shared dispatch host; other jobs run concurrently")


def first_line(*cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=60).stdout.strip().splitlines()[0]
    except Exception:
        return None


klt_args = [klt] if os.path.isabs(klt) and os.path.isfile(klt) else klt.split()
meta = {
    "schema": "layout-pnr-record/1",
    "record_id": os.path.basename(out),
    "synth_record": rec_in,
    "outcome": status,
    "klt_exit_code": int(rc),
    "klt_version": first_line(*klt_args, "--version"),
    "openroad_version": rep.get("engine_version"),
    "openroad_threads": int(threads),
    "wall_seconds": secs,
    "peak_rss_kib": peak or None,
    "peak_rss_source": peak_source,
    "started_utc": start,
    "ended_utc": end,
    "host": {
        "id": os.uname().nodename,
        "cpu_cores": os.cpu_count(),
        "load_avg_before": load_before,
        "load_avg_after": load_after,
        "note": note,
    },
    "artifact_sha256": copied,
    "predicted": True,
}
if batch:
    meta["source"] = {"commit": os.environ.get("RS_COMMIT") or None,
                      "tarball_sha256": os.environ.get("RS_SRC_SHA256")}
json.dump(meta, open(os.path.join(out, "run.json"), "w"), indent=2)
print(json.dumps({k: meta[k] for k in ("outcome", "wall_seconds", "peak_rss_kib")}))
