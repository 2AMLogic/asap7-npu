"""Time entry to selected lines of the pinned FinFET extractor (CPython 3.12)."""
import linecache
import sys
import time
from pathlib import Path
from sys import monitoring

from klayout_tools import extract_finfet, extract_netlist_cleanup
from klayout_tools.cli import main


def log_line(code, line):
    source = linecache.getline(code.co_filename, line).strip()
    if source.startswith((
        "_extract_devices(", "_extract_connected_netlist(", "netlist.combine_devices(",
        "netlist.make_top_level_pins(", "_promote_orphan_named_nets(",
        "_purge_preserving_named_nets(", "netlist.purge(", "for circuit_name,",
        "_extend_finfet_probes(",
    )):
        location = f"{Path(code.co_filename).name}:{line}"
        print(f"trace +{time.monotonic() - start:.3f}s {location} {source}", file=sys.stderr, flush=True)
    # Disable this event at this instruction, including in loops over nets.
    return monitoring.DISABLE


def trace():
    global start
    start = time.monotonic()
    tool = monitoring.PROFILER_ID
    monitoring.use_tool_id(tool, "lvs-timing")
    monitoring.register_callback(tool, monitoring.events.LINE, log_line)
    for fn in (extract_finfet._extract_with_parasitics,
               extract_netlist_cleanup._purge_preserving_named_nets):
        monitoring.set_local_events(tool, fn.__code__, monitoring.events.LINE)


if __name__ == "__main__":
    trace()
    sys.argv[0] = "klt"
    sys.exit(main())
