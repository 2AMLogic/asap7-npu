#!/usr/bin/env python3
"""Capture a batch DRC run. Finalize a failed run after its gap issue is filed."""

import argparse
import filecmp
import json
import math
import os
import re
import shlex
import socket
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python3 -I
from record_common import parse_gnu_time, sha256


ROOT = Path(__file__).resolve().parents[2]
ATTESTED_LAYOUT = Path("manifests/attestations/item-2.json")
DECK_SPEC = Path(__file__).with_name("asap7-drc-deck.json")
SIDECARS = (".report.json", ".stdout.txt", ".stderr.txt", ".time-v.txt",
            ".elapsed.txt", ".peak-rss.txt", ".deck-stdout.txt")
ABSOLUTE_PATH = re.compile(r"""(?<![\w/.:~>-])/(?!/)[^\s"'<>:,;()]+""")
JSON_STRING = re.compile(r'"(?:[^"\\\n]|\\.)*"')


def read_json(path):
    try:
        value = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def design_array_size(root, record, seen=()):
    """ARRAY_N of the design a layout record was built from, or None.

    A route names its synthesis record; a DEF merge names the route it replayed.
    """
    synth = record.get("synth_record")
    if synth:
        n = (read_json(root / synth / "synth-request.json").get("parameters") or {}).get("ARRAY_N")
        return f"{n}x{n}" if type(n) is int else None
    source = record.get("def_record")
    if not source or source in seen:
        return None
    return design_array_size(root, read_json(root / source / "run.json"), (*seen, source))


def recorded_array_size(root, digest):
    """Look up a stream's size in the layout record that published its digest."""
    sizes = set()
    for path in (root / "layout/records").glob("*/run.json"):
        record = read_json(path)
        if digest in [value for name, value in (record.get("artifact_sha256") or {}).items()
                      if name.endswith((".gds", ".gds.gz"))]:
            sizes.add(design_array_size(root, record))
    return sizes.pop() if len(sizes) == 1 else None


def default_layout():
    """The stream attested for T1 item 2, as `<path> <sha256>`."""
    attestation = read_json(ROOT / ATTESTED_LAYOUT)
    path = attestation.get("source")
    digest = ((attestation.get("attestation") or {}).get("checks") or [{}])[0].get("content_hash", "")
    if not path or not digest.startswith("sha256:"):
        sys.exit(f"write-drc-record: no attested layout in {ATTESTED_LAYOUT}")
    print(path, digest.removeprefix("sha256:"))


def verify_layout(argv):
    p = argparse.ArgumentParser(description="Verify the input against the recorded 8x8 stream.")
    p.add_argument("gds")
    p.add_argument("expected_sha256", nargs="?")
    a = p.parse_args(argv)
    try:
        digest = sha256(a.gds)
    except OSError as exc:
        p.error(str(exc))
    if recorded_array_size(ROOT, digest) != "8x8":
        p.error("input bytes do not match a recorded 8x8 layout")
    if a.expected_sha256 and digest != a.expected_sha256:
        p.error("input bytes do not match the caller's expected SHA-256")
    print(digest)


def diagnostics(prefix, report):
    messages = [str(report.get("error", ""))]
    for suffix in (".stdout.txt", ".stderr.txt"):
        log = prefix.with_suffix(suffix)
        if log.is_file():
            messages.append(log.read_text(errors="replace"))
    return "\n".join(messages)


def outcome_of(rc, report, error_text, klayout_version=None):
    # The probed engine must be the one the report says ran the deck.
    ran = (report.get("provenance") or {}).get("klayout_version")
    if klayout_version is not None and ran is not None and klayout_version.split()[-1:] != [ran]:
        return "tool_error"
    status = report.get("status")
    if status in ("clean", "violations"):
        count = report.get("violation_count")
        rules = report.get("rule_counts")
        if (type(count) is int and isinstance(rules, dict)
                and all(type(n) is int and n >= 0 for n in rules.values())
                and sum(rules.values()) == count):
            if rc == 0 and status == "clean" and count == 0:
                return "finished_clean"
            if rc == 3 and status == "violations" and count > 0:
                return "finished_violations"
        return "tool_error"

    low = error_text.lower()
    if "klayout did not complete within" in low or "klayout timed out" in low:
        return "did_not_finish_timeout"
    if "bad_alloc" in low or "out of memory" in low:
        return "did_not_finish_oom"
    if rc in (129, 130, 137, 143) or "sigkill" in low:
        return "did_not_finish_other"  # a signal alone does not establish OOM
    return "tool_error"


