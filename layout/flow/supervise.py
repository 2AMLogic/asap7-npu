#!/usr/bin/env python3
"""supervise.py [--elapsed OUT] -- COMMAND... -- run a command and leave none of it behind.

HUP, INT or TERM kills the whole process tree, not only the direct child: the
batch harness signals the runner and its immediate children, so a signal that
ends GNU time would otherwise leave klt and the engine running after the record
is published. The supervisor is a child subreaper, so orphaned descendants stay
its own to kill and reap, whatever process group they moved to. It returns only
once every descendant is gone. OUT gets the elapsed wall seconds up to then.

Exits with the command's status (128 + N for signal N), or 128 + N when its own
signal N stopped a command that was still running. Linux only.
"""
import argparse
import ctypes
import os
import signal
import subprocess
import sys
import time

PR_SET_CHILD_SUBREAPER = 36


def descendants():
    """PIDs below this process, parents before their children."""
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
    found = list(children.get(os.getpid(), []))
    for pid in found:  # grows while walked: breadth first
        found.extend(children.get(pid, []))
    return found


def kill_tree(child):
    """SIGKILL every descendant and reap until none is left."""
    while True:
        for pid in descendants():
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        try:
            child.wait(timeout=0.01)
            while os.waitpid(-1, os.WNOHANG)[0]:
                pass
        except subprocess.TimeoutExpired:
            continue
        except ChildProcessError:
            return
        time.sleep(0.01)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--elapsed")
    p.add_argument("command", nargs="+")
    a = p.parse_args()
    if ctypes.CDLL(None, use_errno=True).prctl(PR_SET_CHILD_SUBREAPER, 1, 0, 0, 0):
        sys.exit(f"supervise: cannot become a subreaper: {os.strerror(ctypes.get_errno())}")
    stopped = []
    for signum in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, lambda number, _: stopped.append(number))

    started = time.monotonic()
    child = subprocess.Popen(a.command)
    while not stopped and child.poll() is None:
        time.sleep(0.05)
    status = child.poll()
    kill_tree(child)
    if a.elapsed:
        with open(a.elapsed, "w", encoding="utf-8") as fh:
            fh.write(f"{time.monotonic() - started:.2f}\n")
    if status is None:
        return 128 + stopped[0]
    return status if status >= 0 else 128 - status


if __name__ == "__main__":
    sys.exit(main())
