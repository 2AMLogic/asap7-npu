"""The one /proc parent-PID scan of supervise.py and sample-peak-rss.py. Linux only."""
import os


def children_by_parent():
    """Map each parent PID to its child PIDs, as /proc reads now.

    A process that disappears during the scan, or whose stat row is unreadable
    or malformed, is skipped. The name in parentheses is arbitrary bytes, so
    PPid is counted from the last closing parenthesis.
    """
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
    return children