def read_timing(path):
    text = path.read_text() if path.is_file() else ""
    wall, rss = parse_gnu_time(text)
    # GNU time prints Exit status: 0 when its child dies by signal.
    signal = re.search(r"^Command terminated by signal (\d+)$", text, re.M)
    status = re.search(r"^\s*Exit status: (\d+)$", text, re.M)
    if signal:
        return wall, rss, 128 + int(signal[1])
    rc = int(status[1]) if status else None
    return wall, rss, rc


def measurements(prefix, finished):
    """Wall seconds and peak RSS of a run, from its sidecars.

    A finished run uses GNU time alone. An unfinished one may have taken GNU
    time down with it, and GNU time leaves out a child it never reaped, so the
    runner's own elapsed time and process-tree peak fill in.
    """
    wall, rss, _ = read_timing(prefix.with_suffix(".time-v.txt"))
    if finished:
        return wall, rss
    elapsed, sampled = (prefix.with_suffix(s) for s in (".elapsed.txt", ".peak-rss.txt"))
    if wall is None and elapsed.is_file():
        wall = float(elapsed.read_text())
    if sampled.is_file():
        rss = max(rss or 0, int(sampled.read_text())) or None
    return wall, rss


def finished_run_error(rc, timing, report, input_digest):
    provenance = report.get("provenance") or {}
    if (provenance.get("input") or {}).get("content_hash") != f"sha256:{input_digest}":
        return "klt report input digest disagrees with the verified 8x8 layout"
    wall, rss, timed_exit = timing
    if timed_exit is not None and timed_exit != rc:
        return "GNU time exit status disagrees with the runner"
    if timed_exit is None or wall is None or not math.isfinite(wall) or wall < 0 or not rss:
        return "GNU time did not record exit status, elapsed wall time and positive peak RSS"
    return None


def mode_error(mode, report):
    """A hierarchical record needs a report that says the deck ran that way."""
    ran = (report.get("deck_execution") or {}).get("mode", "flat")
    if ran != mode:
        return f"the run was requested {mode} but the deck ran {ran}"
    return None


def unfinished_mode_note(mode, report, prefix):
    """What an unfinished hierarchical run shows about the mode that ran.

    `mode` in the record is the requested one. A report that names the mode
    says what ran; without one, only the deck's own line does.
    """
    if mode == "flat":
        return ""
    reported = (report.get("deck_execution") or {}).get("mode")
    if reported:
        return f" mode is the requested one; the report says the deck ran {reported}."
    log = prefix.with_suffix(".deck-stdout.txt")
    text = log.read_text(errors="replace") if log.is_file() else ""
    ran = re.search(r"^asap7 execution_mode: (flat|hierarchical)\b.*$", text, re.M)
    if ran:
        return f" mode is the requested one; the deck printed '{ran[0]}' before the run ended."
    return (" mode is the requested one; this run does not establish whether the deck ran "
            "hierarchically.")


def classify(mode, rc, report, error_text, klayout_version, timing, input_digest):
    """(outcome, why a verdict was refused or None). Capture and verification share this."""
    outcome = outcome_of(rc, report, error_text, klayout_version)
    if not outcome.startswith("finished_"):
        return outcome, None
    error = finished_run_error(rc, timing, report, input_digest) or mode_error(mode, report)
    return ("tool_error" if error else outcome), error


