#!/usr/bin/env python3
"""write-record.py REPORT OUT RC START END LOAD_BEFORE LOAD_AFTER SYNTH_RECORD KLT_VERSION THREADS

Called by run.sh: copies the routed GDS, DEF and post-route netlist that the klt
report names into OUT, rewrites the report without host paths, and writes
OUT/run.json (outcome, wall time and peak memory, host and load). A run that
did not finish still gets run.json with the elapsed time and last peak memory
-- or with null timings, if /usr/bin/time was itself killed and never wrote
time-v.txt. The peak memory is the larger of `/usr/bin/time -v`'s figure and the
process-tree sample of peak-rss.txt (sample-peak-rss.py), because `/usr/bin/time`
never accounts a process the timeout killed; `peak_rss_source` names which.

KLT_VERSION is what run.sh's one `klt --version` probe captured
(runner-setup.sh, klt_version), the same text tool-versions.txt carries;
`klt_version` in run.json is its first line, null when it is empty.

Where the GDS is held depends on its size as klt wrote it (layout_custody.py,
the fleet rule on large generated files). At or below 5,000,000 bytes it is
stored gzip-compressed, as npu_top.gds.gz, as the DEF is (npu_top.def.gz):
KLayout reads a compressed stream by content, the compression is deterministic
(no mtime, no file name in the header), so two records of one stream hold
byte-identical files, and artifact_sha256 is the sha256 of the file in the
record. Above it the original bytes go to the fleet artifact store and the
record keeps npu_top.gds.manifest.json, npu_top.gds.verify.json and
npu_top.gds.summary.json; artifact_sha256 then names `npu_top.gds` with the
sha256 of the raw stream. `layout_custody` in run.json says which (`held` is
`git`, `store` or `none`) with the raw size and sha256. The artifact verbs run
through KLT_ARTIFACT (run.sh passes its klt unless one is set).

`outcome` is `finished` only when klt exited 0 with `status: ok` and all three
artifacts (GDS, DEF, post-route netlist) are held: the DEF and netlist copied
into OUT, the GDS copied there or uploaded and verified from the store.
Anything else, including a report that names a file that is not on disk and an
upload or verification that failed (custody-failure.json has the diagnostics),
is `did_not_finish`. In the saved report.json each of the three paths names
the artifact in OUT (`npu_top.gds` for a stored stream, which its manifest
resolves), so a path there means the record holds the artifact.
"""
import json
import os
import sys

# `python3 -I` leaves the script's directory off sys.path.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from layout_custody import GDS_GZ, hold, pdk_pins  # noqa: E402
from record_common import copy_artifact, host_and_source, sha256, timing, version_line  # noqa: E402

report_p, out, rc, start, end, load_before, load_after, rec_in, klt_version, threads = sys.argv[1:11]
try:
    rep = json.load(open(report_p))
except Exception:
    rep = {}

secs, peak, peak_source = timing(out)


def as_path(v):
    return v.get("path") if isinstance(v, dict) else v


ARTIFACTS = (("gds_path", GDS_GZ, True), ("def_path", "npu_top.def.gz", True),
             ("verilog_path", "npu_top_postroute.v", False))
host, source = host_and_source(load_before, load_after)
ran_ok = rc == "0" and rep.get("status") == "ok"
copied = {}
custody = None
for key, name, gz in ARTIFACTS:
    p = as_path(rep.get(key))
    if p and os.path.isfile(p) and key == "gds_path":
        # Held in Git or in the store by its size as produced (layout_custody.py).
        name, digest, custody = hold(p, out, {
            "design_revision": {"synth_record": rec_in, **(source or {})},
            "pins": {"tools": {"klt": version_line(klt_version), "openroad": rep.get("engine_version")},
                     "pdk": pdk_pins(os.environ.get("PDK_ROOT"))},
            "command": {"runner": f"layout/flow/run.sh {rec_in}", "request": "request.json",
                        "klt": "klt place-and-route request.json --pdk asap7 --pdk-root <PDK_ROOT> --format json"},
        }, finished=ran_ok)
        if name:
            copied[name] = digest
    elif p and os.path.isfile(p):
        dest = os.path.join(out, name)
        copy_artifact(p, dest, gz)
        copied[name] = sha256(dest)
    if key in rep:
        rep[key] = name if name in copied else None
status = "finished" if ran_ok and len(copied) == len(ARTIFACTS) else "did_not_finish"
json.dump(rep, open(os.path.join(out, "report.json"), "w"), indent=2, sort_keys=True)

meta = {
    "schema": "layout-pnr-record/1",
    "record_id": os.path.basename(out),
    "synth_record": rec_in,
    "outcome": status,
    "klt_exit_code": int(rc),
    "klt_version": version_line(klt_version),
    "openroad_version": rep.get("engine_version"),
    "openroad_threads": int(threads),
    "wall_seconds": secs,
    "peak_rss_kib": peak,
    "peak_rss_source": peak_source,
    "started_utc": start,
    "ended_utc": end,
    "host": host,
    "artifact_sha256": copied,
    # How the GDS is held, with its size and sha256 as klt wrote it; null when klt wrote none.
    "layout_custody": custody,
    "predicted": True,
}
if source is not None:
    meta["source"] = source
json.dump(meta, open(os.path.join(out, "run.json"), "w"), indent=2)
if custody and custody["held"] == "none":
    print(f"write-record: the GDS is not held: {custody['reason']}", file=sys.stderr)
print(json.dumps({k: meta[k] for k in ("outcome", "wall_seconds", "peak_rss_kib")}))
