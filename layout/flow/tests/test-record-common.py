#!/usr/bin/env python3
"""Check the GNU `time -v` decoding every record writer shares.

    python3 -I layout/flow/tests/test-record-common.py

Plain asserts, standard library only. Run by .github/workflows/flow-tests.yml.

record_common.parse_gnu_time is the one copy of the wall-time and peak-RSS
labels; timing() adds the process-tree sampler selection on top, and the record
steps of sta-preroute.sh and postroute-sdf.sh call the parser from their
`python3 -I` heredocs. The three used to carry a copy each, so a change to the
format or the duration conversion could be made in one runner and silently
drop another's timing evidence. Pinned here:

1. parse_gnu_time reproduces the wall time of every committed timing log that
   has a run.json beside it, and the peak RSS wherever that figure is GNU
   time's own: a committed record is what the old copies wrote, so the records
   are the oracle. timing() reproduces wall, peak and source of every record
   that names its source.
2. The edges no committed log holds: empty output, output cut short by a
   nonzero exit, a duration with hours and a literal zero RSS (0, not None),
   and zero elapsed time (0.0, not None).
3. timing() keeps its own contracts: a missing log gives null timings, the
   larger sampler figure wins, and a zero peak stays null.
4. Both heredocs call the shared parser and no other flow script carries the
   labels; and sta-preroute.sh's record step, lifted from the script and run
   under `python3 -I` as the shell runs it, still records null timings when
   time-v.txt is absent and the parsed figures when it is there.
5. The klt version in a route, merge and pre-route record comes from the one
   probe in runner-setup.sh (klt_version): the runners hand its capture to
   their writers, and no writer asks klt itself.

No tool, PDK or batch-fleet job is involved: the inputs are text fixtures and
committed records. ASAP7 is a predictive PDK and nothing here is a result.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

FLOW = Path(__file__).resolve().parents[1]
REPO = FLOW.parents[1]
sys.path.insert(0, str(FLOW))  # python3 -I omits the script directory
from record_common import parse_gnu_time, timing

GNU = ('\tCommand being timed: "klt sta"\n'
       '\tElapsed (wall clock) time (h:mm:ss or m:ss): {}\n'
       '\tMaximum resident set size (kbytes): {}\n')
SAMPLER = "process-tree VmHWM sampler (layout/flow/sample-peak-rss.py)"


def check_committed():
    """The parser gives what the old copies wrote into the committed records."""
    logs = [log for top in ("layout/records", "rtl/synth/records")
            for log in sorted((REPO / top).rglob("time-v*.txt")) if (log.parent / "run.json").is_file()]
    schemas = set()
    for log in logs:
        run = json.loads((log.parent / "run.json").read_text())
        schemas.add(run["schema"])
        secs, peak = parse_gnu_time(log.read_text())
        assert secs == run["wall_seconds"], (log, secs, run["wall_seconds"])
        # GNU time's figure is the record's unless the sampler gave a larger one
        # (the record names its source) or the writer predates the shared code.
        hers = "sdf" in run or run["schema"] == "sta-preroute-record/1"
        if hers or run.get("peak_rss_source") == "/usr/bin/time -v":
            assert peak == run["peak_rss_kib"], (log, peak, run["peak_rss_kib"])
        if "peak_rss_source" in run:
            assert timing(log.parent) == (run["wall_seconds"], run["peak_rss_kib"], run["peak_rss_source"]), log
    assert {"layout-pnr-record/1", "layout-merge-record/1", "sta-preroute-record/1",
            "sta-postroute-record/1"} <= schemas, schemas
    print(f"ok   parse_gnu_time reproduces {len(logs)} committed timing logs ({len(schemas)} record schemas)")


def check_edges():
    assert parse_gnu_time("") == (None, None)
    assert parse_gnu_time('\tCommand being timed: "klt sta"\n\tCommand terminated by signal 9\n') == (None, None)
    assert parse_gnu_time(GNU.format("1:02:03.50", "0")) == (3723.5, 0)
    assert parse_gnu_time(GNU.format("0:00.00", "31744")) == (0.0, 31744)
    assert parse_gnu_time(GNU.format("0:", "31744")) == (None, 31744)
    print("ok   empty, cut-short, hours-and-zero-RSS and zero-elapsed output decode as before")


def check_timing():
    """timing() still selects the larger peak and still nulls a zero one."""
    with tempfile.TemporaryDirectory() as tmp:
        assert timing(tmp) == (None, None, None)
        # (GNU time's RSS label, the sampler's file or None, what timing() returns)
        cases = (("0", None, (5.0, None, None)),
                 ("0", "0", (5.0, None, None)),
                 ("0", "4096", (5.0, 4096, SAMPLER)),
                 ("8192", "4096", (5.0, 8192, "/usr/bin/time -v")),
                 ("8192", "not a number", (5.0, 8192, "/usr/bin/time -v")))
        for rss, sampled, expected in cases:
            Path(tmp, "time-v.txt").write_text(GNU.format("0:05.00", rss))
            sample = Path(tmp, "peak-rss.txt")
            if sampled is None:
                sample.unlink(missing_ok=True)
            else:
                sample.write_text(sampled)
            assert timing(tmp) == expected, (rss, sampled, timing(tmp))
    print("ok   timing(): missing log, sampler larger, sampler not a number, zero peak")


def check_shared():
    """Both heredocs call the one parser; no other flow script carries the labels."""
    for name in ("sta-preroute.sh", "postroute-sdf.sh"):
        assert "from record_common import parse_gnu_time" in (FLOW / name).read_text(), name
    for path in [*FLOW.glob("*.sh"), *FLOW.glob("*.py")]:
        if path.name != "record_common.py":
            text = path.read_text()
            assert "Elapsed \\(wall clock\\)" not in text and "Maximum resident set size \\(kbytes\\)" not in text, path
    print("ok   sta-preroute.sh and postroute-sdf.sh import the parser; no second copy in layout/flow")


def heredoc_after(script, marker):
    """The body of the first `<<'PY'` heredoc after the line holding MARKER."""
    lines = script.read_text().splitlines()
    first = next(i for i, line in enumerate(lines) if marker in line)
    begin = next(i for i in range(first, len(lines)) if lines[i].endswith("<<'PY'"))
    end = next(i for i in range(begin + 1, len(lines)) if lines[i] == "PY")
    return "\n".join(lines[begin + 1:end]) + "\n"


def check_preroute_record_step():
    """sta-preroute.sh's record step, run as the shell runs it: under `python3 -I`,
    with the flow directory in argv, which is how the heredoc finds the parser.
    klt's version is the runner's captured probe output (argv), as for the other
    two runners, and here nothing is on PATH to run for it."""
    body = heredoc_after(FLOW / "sta-preroute.sh", 'python3 -I - "${OUT}" "${RC}"')
    version = "stub-klt 0.0.0"

    def record(out, klt_version):
        args = [str(out), "0", "2026-12-28T00:00:00Z", "2026-12-28T00:01:06Z", "1.0 1.0 1.0", "1.5 1.2 1.1",
                "rtl/synth/records/x-asap7-n8", klt_version, "2", str(FLOW)]
        return subprocess.run([sys.executable, "-I", "-", *args], input=body, text=True, capture_output=True,
                              env={"PATH": ""})

    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp, "record")
        out.mkdir()
        # /usr/bin/time was killed before writing its log: null timings, still a record
        result = record(out, version)
        assert result.returncode == 0, result.stderr
        run = json.loads((out / "run.json").read_text())
        assert (run["outcome"], run["wall_seconds"], run["peak_rss_kib"]) == ("did_not_finish", None, None), run
        assert "peak rss ? KiB" in result.stdout, result.stdout
        # The log is there: its figures, as GNU time wrote them
        (out / "time-v.txt").write_text(GNU.format("1:06.39", "336852"))
        (out / "sta.json").write_text('{"status": "ok", "engine_version": "x", "corners": [{"corner": "RVT_SS"}]}')
        result = record(out, version)
        assert result.returncode == 0, result.stderr
        run = json.loads((out / "run.json").read_text())
        assert (run["outcome"], run["wall_seconds"], run["peak_rss_kib"], run["corners_requested"],
                run["klt_version"]) == ("finished", 66.39, 336852, ["RVT_SS"], version), run
        assert "peak rss 336852 KiB" in result.stdout, result.stdout
        # The pre-route record keeps the probe's whole output, and "" when it printed nothing
        record(out, "klt 1.0\nklt 1.0, build 7")
        assert json.loads((out / "run.json").read_text())["klt_version"] == "klt 1.0\nklt 1.0, build 7"
        record(out, "")
        assert json.loads((out / "run.json").read_text())["klt_version"] == ""
    print("ok   sta-preroute.sh record step under python3 -I: absent log -> null timings; log -> 66.39 s, 336852 KiB")


def check_one_version_probe():
    """A route, merge and pre-route record's klt version comes from the one probe
    in runner-setup.sh: the runners pass its capture to their writers, and no
    writer asks klt itself."""
    setup = (FLOW / "runner-setup.sh").read_text()
    assert setup.count('"${KLT[@]}" --version') == 1, "runner-setup.sh probes klt --version once"
    for name in ("run.sh", "merge-def.sh", "sta-preroute.sh"):
        text = (FLOW / name).read_text()
        assert '"${KLT[@]}" --version' not in text and '"${KLT[*]}"' not in text, name
        assert '"${KLT_VERSION}"' in text and "klt_version" in text, name
    for name in ("write-record.py", "write-merge-record.py"):
        text = (FLOW / name).read_text()
        assert "subprocess" not in text and "klt_args" not in text, name
    assert "subprocess" not in heredoc_after(FLOW / "sta-preroute.sh", 'python3 -I - "${OUT}" "${RC}"')
    print("ok   runner-setup.sh holds the one klt --version probe; the runners and writers make no other")


if __name__ == "__main__":
    check_committed()
    check_edges()
    check_timing()
    check_shared()
    check_preroute_record_step()
    check_one_version_probe()
    print("test-record-common: all checks passed")