def load_deck_spec(path):
    """A deck spec with every field a run and its record need; ValueError otherwise."""
    deck = read_json(path)
    checks = {
        "revision": lambda v: isinstance(v, str) and re.fullmatch(r"[0-9a-f]{40}", v),
        "sha256": lambda v: isinstance(v, str) and re.fullmatch(r"[0-9a-f]{64}", v),
        "rule_categories": lambda v: type(v) is int and v > 0,
        "rules_missing": lambda v: isinstance(v, list) and all(isinstance(r, str) for r in v),
    }
    bad = [name for name, ok in checks.items() if not ok(deck.get(name))]
    requirements = deck.get("requirements", "layout/flow/batch-drc-requirements.txt")
    if not isinstance(requirements, str) or not requirements or requirements.split() != [requirements]:
        bad.append("requirements")
    if bad:
        raise ValueError(f"deck spec {path}: missing or invalid {', '.join(bad)}")
    return {**deck, "requirements": requirements}


def deck_spec(argv):
    """Validate a deck spec and print the fields the runner needs."""
    try:
        deck = load_deck_spec(argv[0])
    except ValueError as exc:
        sys.exit(f"write-drc-record: {exc}")
    print(deck["revision"], deck["sha256"], deck["rule_categories"], deck["requirements"])


def publish_sidecars(args, prefix, layout_path, hostname, host_id):
    """Publish portable copies and show the same portable invocation in GNU time."""
    scratch = args.scratch
    aliases = dict(zip(args.executables, ("time", "klt", "klayout")))
    aliases[str(scratch / "asap7.drc")] = "<external-deck>/asap7.drc"
    aliases[str(scratch / "deck-artifacts")] = "<external-deck-artifacts>"
    aliases[args.gds] = layout_path or "<external-layout>"
    aliases.update({str(scratch / suffix[1:]): str(prefix.with_suffix(suffix)) for suffix in SIDECARS})
    # `env` keeps a shell from reading `time` as its keyword, which takes no -v.
    command = shlex.join(["env", *(aliases.get(arg, arg) for arg in args.command)])

    # The pinned tool emits portable report fields. Its free-form diagnostics,
    # including messages from KLayout and GNU time, can still name local paths.
    paths = {str(Path(path).resolve()): alias for path, alias in aliases.items()}
    paths.update({path: alias for path, alias in aliases.items() if Path(path).is_absolute()})
    paths[str(scratch.resolve())] = "<scratch>"
    paths = sorted(paths.items(), key=lambda item: -len(item[0]))
    checkout = f"{Path.cwd()}/"
    host = re.compile(rf"(?<![\w-]){re.escape(hostname)}(?![\w-])", re.I) if hostname else None

    def portable(text):
        for path, alias in paths:
            text = text.replace(path, alias)
        text = ABSOLUTE_PATH.sub("<external-path>", text.replace(checkout, ""))
        return host.sub(host_id, text) if host else text

    def portable_json_string(match):
        original = json.loads(match[0])
        sanitized = portable(original)
        return match[0] if sanitized == original else json.dumps(sanitized)

    for suffix in SIDECARS:
        # The deck's stdout is read where klt left it: a copy step in the runner
        # could be interrupted, and would take the record with it.
        optional = suffix == ".deck-stdout.txt"
        raw = scratch / ("deck-artifacts/deck-stdout.log" if optional else suffix[1:])
        try:
            if not raw.is_file():
                continue
            text = raw.read_text(errors="replace")
        except OSError as exc:
            if not optional:
                raise
            print(f"write-drc-record: deck stdout not published: {exc.strerror}", file=sys.stderr)
            continue
        # Decode JSON strings before replacing paths so escaping in a filename
        # cannot break the portable envelope. Fall back to text for partial logs.
        if text.lstrip().startswith("{"):
            try:
                text = JSON_STRING.sub(portable_json_string, text)
            except ValueError:
                text = portable(text)
        else:
            text = portable(text)
        if suffix == ".time-v.txt":
            text = re.sub(r"^[ \t]*Command being timed: [^\n]*", lambda _: f'\tCommand being timed: "{command}"',
                          text, flags=re.M)
        prefix.with_suffix(suffix).write_text(text)
    return command


