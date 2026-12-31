"""Shared run provenance, timing and artifact handling for the record writers.

The peak memory is the larger of `/usr/bin/time -v`'s figure (time-v.txt) and
the process-tree sample of peak-rss.txt (sample-peak-rss.py), because
`/usr/bin/time` never accounts a process the timeout killed.

The GNU `time -v` labels are decoded in one place, parse_gnu_time: the record
steps of sta-preroute.sh and postroute-sdf.sh call it from their `python3 -I`
heredocs too, so a change to the format or the duration conversion is made once.

The compression is deterministic (no mtime, no file name in the header), so two
records of one stream hold byte-identical files.
"""
import gzip
import hashlib
import json
import os
import re
import shutil


def version_line(probe):
    """Return the first line of the captured klt version, or None for a blank probe."""
    return next(iter(probe.strip().splitlines()), None)


def host_and_source(load_before, load_after):
    """Return the run's host details and, for a batch repo-script job, its source."""
    batch = os.environ.get("RS_SYNTHETIC_HEAD") == "1"
    host = {
        "id": os.uname().nodename,
        "cpu_cores": os.cpu_count(),
        "load_avg_before": load_before,
        "load_avg_after": load_after,
        "note": ("batch fleet repo-script job; this instance runs no other job"
                 if batch else "shared dispatch host; other jobs run concurrently"),
    }
    source = None
    if batch:
        source = {"commit": os.environ.get("RS_COMMIT") or None,
                  "tarball_sha256": os.environ.get("RS_SRC_SHA256")}
    return host, source


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_route_artifacts(record, names, *, supplied=None, snapshot_dir=None):
    """Return run.json after checking the named files against their recorded
    hashes and any independently supplied hashes. Hash each file once.

    If snapshot_dir is a private scratch directory, copy and validate the
    artifacts there so the caller can consume the same verified bytes.
    """
    run_json = os.path.join(record, "run.json")
    with open(run_json) as fh:
        route = json.load(fh)
    pins = route.get("artifact_sha256", {})
    for name in names:
        path = os.path.join(record, name)
        checked = path
        if snapshot_dir is not None:
            checked = os.path.join(snapshot_dir, name)
            copy_artifact(path, checked, gz=False)
        digest = sha256(checked)
        if supplied is not None and name in supplied and digest != supplied[name]:
            raise ValueError(f"sha256 of {path} is {digest}, not {supplied[name]}")
        if pins.get(name) != digest:
            raise ValueError(f"SHA-256 mismatch against {run_json}: {path}")
    return route


def copy_artifact(src_path, dest_path, gz):
    """Copy the artifact, using deterministic gzip compression when requested."""
    with open(src_path, "rb") as src, open(dest_path, "wb") as dst:
        if gz:
            # filename="": GzipFile would otherwise take the name from the
            # open file and embed it in the header.
            with gzip.GzipFile(filename="", fileobj=dst, mode="wb", mtime=0) as z:
                shutil.copyfileobj(src, z)
        else:
            shutil.copyfileobj(src, dst)


def parse_gnu_time(tv):
    """(wall seconds, peak RSS KiB) decoded from the text of `time -v`'s output;
    each is None when its label is not there. A literal 0 RSS is 0, not None."""
    def label(pattern):
        m = re.search(pattern, tv)
        return m.group(1) if m else None

    duration = r"([0-9]+(?::[0-9]{2}){1,2}(?:\.[0-9]+)?)(?=\s|$)"
    wall = label(r"Elapsed \(wall clock\) time \(h:mm:ss or m:ss\): " + duration)
    secs = None
    if wall:
        secs = sum(float(v) * 60 ** i for i, v in enumerate(reversed(wall.split(":"))))
    peak = label(r"Maximum resident set size \(kbytes\): ([0-9]+)(?=\s|$)")
    return secs, None if peak is None else int(peak)


def timing(out, time_file="time-v.txt"):
    """(wall seconds, peak RSS KiB, which source gave the peak) from OUT;
    each is None when it was not written."""
    # Absent when /usr/bin/time was killed before writing it: a run that did
    # not finish still gets a record, with null timings.
    try:
        tv = open(os.path.join(out, time_file)).read()
    except Exception:
        tv = ""
    secs, peak = parse_gnu_time(tv)
    peak = peak or 0
    try:
        sampled = int(open(os.path.join(out, "peak-rss.txt")).read().strip() or 0)
    except (OSError, ValueError):
        sampled = 0
    if sampled > peak:
        return secs, sampled, "process-tree VmHWM sampler (layout/flow/sample-peak-rss.py)"
    return secs, peak or None, "/usr/bin/time -v" if peak else None
