#!/usr/bin/env python3
"""write-merge-record.py WORK OUT RC START END LOAD_BEFORE LOAD_AFTER DEF_RECORD DEF_GZ_SHA256 NETLIST_SHA256 KLT_VERSION TIMEOUT_S

Called by merge-def.sh: writes OUT/report.json (klt's report with the artifact
paths rewritten), OUT/stack-samples.txt and OUT/run.json from the scratch
directory WORK. A run that did not finish still gets run.json and the samples.
KLT_VERSION is what the runner's one `klt --version` probe captured
(runner-setup.sh, klt_version), the same text tool-versions.txt carries;
`klt_version` in run.json is its first line, null when it is empty.

`outcome` is `finished` only when klt exited 0 with `status: ok` and the
nonempty merged GDS it wrote is held; anything else is `did_not_finish` and
claims no GDS. Where it is held depends on its size as klt wrote it
(layout_custody.py, the fleet rule on large generated files): at or below
5,000,000 bytes it is copied into OUT gzip-compressed (npu_top.gds.gz); above
it the original bytes go to the fleet artifact store and OUT keeps
npu_top.gds.manifest.json, npu_top.gds.verify.json and
npu_top.gds.summary.json, with `npu_top.gds` and the raw sha256 in
artifact_sha256. `layout_custody` in run.json says which. An upload or a store
verification that fails leaves custody-failure.json and no finished record.
The artifact verbs run through KLT_ARTIFACT (merge-def.sh passes its klt
unless one is set).

The record names its routed input: `def_record`, `def_sha256` (the committed
`npu_top.def.gz` as checked against the argument and the route, and the unpacked DEF),
`post_route_netlist` (the `npu_top_postroute.v` of that record, beside the DEF)
and `source_request_sha256` (that record's `request.json`). `request_overrides`
lists the effective values of fields changed for this replay. The record's
own `request.json` is the staged copy used by klt.

`samples` in run.json summarizes the stack samples (stack-sampler/): for each
sample the chain of klayout_tools functions of the main thread, outermost
first, run-length encoded over time. It says where the samples were, not why.
The sampler is off unless KLT_STACK_INTERVAL_S is a positive number of
seconds: `enabled` is false and the count 0.
"""
import json
import os
import re
import sys
from pathlib import Path

# `python3 -I` leaves the script's directory off sys.path.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from layout_custody import hold, pdk_pins  # noqa: E402
from record_common import host_and_source, sha256, timing, version_line  # noqa: E402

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
            "enabled": interval > 0,
            "interval_s": interval, "count": len(samples), "runs": runs}


def main():
    (work, out, rc, start, end, load_before, load_after, def_rec,
     def_gz_sha, netlist_sha, klt_version, timeout_s) = sys.argv[1:]
    try:
        rep = json.load(open(os.path.join(work, "report.json")))
    except Exception:
        rep = {}
    secs, peak, peak_source = timing(out)

    host, source = host_and_source(load_before, load_after)
    copied = {}
    gds_bytes = 0
    custody = None
    # The report's gds_path is rewritten under portable_paths (a {path, scope}
    # object, or a null path), so take the file from the fresh scratch directory.
    merged = list(Path(work).rglob("*_from_def.gds"))
    if rc == "0" and rep.get("status") == "ok" and len(merged) == 1 and merged[0].stat().st_size > 0:
        gds_bytes = merged[0].stat().st_size
        # Held in Git or in the store by its size as produced (layout_custody.py).
        name, digest, custody = hold(str(merged[0]), out, {
            "design_revision": {"def_record": def_rec, "def_gz_sha256": def_gz_sha,
                                "post_route_netlist_sha256": netlist_sha, **(source or {})},
            "pins": {"tools": {"klt": version_line(klt_version), "klt_commit": os.environ.get("KLT_COMMIT") or None},
                     "pdk": pdk_pins(os.environ.get("PDK_ROOT"))},
            "command": {"runner": f"layout/flow/merge-def.sh {def_rec} {def_gz_sha}", "request": "request.json",
                        "klt": "klt place-and-route request.json --from-def npu_top.def --pdk asap7 "
                               "--pdk-root <PDK_ROOT> --format json"},
        })
        if name:
            copied[name] = digest
    if "gds_path" in rep:
        rep["gds_path"] = next(iter(copied), None)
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
    interval = float(os.environ.get("KLT_STACK_INTERVAL_S", "0"))

    overrides = json.loads((Path(work) / "request-overrides.json").read_text())
    netlist = os.path.join("..", os.path.basename(def_rec), "npu_top_postroute.v")
    meta = {
        "schema": "layout-merge-record/1",
        "record_id": os.path.basename(out),
        "def_record": def_rec,
        "def_sha256": {"committed_npu_top.def.gz": def_gz_sha,
                       "unpacked_npu_top.def": sha256(os.path.join(work, "npu_top.def"))},
        "post_route_netlist": {"path": netlist, "sha256": netlist_sha},
        "source_request_sha256": sha256(os.path.join(def_rec, "request.json")),
        "request_overrides": overrides,
        "outcome": "finished" if copied else "did_not_finish",
        "klt_exit_code": int(rc),
        "klt_version": version_line(klt_version),
        # batch-route.sh exports the commit it verified the installed klt against.
        "klt_commit": os.environ.get("KLT_COMMIT") or None,
        "timeout_seconds": int(timeout_s),
        "wall_seconds": secs,
        "peak_rss_kib": peak,
        "peak_rss_source": peak_source,
        "started_utc": start,
        "ended_utc": end,
        "host": host,
        "samples": summarize(parse_samples(text), interval),
        "artifact_sha256": copied,
        # The merged GDS as klt wrote it, before the record compressed it; 0 when
        # klt wrote none (or an empty one) and the outcome is did_not_finish.
        "gds_raw_bytes": gds_bytes,
        # How that GDS is held (`held`: git, store or none); null when there was none to hold.
        "layout_custody": custody,
    }
    if source is not None:
        meta["source"] = source
    json.dump(meta, open(os.path.join(out, "run.json"), "w"), indent=2)
    if custody and custody["held"] == "none":
        print(f"write-merge-record: the GDS is not held: {custody['reason']}", file=sys.stderr)
    print(json.dumps({k: meta[k] for k in ("outcome", "wall_seconds", "peak_rss_kib")}))


if __name__ == "__main__":
    main()
