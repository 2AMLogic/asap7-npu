#!/usr/bin/env python3
"""Regression tests for run.sh's step 5 and layout/flow/write-record.py.

    python3 -I layout/flow/tests/test-write-record.py

Plain asserts, standard library only. Run by .github/workflows/flow-tests.yml.

What is pinned: a run in which `/usr/bin/time` itself never wrote time-v.txt --
it was killed outright rather than its child timing out -- still produces a
record. Two sites had to tolerate the missing file, and only the second is
obvious:

1. run.sh's step-5 `cp` named time-v.txt in its argument list, so under
   `set -euo pipefail` the cp failed and aborted the run one line BEFORE
   write-record.py was reached. Guarding the Python read alone was inert. Worse,
   `mkdir -p "${OUT}"` had already run, so the aborted run left a half-written
   record directory that run.sh's append-only guard then refuses to overwrite --
   the did-not-finish outcome was both unrecorded and un-retryable at the same
   RECORD_DATE.
2. write-record.py read OUT/time-v.txt unguarded and raised.

Also pinned, because a record must not claim more than it holds:

3. `outcome: finished` needs klt's exit 0, `status: ok` and all three artifacts
   (GDS, DEF, post-route netlist) copied into the record. The outcome used to be
   decided before the copy loop, which silently skipped an absent file, so a
   record could say `finished` with an empty hash map.
4. In the saved report.json the three paths name the copies in the record
   directory (`npu_top.gds.gz`, ...), not the basenames of klt's own files,
   which resolved nowhere once the record was moved.
5. Step 5 keeps the OpenROAD transcripts and the per-stage commit/metrics
   records klt writes beside the request, when they exist.
6. The GDS and the DEF are stored gzip-compressed (the n8 stream is over
   GitHub's 100 MB per-file limit raw), the copy decompresses to klt's file,
   and the compression is deterministic: a rerun that reproduces the stream
   must reproduce the committed file byte for byte, which is what the
   attestation's regeneration claim compares.

7. Where the GDS is held depends on its size as klt wrote it (issue #212, the
   fleet rule on large generated files): a highly compressible stream of
   exactly 5,000,000 bytes is the record's gzip file, and one byte more goes
   to the artifact store whole, leaving a manifest entry (`name` is the path
   the stream would have had in the tree, raw `sha256`, `media_type`), the
   store verification and a summary, one manifest per revision. A refused
   upload or a failed verification leaves custody-failure.json and a
   `did_not_finish` record; the stream of a run that failed is not uploaded.
   tests/stub_artifact_klt.py stands in for the `klt artifact` verbs.

The step-5 `cp` block is extracted from run.sh itself and executed, so this test
cannot pass against a run.sh that reintroduces the unguarded copy. The block
also holds run.sh's one klt version probe (runner-setup.sh's klt_version,
tests/test-runner-setup.py); here it is a stand-in that sets KLT_VERSION, and
the writer is given the same text run.sh hands it.

No tool, PDK or batch-fleet job is involved: the klt report and the
`/usr/bin/time -v` output are text fixtures. ASAP7 is a predictive PDK and this
block is never fabricated.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
FLOW = os.path.dirname(HERE)
RUN_SH = os.path.join(FLOW, "run.sh")
WRITE_RECORD = os.path.join(FLOW, "write-record.py")
KLT_VERSION = "stub-klt 0.0.0"

TIME_V = (
    "\tCommand being timed: \"klt place-and-route\"\n"
    "\tElapsed (wall clock) time (h:mm:ss or m:ss): 1:23.45\n"
    "\tMaximum resident set size (kbytes): 123456\n"
)

failures = []


def check(name, cond, detail=""):
    print(f"{'ok  ' if cond else 'FAIL'} {name}" + (f" -- {detail}" if detail else ""))
    if not cond:
        failures.append(name)


def step5_copy_block():
    """run.sh's step-5 copy commands, lifted from the script itself.

    Everything between the `# 5. record` marker and the write-record.py
    invocation: the mkdir and the cp commands, which are what must tolerate a
    missing time-v.txt.
    """
    src = open(RUN_SH, encoding="utf-8").read()
    m = re.search(r"^# 5\. record\n(.*?)^python3 -I \"\$\{HERE\}/write-record\.py\"",
                  src, re.M | re.S)
    assert m, "run.sh no longer has a `# 5. record` block ending at write-record.py"
    block = m.group(1)
    assert "cp " in block, "run.sh step 5 no longer copies anything"
    return block


def run_step5(work, out, block):
    return subprocess.run(["bash", "-c", f"set -euo pipefail\nklt_version() {{ KLT_VERSION='{KLT_VERSION}'; }}\n" + block],
                          env={**os.environ, "WORK": work, "OUT": out},
                          capture_output=True, text=True, timeout=120)


def write_record(report, out, rc):
    return subprocess.run(
        [sys.executable, "-I", WRITE_RECORD, report, out, rc,
         "2026-11-14T00:00:00Z", "2026-11-14T00:30:00Z",
         "1.00 2.00 3.00", "4.00 5.00 6.00",
         "rtl/synth/records/2026-10-27-asap7-n8", KLT_VERSION, "2"],
        capture_output=True, text=True, timeout=120)


def make_work(d, with_time_v, sampled_peak=None):
    """A scratch WORK directory as run.sh leaves it before step 5."""
    work = os.path.join(d, "work")
    os.makedirs(work)
    for name in ("request.json", "renames.json", "tie.ys", "npu_top_pnr.v", "klt.stderr"):
        with open(os.path.join(work, name), "w", encoding="utf-8") as fh:
            fh.write("{}\n" if name.endswith(".json") else "")
    if with_time_v:
        with open(os.path.join(work, "time-v.txt"), "w", encoding="utf-8") as fh:
            fh.write(TIME_V)
    if sampled_peak is not None:
        with open(os.path.join(work, "peak-rss.txt"), "w", encoding="utf-8") as fh:
            fh.write(f"{sampled_peak}\n")
    return work


block = step5_copy_block()
check("run.sh step 5 no longer copies time-v.txt unconditionally",
      not re.search(r'cp "\$\{WORK\}/request\.json".*time-v\.txt', block),
      block.strip().splitlines()[1] if len(block.strip().splitlines()) > 1 else "")

# --- /usr/bin/time was killed before writing time-v.txt ---
with tempfile.TemporaryDirectory() as d:
    work = make_work(d, with_time_v=False)
    out = os.path.join(d, "records", "2026-11-14-asap7-n8")
    p = run_step5(work, out, block)
    check("step 5 copies survive a missing time-v.txt", p.returncode == 0,
          f"rc={p.returncode} {p.stderr.strip()}")
    # klt was SIGKILLed, so it wrote no report either
    p = write_record(os.path.join(work, "report.json"), out, "137")
    check("write-record.py survives a missing time-v.txt", p.returncode == 0,
          f"rc={p.returncode} {p.stderr.strip()}")
    rj = os.path.join(out, "run.json")
    check("run.json was written", os.path.isfile(rj))
    if os.path.isfile(rj):
        rec = json.load(open(rj))
        check("outcome is did_not_finish", rec["outcome"] == "did_not_finish", rec["outcome"])
        check("wall_seconds is null", rec["wall_seconds"] is None, repr(rec["wall_seconds"]))
        check("peak_rss_kib is null", rec["peak_rss_kib"] is None, repr(rec["peak_rss_kib"]))
        check("klt_exit_code is recorded", rec["klt_exit_code"] == 137, repr(rec["klt_exit_code"]))
        check("the record is labelled predicted", rec.get("predicted") is True)
        check("with neither source the peak memory is null and unsourced",
              rec["peak_rss_kib"] is None and rec["peak_rss_source"] is None,
              f"{rec['peak_rss_kib']!r} {rec['peak_rss_source']!r}")
        check("no engine logs or stage records are invented when klt left none",
              not os.path.exists(os.path.join(out, "openroad-logs"))
              and not os.path.exists(os.path.join(out, "stages")))

# --- OpenROAD committed the route before the DEF-to-GDS merge timed out ---
with tempfile.TemporaryDirectory() as d:
    work = make_work(d, with_time_v=True)
    pnr = Path(work) / ".klt" / "place-and-route"
    (pnr / "openroad-logs/id-1").mkdir(parents=True)
    for rel in ("openroad-logs/id-1/stdout.log", "openroad-logs/id-1/invocation.json",
                "npu_top_route_metrics.json", "npu_top_route.odb"):
        (pnr / rel).write_text("{}\n")
    (pnr / "npu_top.def").write_text("DESIGN npu_top ;\nEND DESIGN\n")
    (pnr / "npu_top.v").write_text("module npu_top (); endmodule\n")
    stage_commit = {"artifacts": ["npu_top.def", "npu_top.v"]}
    (pnr / "npu_top_route.commit.json").write_text(json.dumps(stage_commit))
    # run.sh redirects klt's stdout here before starting the flow.
    report = Path(work) / "report.json"
    report.touch()
    out = Path(d) / "records" / "2026-11-14-asap7-n8"
    p = run_step5(work, out, block)
    check("step 5 runs with engine logs present", p.returncode == 0, f"rc={p.returncode} {p.stderr.strip()}")
    for rel in ("openroad-logs/id-1/stdout.log", "openroad-logs/id-1/invocation.json",
                "stages/npu_top_route_metrics.json"):
        check(f"step 5 keeps {rel}", (out / rel).is_file())
    check("the archived stage commit lists both routed files",
          json.loads((out / "stages/npu_top_route.commit.json").read_text()) == stage_commit)
    check("step 5 does not keep the stage ODB", not (out / "stages/npu_top_route.odb").exists())
    p = write_record(report, out, "124")
    check("write-record.py handles the post-route timeout", p.returncode == 0, p.stderr)
    rec = json.loads((out / "run.json").read_text())
    check("the timeout leaves an unfinished record",
          rec["outcome"] == "did_not_finish" and rec["klt_exit_code"] == 124)
    check("the saved report has no artifact paths", json.loads((out / "report.json").read_text()) == {})
    deliverables = {"npu_top.def", "npu_top.v", "npu_top.def.gz", "npu_top_postroute.v", "npu_top.gds.gz"}
    check("the archive has no routed deliverables",
          rec["artifact_sha256"] == {} and not any(path.name in deliverables for path in out.rglob("*")))

# --- the killed engine's memory: the sample outruns /usr/bin/time's figure ---
with tempfile.TemporaryDirectory() as d:
    work = make_work(d, with_time_v=True, sampled_peak=12130950)
    out = os.path.join(d, "records", "2026-11-14-asap7-n8")
    p = run_step5(work, out, block)
    check("step 5 copies peak-rss.txt when it exists", p.returncode == 0
          and os.path.isfile(os.path.join(out, "peak-rss.txt")), f"rc={p.returncode} {p.stderr.strip()}")
    p = write_record(os.path.join(work, "report.json"), out, "124")
    check("write-record.py exits 0 with a sampled peak", p.returncode == 0,
          f"rc={p.returncode} {p.stderr.strip()}")
    rec = json.load(open(os.path.join(out, "run.json")))
    check("the larger sampled peak is recorded over /usr/bin/time's",
          rec["peak_rss_kib"] == 12130950, repr(rec["peak_rss_kib"]))
    check("peak_rss_source names the sampler", rec["peak_rss_source"].startswith("process-tree VmHWM sampler"),
          repr(rec["peak_rss_source"]))
    check("outcome is did_not_finish for the timed-out run", rec["outcome"] == "did_not_finish", rec["outcome"])

# --- a sample smaller than /usr/bin/time's figure does not lower it ---
with tempfile.TemporaryDirectory() as d:
    work = make_work(d, with_time_v=True, sampled_peak=4096)
    out = os.path.join(d, "records", "2026-11-14-asap7-n8")
    p = run_step5(work, out, block)
    p = write_record(os.path.join(work, "report.json"), out, "137")
    rec = json.load(open(os.path.join(out, "run.json")))
    check("the larger /usr/bin/time figure is kept", rec["peak_rss_kib"] == 123456, repr(rec["peak_rss_kib"]))
    check("peak_rss_source names /usr/bin/time", rec["peak_rss_source"] == "/usr/bin/time -v",
          repr(rec["peak_rss_source"]))

# --- the ordinary path: a successful tool result with all three artifacts on disk ---
GDS, DEF, V = b"GDS-bytes\x00\x01", b"DEF-bytes\n", b"module npu_top (); endmodule\n"


def make_artifacts(work):
    for name, data in (("routed.gds", GDS), ("routed.def", DEF), ("routed.v", V)):
        with open(os.path.join(work, name), "wb") as fh:
            fh.write(data)


def ok_report(work, portable):
    def path(key_name, file):
        p = os.path.join(work, file)
        return {"path": p, "scope": "repo"} if portable else p
    return {"status": "ok", "gds_path": path("gds_path", "routed.gds"),
            "def_path": path("def_path", "routed.def"), "verilog_path": path("verilog_path", "routed.v")}


def sha(data):
    import hashlib
    return hashlib.sha256(data).hexdigest()


def gunzip(data):
    import gzip
    import io
    with gzip.GzipFile(fileobj=io.BytesIO(data)) as z:
        return z.read()


COPIES = (("gds_path", "npu_top.gds.gz", GDS), ("def_path", "npu_top.def.gz", DEF),
          ("verilog_path", "npu_top_postroute.v", V))


for portable in (False, True):
    label = "portable {path,scope} paths" if portable else "plain string paths"
    with tempfile.TemporaryDirectory() as d:
        work = make_work(d, with_time_v=True)
        out = os.path.join(d, "records", "2026-11-14-asap7-n8")
        make_artifacts(work)
        p = run_step5(work, out, block)
        check(f"step 5 copies time-v.txt when it exists ({label})", p.returncode == 0,
              f"rc={p.returncode} {p.stderr.strip()}")
        check("time-v.txt reached the record", os.path.isfile(os.path.join(out, "time-v.txt")))
        with open(os.path.join(work, "report.json"), "w", encoding="utf-8") as fh:
            json.dump(ok_report(work, portable), fh)
        p = write_record(os.path.join(work, "report.json"), out, "0")
        check(f"write-record.py exits 0 on the ordinary path ({label})", p.returncode == 0,
              f"rc={p.returncode} {p.stderr.strip()}")
        rec = json.load(open(os.path.join(out, "run.json")))
        check("outcome is finished", rec["outcome"] == "finished", rec["outcome"])
        check("klt_version is the version the runner captured", rec["klt_version"] == KLT_VERSION,
              repr(rec["klt_version"]))
        check("wall_seconds parsed from time-v.txt", rec["wall_seconds"] == 83.45,
              repr(rec["wall_seconds"]))
        check("peak_rss_kib parsed from time-v.txt", rec["peak_rss_kib"] == 123456,
              repr(rec["peak_rss_kib"]))
        check("peak_rss_source names /usr/bin/time when no sample is larger",
              rec["peak_rss_source"] == "/usr/bin/time -v", repr(rec["peak_rss_source"]))
        check("all three artifacts are hashed",
              list(rec["artifact_sha256"]) == [name for _, name, _ in COPIES]
              and rec["artifact_sha256"]["npu_top_postroute.v"] == sha(V),
              rec["artifact_sha256"])
        saved = json.load(open(os.path.join(out, "report.json")))
        for key, name, raw in COPIES:
            check(f"saved report {key} names the copy in the record ({label})", saved[key] == name,
                  repr(saved[key]))
            resolved = os.path.join(out, saved[key]) if isinstance(saved[key], str) else None
            check(f"saved report {key} resolves in the record directory ({label})",
                  bool(resolved) and os.path.isfile(resolved), repr(saved[key]))
            stored = open(resolved, "rb").read() if resolved and os.path.isfile(resolved) else None
            digest = sha(stored) if stored is not None else None
            check(f"saved report {key} digests to its hash-map entry ({label})",
                  digest == rec["artifact_sha256"].get(name), f"{digest} vs {rec['artifact_sha256'].get(name)}")
            if name.endswith(".gz"):
                check(f"the copy {name} holds klt's file ({label})",
                      stored is not None and gunzip(stored) == raw)
                check(f"the gzip header of {name} has no mtime and no file name ({label})",
                      stored is not None and stored[:2] == b"\x1f\x8b" and not stored[3] & 0x08
                      and stored[4:8] == b"\0\0\0\0")
            else:
                check(f"the copy {name} is klt's file, stored as written ({label})", stored == raw)
        check("a shared-worker run says so in its host note",
              rec["host"]["note"].startswith("shared dispatch host"), rec["host"]["note"])
        check("a shared-worker run carries no batch source", "source" not in rec)
        # a rerun of the same stream, written into a second record
        out2 = os.path.join(d, "records", "2026-11-15-asap7-n8")
        os.makedirs(out2)
        shutil.copy(os.path.join(work, "time-v.txt"), out2)
        p = write_record(os.path.join(work, "report.json"), out2, "0")
        check(f"a second record of one stream holds byte-identical files ({label})",
              p.returncode == 0 and all(open(os.path.join(out2, name), "rb").read()
                                        == open(os.path.join(out, name), "rb").read()
                                        for _, name, _ in COPIES),
              f"rc={p.returncode} {p.stderr.strip()}")

# --- a successful tool result whose artifacts are not all on disk is not a finished run ---
with tempfile.TemporaryDirectory() as d:
    work = make_work(d, with_time_v=True)
    out = os.path.join(d, "records", "2026-11-14-asap7-n8")
    with open(os.path.join(work, "routed.def"), "wb") as fh:
        fh.write(DEF)
    with open(os.path.join(work, "report.json"), "w", encoding="utf-8") as fh:
        json.dump(ok_report(work, portable=False), fh)
    p = run_step5(work, out, block)
    check("step 5 runs with only the DEF on disk", p.returncode == 0, f"rc={p.returncode} {p.stderr.strip()}")
    p = write_record(os.path.join(work, "report.json"), out, "0")
    check("write-record.py exits 0 when only the DEF exists", p.returncode == 0,
          f"rc={p.returncode} {p.stderr.strip()}")
    rec = json.load(open(os.path.join(out, "run.json")))
    check("outcome is did_not_finish without the GDS and the netlist",
          rec["outcome"] == "did_not_finish", rec["outcome"])
    check("the record keeps the tool's exit code", rec["klt_exit_code"] == 0, repr(rec["klt_exit_code"]))
    check("only the recovered DEF is hashed",
          list(rec["artifact_sha256"]) == ["npu_top.def.gz"]
          and rec["artifact_sha256"]["npu_top.def.gz"] == sha(open(os.path.join(out, "npu_top.def.gz"), "rb").read()),
          rec["artifact_sha256"])
    check("the recovered DEF decompresses to klt's file",
          gunzip(open(os.path.join(out, "npu_top.def.gz"), "rb").read()) == DEF)
    saved = json.load(open(os.path.join(out, "report.json")))
    check("the saved report keeps the copied DEF", saved["def_path"] == "npu_top.def.gz", repr(saved["def_path"]))
    check("the saved report nulls the two paths that name no file",
          saved["gds_path"] is None and saved["verilog_path"] is None,
          f"{saved['gds_path']!r} {saved['verilog_path']!r}")
    check("nothing was copied under the absent names",
          not os.path.exists(os.path.join(out, "npu_top.gds.gz"))
          and not os.path.exists(os.path.join(out, "npu_top_postroute.v")))

# --- a batch-fleet job names its source and its dedicated instance ---
with tempfile.TemporaryDirectory() as d:
    work = make_work(d, with_time_v=True)
    out = os.path.join(d, "records", "2026-11-14-asap7-n8")
    make_artifacts(work)
    with open(os.path.join(work, "report.json"), "w", encoding="utf-8") as fh:
        json.dump(ok_report(work, portable=True), fh)
    env = {**os.environ, "RS_SYNTHETIC_HEAD": "1", "RS_COMMIT": "0123abcd",
           "RS_SRC_SHA256": "f" * 64}
    p = run_step5(work, out, block)
    check("step 5 runs for a batch job's scratch", p.returncode == 0, f"rc={p.returncode} {p.stderr.strip()}")
    p = subprocess.run(
        [sys.executable, "-I", WRITE_RECORD, os.path.join(work, "report.json"), out, "0",
         "2026-11-14T00:00:00Z", "2026-11-14T00:30:00Z", "1.00 2.00 3.00", "4.00 5.00 6.00",
         "rtl/synth/records/2026-10-27-asap7-n8", KLT_VERSION, "16"],
        env=env, capture_output=True, text=True, timeout=120)
    check("write-record.py exits 0 on a batch job", p.returncode == 0, f"rc={p.returncode} {p.stderr.strip()}")
    rec = json.load(open(os.path.join(out, "run.json")))
    check("a batch job says so in its host note", rec["host"]["note"].startswith("batch fleet"),
          rec["host"]["note"])
    check("a batch job records its source commit and tarball hash",
          rec["source"] == {"commit": "0123abcd", "tarball_sha256": "f" * 64}, rec.get("source"))

# --- the GDS is held by its size as produced (layout_custody.py) ---
LIMIT = 5_000_000
STUB_ARTIFACT = os.path.join(HERE, "stub_artifact_klt.py")


def held(size, dates=("2026-11-14",), rc="0", fault=None):
    """Records written from a repository root for a route whose GDS has SIZE
    bytes: [(run.json, saved report, record directory listing, files)], and
    the bytes the stand-in store received by sha256."""
    gds = b"\x00\x06\x00\x02" + bytes(size - 4)
    with tempfile.TemporaryDirectory() as d:
        work = make_work(d, with_time_v=True)
        make_artifacts(work)
        with open(os.path.join(work, "routed.gds"), "wb") as fh:
            fh.write(gds)
        with open(os.path.join(work, "report.json"), "w", encoding="utf-8") as fh:
            json.dump(ok_report(work, portable=True), fh)
        env = {**os.environ, "KLT_ARTIFACT": STUB_ARTIFACT, "STUB_STORE": os.path.join(d, "store"),
               "RS_SYNTHETIC_HEAD": "1", "RS_COMMIT": "0123abcd", "RS_SRC_SHA256": "f" * 64}
        env.pop("STUB_STORE_FAULT", None)
        if fault:
            env["STUB_STORE_FAULT"] = fault
        records = []
        for date in dates:
            out = os.path.join("layout", "records", f"{date}-asap7-n8")  # relative, as run.sh names it
            os.makedirs(os.path.join(d, out))
            p = subprocess.run(
                [sys.executable, "-I", WRITE_RECORD, os.path.join(work, "report.json"), out, rc,
                 "2026-11-14T00:00:00Z", "2026-11-14T00:30:00Z", "1.00 2.00 3.00", "4.00 5.00 6.00",
                 "rtl/synth/records/2026-10-27-asap7-n8", KLT_VERSION, "2"],
                cwd=d, env=env, capture_output=True, text=True, timeout=120)
            check(f"write-record.py exits 0 for a {size}-byte GDS ({fault or 'store answers'}, klt exit {rc})",
                  p.returncode == 0, f"rc={p.returncode} {p.stderr.strip()}")
            full = Path(d, out)
            records.append((json.loads((full / "run.json").read_text()), json.loads((full / "report.json").read_text()),
                            sorted(f.name for f in full.iterdir()),
                            {f.name: f.read_bytes() for f in full.iterdir() if f.is_file()}, p.stderr))
        store = Path(d, "store")
        stored = {f.name: f.read_bytes() for f in store.iterdir() if f.name != "calls.jsonl"} if store.is_dir() else None
        return gds, records, stored


gds, [(rec, saved, names, files, _)], stored = held(LIMIT)
check("a 5,000,000-byte GDS stays in Git, compressed",
      rec["outcome"] == "finished" and list(rec["artifact_sha256"]) == [name for _, name, _ in COPIES]
      and gunzip(files["npu_top.gds.gz"]) == gds and saved["gds_path"] == "npu_top.gds.gz", rec)
check("its run.json records the size and sha256 as produced",
      rec["layout_custody"] == {"held": "git", "file": "npu_top.gds.gz", "limit_bytes": LIMIT,
                                "raw_bytes": LIMIT, "raw_sha256": sha(gds)}, rec["layout_custody"])
check("the store is not called at the limit", stored is None, repr(stored and list(stored)))

gds, revisions, stored = held(LIMIT + 1, dates=("2026-11-14", "2026-11-15"))
check("the over-limit fixture is one compression would hide", len(__import__("gzip").compress(gds)) < 10_000)
check("the store received the original bytes, once per stream", stored == {sha(gds): gds},
      repr(stored and {k: len(v) for k, v in stored.items()}))
for date, (rec, saved, names, files, _) in zip(("2026-11-14", "2026-11-15"), revisions):
    logical = f"layout/records/{date}-asap7-n8/npu_top.gds"
    check(f"a 5,000,001-byte GDS finishes with the stream in the store ({date})",
          rec["outcome"] == "finished" and rec["artifact_sha256"]["npu_top.gds"] == sha(gds)
          and list(rec["artifact_sha256"]) == ["npu_top.gds", "npu_top.def.gz", "npu_top_postroute.v"],
          rec["artifact_sha256"])
    check(f"no copy of the over-limit stream enters the record, compressed or not ({date})",
          "npu_top.gds.gz" not in names and "npu_top.gds" not in names
          and not any(gds in data or sha(data) == sha(gds) for data in files.values()), names)
    check(f"the saved report names the stream its manifest resolves ({date})", saved["gds_path"] == "npu_top.gds",
          repr(saved["gds_path"]))
    (entry,) = json.loads(files["npu_top.gds.manifest.json"])["entries"]
    check(f"the manifest entry has the logical path, the raw sha256 and a media type ({date})",
          (entry["name"], entry["sha256"], entry["size"], entry["media_type"])
          == (logical, sha(gds), LIMIT + 1, "application/x-gdsii"), entry)
    report = json.loads(files["npu_top.gds.verify.json"])
    check(f"the store verification is a store-mode ok row for that entry ({date})",
          report["mode"] == "store" and report["entries"] == [
              {"sha256": sha(gds), "name": logical, "size": LIMIT + 1, "uri": entry["uri"], "status": "ok"}], report)
    summary = json.loads(files["npu_top.gds.summary.json"])
    check(f"the summary has the design revision, the pins, the command and the checks ({date})",
          summary["design_revision"] == {"synth_record": "rtl/synth/records/2026-10-27-asap7-n8",
                                         "commit": "0123abcd", "tarball_sha256": "f" * 64}
          and summary["pins"]["tools"]["klt"] == KLT_VERSION and summary["pins"]["pdk"]["name"] == "asap7"
          and summary["command"]["runner"] == "layout/flow/run.sh rtl/synth/records/2026-10-27-asap7-n8"
          and [c["check"] for c in summary["checks"]] == ["artifact_store_verification", "drc", "lvs", "sta"]
          and (summary["name"], summary["sha256"]) == (logical, sha(gds)), summary)
    check(f"run.json says the stream is held in the store ({date})",
          rec["layout_custody"]["held"] == "store" and rec["layout_custody"]["name"] == logical
          and rec["layout_custody"]["raw_bytes"] == LIMIT + 1, rec["layout_custody"])
check("two revisions keep two manifests",
      revisions[0][3]["npu_top.gds.manifest.json"] != revisions[1][3]["npu_top.gds.manifest.json"])

for fault, reason in (("put_refused", "klt artifact put exited 1"), ("verify_missing", "klt artifact verify exited 3"),
                      ("verify_failed", "status"), ("verify_malformed", "entries"),
                      ("verify_local", 'not `mode: "store"`')):
    gds, [(rec, saved, names, files, stderr)], _ = held(LIMIT + 1, fault=fault)
    check(f"{fault}: the record is did_not_finish and claims no GDS",
          rec["outcome"] == "did_not_finish" and list(rec["artifact_sha256"]) == ["npu_top.def.gz", "npu_top_postroute.v"]
          and saved["gds_path"] is None and not [n for n in names if n.startswith("npu_top.gds")], (rec, names))
    failure = json.loads(files["custody-failure.json"])
    check(f"{fault}: diagnostics are left, and run.json and stderr say why",
          rec["layout_custody"]["held"] == "none" and reason in rec["layout_custody"]["reason"]
          and failure["error"] == rec["layout_custody"]["reason"] and failure["steps"]
          and "the GDS is not held" in stderr, (rec["layout_custody"], stderr))

gds, [(rec, saved, names, files, _)], stored = held(LIMIT + 1, rc="1")
check("the over-limit stream of a failed run is not uploaded",
      stored is None and rec["outcome"] == "did_not_finish" and rec["layout_custody"]["held"] == "none"
      and "npu_top.gds" not in rec["artifact_sha256"] and "custody-failure.json" not in names, (rec, names, stored))

# --- the klt version is the runner's captured probe output, not a second probe ---

def record_version(version):
    """run.json's klt_version for a KLT_VERSION argument, in a scratch record,
    written with nothing on PATH: no klt could be run to learn a version."""
    with tempfile.TemporaryDirectory() as d:
        work = make_work(d, with_time_v=True)
        out = os.path.join(d, "records", "2026-11-16-asap7-n8")
        os.makedirs(out)
        with open(os.path.join(work, "report.json"), "w", encoding="utf-8") as fh:
            json.dump(ok_report(work, portable=False), fh)
        make_artifacts(work)
        p = subprocess.run(
            [sys.executable, "-I", WRITE_RECORD, os.path.join(work, "report.json"), out, "0",
             "2026-11-14T00:00:00Z", "2026-11-14T00:30:00Z", "1.00 2.00 3.00", "4.00 5.00 6.00",
             "rtl/synth/records/2026-10-27-asap7-n8", version, "2"],
            env={"PATH": ""}, capture_output=True, text=True, timeout=120)
        check(f"write-record.py exits 0 for KLT_VERSION {version!r}", p.returncode == 0,
              f"rc={p.returncode} {p.stderr.strip()}")
        return json.load(open(os.path.join(out, "run.json")))["klt_version"]

check("the runner's captured version reaches run.json with no klt to run", record_version(KLT_VERSION) == KLT_VERSION)
check("the first line of a multiline probe output is recorded",
      record_version("klt 1.0\nklt 1.0, build 7") == "klt 1.0")
check("an empty probe output is recorded as null", record_version("") is None)
check("a whitespace-only probe output is recorded as null", record_version("  \n ") is None)

print()
if failures:
    sys.exit(f"test-write-record: {len(failures)} check(s) failed: {failures}")
print("test-write-record: all checks passed")
