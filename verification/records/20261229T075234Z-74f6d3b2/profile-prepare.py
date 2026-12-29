"""Replay klt's prepare_sdf_annotation step by step with per-step timing.

Read-only on the real run directory: replays from the request's SDF into
its own output directory, times each pipeline step named in
prepare_sdf_annotation and dumps the Python stack every 60 s so a stall is
attributable to one step.
"""
import faulthandler
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, sys.argv[1])  # site-packages dir of the pinned klt
from klayout_tools import functional_verification_sdf_pipeline as P  # noqa: E402

run = Path(sys.argv[2])
out = Path(sys.argv[3])
out.mkdir(parents=True, exist_ok=True)
req = json.loads((run / "request.json").read_text())
sources = [s for s in req["sources"] if s.endswith(".v")]
sdf = {"file": req["options"]["sdf"]["file"], "corner": "max", "entries": "all"}

faulthandler.dump_traceback_later(60, repeat=True, file=sys.stderr)

STEPS = [
    "_capture_sdf", "_reject_unannotatable_sdf", "_parse_toplevel_ports",
    "_sdf_scope_and_ports", "_parse_toplevel_parameters",
    "_apply_sdf_escaped_divider_rename", "_apply_sdf_header_normalization",
    "_drop_sdf_ifnone_edge_modpath_iopaths", "_drop_sdf_bit_selected_bus_iopaths",
    "_carry_cond_paths", "_apply_sdf_iopath_syntax_drops",
    "_apply_sdf_alias_port_drop",
    "_drop_sdf_zero_delay_physical_only_interconnects",
    "_apply_sdf_bus_port_source_drop", "_apply_sdf_internal_bus_net_drop",
    "_write_annotation_shim", "_sdf_extend_sources",
]
for name in STEPS:
    if not hasattr(P, name):
        print(f"NOATTR {name}", file=sys.stderr)
        continue
    fn = getattr(P, name)

    def timed(*a, _fn=fn, _name=name, **k):
        t = time.perf_counter()
        try:
            return _fn(*a, **k)
        finally:
            print(f"STEP {_name}: {time.perf_counter() - t:.2f}s", file=sys.stderr, flush=True)

    setattr(P, name, timed)

t0 = time.perf_counter()
try:
    P.prepare_sdf_annotation(
        sdf,
        engine_version="13.0",
        sources=sources,
        hdl_toplevel="npu_top",
        verilog_tb={"module": "test_bitexact"},
        parameters={},
        user_build_args=[],
        output_dir=str(out),
        pre_dropped_counts={},
        pre_dropped_arcs={},
    )
    print("PREPARE OK", file=sys.stderr)
except Exception as e:  # noqa: BLE001
    print(f"PREPARE FAILED: {type(e).__name__}: {str(e)[:2000]}", file=sys.stderr)
print(f"TOTAL {time.perf_counter() - t0:.2f}s", file=sys.stderr)