def write_new(path, record):
    """Publish complete JSON without replacing any previous run."""
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent) as tmp:
        json.dump(record, tmp, indent=2)
        tmp.write("\n")
        tmp.flush()
        try:
            os.link(tmp.name, path)
        except FileExistsError:
            # A retry can find a complete record if publication stopped
            # between linking it and removing the pending file.
            if read_json(path) != record:
                sys.exit(f"record already exists: {path}")


def finalize(argv):
    p = argparse.ArgumentParser(description="Publish a failed DRC record with its filed gap issue.")
    p.add_argument("pending", type=Path)
    p.add_argument("--gap-issue", required=True)
    p.add_argument("--memory-limit-gib", type=float, help="memory ceiling confirmed for an OOM")
    a = p.parse_args(argv)
    url = urlsplit(a.gap_issue)
    if url.scheme not in ("https", "http") or not url.hostname or not url.path.strip("/"):
        p.error("--gap-issue needs the URL of the filed issue")
    record = read_json(a.pending)
    if a.pending.name != f"{record.get('record_id')}.pending.json" or record.get("outcome") not in (
            "did_not_finish_timeout", "did_not_finish_oom", "did_not_finish_other", "tool_error"):
        p.error("expected a pending failed DRC run")
    if a.memory_limit_gib is not None:
        if (record["outcome"] != "did_not_finish_oom" or not math.isfinite(a.memory_limit_gib)
                or a.memory_limit_gib <= 0):
            p.error("--memory-limit-gib requires an OOM and a positive finite limit")
        record["limit_hit"] = {"ram_gib": a.memory_limit_gib}
    record["gap_issue"] = a.gap_issue
    path = a.pending.with_name(record["record_id"] + ".json")
    write_new(path, record)
    a.pending.unlink(missing_ok=True)
    print(f"Published {path}")


def add_size(argv):
    """Add the layout size facts to the record this run has just published."""
    p = argparse.ArgumentParser(description=add_size.__doc__)
    p.add_argument("prefix", type=Path)
    p.add_argument("--scratch", type=Path, required=True)
    a = p.parse_args(argv)
    path = a.prefix.with_suffix(".json")
    if not path.is_file():
        path = a.prefix.with_suffix(".pending.json")
    record = read_json(path)
    stats, cells = read_json(a.scratch / "stats.json"), read_json(a.scratch / "cells.json")
    record["layout"]["shape_count"] = (stats.get("total") or {}).get("flattened_polygon_count")
    record["layout"]["cell_count"] = cells.get("cell_count")
    # Replace the file whole: it is collected output, never to be seen half-written.
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as tmp:
        json.dump(record, tmp, indent=2)
        tmp.write("\n")
    os.chmod(tmp.name, path.stat().st_mode)
    os.replace(tmp.name, path)


