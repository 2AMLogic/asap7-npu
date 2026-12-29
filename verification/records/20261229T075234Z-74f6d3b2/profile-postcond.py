"""Replay klt's post-COND-drop SDF steps with per-step timing.

Starts from the real run's klt_sdf_cond_wrapper.sdf (the output of
_carry_cond_paths) and its retyped sources, into its own output directory,
so the step after the COND drop that stalls is attributable. Dumps the
Python stack every 60 s.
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
klt = run / ".klt" / "functional-verification"
req = json.loads((run / "request.json").read_text())
sources = [s for s in req["sources"] if s.endswith(".v")]
netlist = [s for s in sources if s.endswith("npu_top_postroute.v")][0]
idx = sources.index(netlist)
sources[idx] = str(klt / "klt_sdf_cond_wrapper_sources" / "0" / "npu_top_postroute.v")
sources.append(str(klt / "klt_sdf_cond_wrappers.v"))

faulthandler.dump_traceback_later(60, repeat=True, file=sys.stderr)

STEPS = [
    "_apply_sdf_iopath_syntax_drops",
    "_apply_sdf_alias_port_drop",
    "_drop_sdf_zero_delay_physical_only_interconnects",
    "_apply_sdf_bus_port_source_drop", "_apply_sdf_internal_bus_net_drop",
    "_write_annotation_shim",
]
for name in STEPS:
    fn = getattr(P, name)

    def timed(*a, _fn=fn, _name=name, **k):
        t = time.perf_counter()
        try:
            return _fn(*a, **k)
        finally:
            print(f"STEP {_name}: {time.perf_counter() - t:.2f}s", file=sys.stderr, flush=True)

    setattr(P, name, timed)

counts, arcs = {}, {}
ports = P._parse_toplevel_ports(sources, "npu_top")
_, sdf_ports = P._sdf_scope_and_ports(sources, "npu_top", None, ports)
print(f"PORTS {len(sdf_ports)}", file=sys.stderr)
path = str(klt / "klt_sdf_cond_wrapper.sdf")
t0 = time.perf_counter()
try:
    path = P._apply_sdf_iopath_syntax_drops(path, str(out), counts, arcs)
    path, sources, concat = P._apply_sdf_alias_port_drop(path, str(out), sources, "npu_top", counts)
    path = P._write_sdf_drop_step(
        P._drop_sdf_zero_delay_physical_only_interconnects(
            path, P._bus_input_port_names(sdf_ports), P._collect_sdf_physical_only_instances(sources, "npu_top")
        ),
        path, str(out), "klt_sdf_physical_only_dropped.sdf", P.SDF_PHYSICAL_ONLY_DROPPED_CLASS, counts,
    )
    path = P._apply_sdf_bus_port_source_drop(path, str(out), sdf_ports, counts)
    path = P._apply_sdf_internal_bus_net_drop(path, str(out), sources, "npu_top", counts)
    print("POST-COND STEPS OK", file=sys.stderr)
except Exception as e:  # noqa: BLE001
    print(f"POST-COND FAILED: {type(e).__name__}: {str(e)[:2000]}", file=sys.stderr)
print(f"TOTAL {time.perf_counter() - t0:.2f}s", file=sys.stderr)
print(f"COUNTS {json.dumps(counts)}", file=sys.stderr)
