#!/usr/bin/env python3
"""sample-peak-rss.py ROOT_PID OUT [INTERVAL_S] -- record the peak RSS of a process tree.

    python3 -I sample-peak-rss.py $$ peak-rss.txt 5 &

Called by run.sh beside `/usr/bin/time -v`: that reports the maximum resident
set size of the timed process and the children it reaped, so when `timeout`
kills a run, the engine process still working -- the one whose memory matters
-- is left out (record 2026-12-07-asap7-n8: 1.2 GB reported against the 12.1 GB
its own log names). This sampler reads `VmHWM`, the kernel's per-process high
water mark, of every descendant of ROOT_PID every INTERVAL_S seconds and keeps
the largest, so a process sampled once before it is killed still counts. The
figure is the largest single process, which is what `/usr/bin/time -v` reports
too; it is not a sum over the tree.

OUT holds one integer, the largest `VmHWM` seen so far in KiB, rewritten after
every sample. Exits when ROOT_PID is gone, so it never outlives the run.
"""
import os
import sys
import time

root, out = int(sys.argv[1]), sys.argv[2]
interval = float(sys.argv[3]) if len(sys.argv) > 3 else 5.0
peak = 0


def descendants():
    children = {}
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        try:
            with open(f"/proc/{entry}/stat", "rb") as fh:
                ppid = int(fh.read().rsplit(b")", 1)[1].split()[1])
        except (OSError, IndexError, ValueError):
            continue
        children.setdefault(ppid, []).append(int(entry))
    todo, found = [root], []
    while todo:
        for pid in children.get(todo.pop(), []):
            if pid != os.getpid():
                found.append(pid)
                todo.append(pid)
    return found


def vmhwm(pid):
    try:
        with open(f"/proc/{pid}/status", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("VmHWM:"):
                    return int(line.split()[1])
    except OSError:
        pass
    return 0


while True:
    try:
        os.kill(root, 0)
    except OSError:
        break
    for pid in descendants():
        peak = max(peak, vmhwm(pid))
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(f"{peak}\n")
    time.sleep(interval)