def capture():
    # Imported in the pinned job environment; finalize needs only the stdlib.
    from klayout_tools.env_provenance import opaque_host_id

    p = argparse.ArgumentParser(description=__doc__)
    for name in ("out", "stem", "gds", "gds-sha256", "deck-sha256",
                 "klt-version", "klayout-version", "load"):
        p.add_argument(f"--{name}", required=True)
    p.add_argument("--mode", choices=("flat", "hierarchical"), default="flat")
    p.add_argument("--deck-spec", type=Path, default=DECK_SPEC)
    p.add_argument("--scratch", type=Path, required=True)
    p.add_argument("--executables", nargs=3, required=True)
    p.add_argument("--rc", type=int, required=True)
    p.add_argument("--timeout-s", type=int, required=True)
    p.add_argument("--command", nargs=argparse.REMAINDER, required=True)
    a = p.parse_args()
    try:
        deck = load_deck_spec(a.deck_spec)
    except ValueError as exc:
        p.error(str(exc))
    if deck["sha256"] != a.deck_sha256:
        p.error("the deck hash does not match the deck spec")
    array_size = recorded_array_size(ROOT, a.gds_sha256)
    if array_size != "8x8":
        p.error("the input digest does not identify a recorded 8x8 layout")
    prefix = Path(a.out) / a.stem
    for suffix in (".json", ".pending.json"):
        if prefix.with_suffix(suffix).exists():
            sys.exit(f"record already exists: {prefix.with_suffix(suffix)}")
    try:
        layout_path = str(Path(a.gds).resolve().relative_to(Path.cwd()))
    except ValueError:
        layout_path = None
    try:
        hostname = socket.gethostname()
    except OSError:
        hostname = ""
    host_id = opaque_host_id(hostname)
    command = publish_sidecars(a, prefix, layout_path, hostname, host_id)
    report_path = prefix.with_suffix(".report.json")
    report = read_json(report_path)
    stdout = prefix.with_suffix(".stdout.txt")
    stderr = prefix.with_suffix(".stderr.txt")
    if report_path.is_file():
        if stdout.is_file() and (stdout.stat().st_size == 0 or filecmp.cmp(stdout, report_path, shallow=False)):
            stdout.unlink()
    else:
        report_path = stdout if stdout.is_file() and stdout.stat().st_size else stderr
    timing = read_timing(prefix.with_suffix(".time-v.txt"))
    outcome, error = classify(a.mode, a.rc, report, diagnostics(prefix, report), a.klayout_version,
                              timing, a.gds_sha256)
    if error:
        with stderr.open("a") as log:
            log.write(f"\nwrite-drc-record: {error}\n")
    finished = outcome.startswith("finished_")
    wall, rss = measurements(prefix, finished)
    mem_kib = next(int(l.split()[1]) for l in Path("/proc/meminfo").read_text().splitlines()
                   if l.startswith("MemTotal:"))
    skipped = (report.get("coverage") or {}).get("rules_skipped")
    record = {
        "schema": "tool-scaling-record/1",
        "record_id": a.stem,
        "corrects": None,
        "tool": "drc",
        "array_size": array_size,
        "mode": a.mode,
        "layout": {
            "path": layout_path,
            "sha256": a.gds_sha256,
            "shape_count": None,  # add-size fills these after publication
            "cell_count": None,
        },
        "deck": {
            "name": "asap7.drc",
            "content_hash": f"sha256:{a.deck_sha256}",
            "rules_missing": deck["rules_missing"],
            # Absent when the report supplies no list; [] means it reported none.
            **({} if skipped is None else {"rules_skipped": skipped}),
        },
        "klt_version": a.klt_version,
        "klayout_version": a.klayout_version,
        "host": {
            "id": host_id,
            "cpu_cores": os.cpu_count(),
            "ram_gib": round(mem_kib / 1048576, 1),
            "load": a.load,
        },
        "command": command,
        "exit_code": a.rc,
        "wall_seconds": wall,
        "peak_rss_kib": rss,
        "outcome": outcome,
        "violations": report["violation_count"] if finished else None,
        "waivers": 0,
        "limit_hit": {"timeout_s": a.timeout_s} if outcome == "did_not_finish_timeout" else None,
        "gap_issue": None,
        "report": str(report_path),
        "notes": ("shape_count is klt stats' flattened_polygon_count, "
                  "cell_count the number of cells klt cells lists. peak_rss_kib is the largest "
                  "single process reported by GNU time; an unfinished run takes the larger of that "
                  "and the runner's process-tree sample. deck.content_hash identifies the deck file run."
                  + ("" if finished else unfinished_mode_note(a.mode, report, prefix))),
    }
    path = prefix.with_suffix(".json" if finished else ".pending.json")
    write_new(path, record)
    print(f"write-drc-record: {outcome}, wall {wall} s, peak RSS {rss} KiB")
    if not finished:
        print(f"After filing the gap, run: python3 -I layout/flow/write-drc-record.py finalize "
              f"{path} --gap-issue <issue-url>")


if __name__ == "__main__":
    if sys.argv[1:] == ["default-layout"]:
        default_layout()
    elif sys.argv[1:2] == ["verify-layout"]:
        verify_layout(sys.argv[2:])
    elif sys.argv[1:2] == ["deck-spec"]:
        deck_spec(sys.argv[2:])
    elif sys.argv[1:2] == ["add-size"]:
        add_size(sys.argv[2:])
    elif sys.argv[1:2] == ["finalize"]:
        finalize(sys.argv[2:])
    else:
        capture()
