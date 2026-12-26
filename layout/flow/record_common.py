"""What write-record.py and write-merge-record.py both do: read the wall time
and peak memory of the timed command, and copy an artifact into a record.

The peak memory is the larger of `/usr/bin/time -v`'s figure (time-v.txt) and
the process-tree sample of peak-rss.txt (sample-peak-rss.py), because
`/usr/bin/time` never accounts a process the timeout killed.

The compression is deterministic (no mtime, no file name in the header), so two
records of one stream hold byte-identical files.
"""
import gzip
import hashlib
import os
import re
import shutil


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def copy_artifact(src_path, dest_path, gz):
    """Copy (gzip-compressed if `gz`) and return the sha256 of the copy."""
    with open(src_path, "rb") as src, open(dest_path, "wb") as dst:
        if gz:
            # filename="": GzipFile would otherwise take the name from the
            # open file and embed it in the header.
            with gzip.GzipFile(filename="", fileobj=dst, mode="wb", mtime=0) as z:
                shutil.copyfileobj(src, z)
        else:
            shutil.copyfileobj(src, dst)
    return sha256(dest_path)


def timing(out, time_file="time-v.txt"):
    """(wall seconds, peak RSS KiB, which source gave the peak) from OUT;
    each is None when it was not written."""
    # Absent when /usr/bin/time was killed before writing it: a run that did
    # not finish still gets a record, with null timings.
    try:
        tv = open(os.path.join(out, time_file)).read()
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
    try:
        sampled = int(open(os.path.join(out, "peak-rss.txt")).read().strip() or 0)
    except (OSError, ValueError):
        sampled = 0
    if sampled > peak:
        return secs, sampled, "process-tree VmHWM sampler (layout/flow/sample-peak-rss.py)"
    return secs, peak or None, "/usr/bin/time -v" if peak else None
