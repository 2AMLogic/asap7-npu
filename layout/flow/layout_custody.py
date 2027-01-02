#!/usr/bin/env python3
"""Where a layout record holds its routed GDS: in Git, or in the fleet artifact store.

    python3 -I layout/flow/layout_custody.py fetch RECORD_OR_GDS_PATH
    python3 -I layout/flow/layout_custody.py check-regenerated RECORD REGENERATED_GDS
    python3 -I layout/flow/layout_custody.py check-release-asset RECORD ASSET [OUT]
    python3 -I layout/flow/layout_custody.py check-tree
    python3 -I layout/flow/layout_custody.py preflight

The fleet rule on large generated files (2AMLogic/2am,
infra/artifact-store/docs/design.md, "Large generated files"): a generated
file over the per-file limit is held in the artifact store, and Git keeps a
manifest entry and a summary. The limit is 5 MB, read here as 5,000,000 bytes:
the rule allows a lower limit and not a higher one, and a file between that
and 5 MiB is then stored, which either reading permits. It applies to the GDS
as klt wrote it, so compressing a stream does not make it committable.

hold() is the one place the record writers (write-record.py,
write-merge-record.py) decide. At or below the limit the GDS is stored in the
record gzip-compressed, as before. Above it the original bytes go to the store
with `klt artifact put`, a store-backed `klt artifact verify` must report the
entry `ok`, and the record keeps three files beside run.json:

    npu_top.gds.manifest.json   one entry: `name` is the path the stream would
                                have had in the tree, with its raw sha256,
                                size and media_type
    npu_top.gds.verify.json     the verify report (`mode: store`)
    npu_top.gds.summary.json    design revision, tool and PDK pins, the
                                producing command and the checks

A record directory is one revision, so each revision has its own manifest. A
failed upload or verification leaves custody-failure.json and neither manifest
nor report; the writer then records `did_not_finish`.

A public repository still publishes its layout: the change that commits a
stored record also publishes the GDS as a GitHub release asset (it may be
gzip-compressed) and commits npu_top.gds.release.json beside the manifest,
`{"url": "<asset URL>", "sha256": "<sha256 of the uncompressed stream>"}`.
check-release-asset holds an asset to the manifest entry and, given OUT,
writes the uncompressed bytes there for a reader without store access. The
asset is the public copy, not the custody record: layout/README.md has the
steps.

The artifact verbs run through KLT_ARTIFACT (default: KLT, else `klt`). They
need a klt at or after ea83103c, whose verify report carries the mode and the
entry URI that `klt signoff` requires to grade a stored layout offline; a
report without them is refused here. klt names the stored object's repository
from KLT_ARTIFACT_REPO, else the checkout's origin remote. The store is reachable from fleet
identities only (KLT_ARTIFACT_BROKER), so fetch is for a fleet worker or batch
job; check-regenerated, check-release-asset and check-tree need no store.

ASAP7 is a predictive PDK. Nothing here is fabricated or measured.
"""
import gzip
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

# `python3 -I` leaves the script's directory off sys.path.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from record_common import copy_artifact, sha256  # noqa: E402

LIMIT_BYTES = 5_000_000
GDS = "npu_top.gds"
GDS_GZ = GDS + ".gz"
MANIFEST = GDS + ".manifest.json"
VERIFICATION = GDS + ".verify.json"
SUMMARY = GDS + ".summary.json"
RELEASE = GDS + ".release.json"
FAILURE = "custody-failure.json"
MEDIA_TYPE = "application/x-gdsii"
TEST_STORE_OWNERS = ("loopback__not-custody", "stub__repo")  # local_store.py and tests/stub_artifact_klt.py
STORE_SIDECARS = {MANIFEST, VERIFICATION, SUMMARY, RELEASE}
SUMMARY_KEYS = ("name", "sha256", "size", "media_type", "design_revision", "pins", "command", "checks")
# Exact paths and Git blob IDs from before the limit (git ls-tree -r de5f941).
# A rerun can reproduce these bytes. Only the original files may stay in Git.
HISTORICAL_GDS = {
    "layout/records/2026-12-08-asap7-n8/npu_top.gds.gz": "66ef8a3c7a1c5714c45e61f45a19a2950e6d1e74",
    "layout/records/2026-12-08-rerun-asap7-n8/npu_top.gds.gz": "66ef8a3c7a1c5714c45e61f45a19a2950e6d1e74",
    "layout/records/2026-12-25-workdir-smoke-asap7-n1/npu_top.gds.gz": "cc77d02523f63e5645333fac7d550a37c7b5601d",
    "layout/records/2026-12-28-repro-asap7-n8/npu_top.gds.gz": "3267278184e43e9dc37d4f293e3c764dad4ebf11",
    "layout/records/2026-12-28-rerun-asap7-n8/npu_top.gds.gz": "3267278184e43e9dc37d4f293e3c764dad4ebf11",
    "layout/records/2026-12-29-nosampler-from-def-asap7-n8/npu_top.gds.gz": "f4c36cd5b8f87b9114632cb6666be823467f6def",
    "layout/records/2026-12-29-via-control-bfd518-asap7-n8/npu_top.gds.gz": "cd534aba6c76069605be3b567249f5f8e56f2b20",
    "layout/records/2026-12-29-via-in-pin-bfd518-asap7-n8/npu_top.gds.gz": "156fab084b9b0afe1959672a35858abd4c0852dd",
    "layout/records/2026-12-29-via-in-pin-from-def-asap7-n8/npu_top.gds.gz": "af9f7e47a6d888579a82e0a6d95f91baaf7ef490",
    "layout/records/2026-12-30-worker-grid-from-def-asap7-n8/npu_top.gds.gz": "6a9aa3521177b64627bca9ed0f20214a63b794a6",
    "layout/records/2027-01-01-deck-grid-asap7-n8/npu_top.gds.gz": "b127c51ff532febb3bf4c6462a62a3bd0f5aa401",
    "layout/records/2027-01-01-finfet-grid-from-def-asap7-n8/npu_top.gds.gz": "6a9aa3521177b64627bca9ed0f20214a63b794a6",
}


class CustodyError(Exception):
    """The stream is not held, or the bytes offered are not the held stream."""


def read_json(path):
    try:
        value = json.loads(Path(path).read_text())
    except (OSError, ValueError, RecursionError):
        return {}
    return value if isinstance(value, dict) else {}


def artifact_klt():
    """The klt command for the artifact verbs, split as runner-setup.sh splits KLT."""
    value = os.environ.get("KLT_ARTIFACT") or os.environ.get("KLT") or "klt"
    return [value] if os.path.isabs(value) and os.path.isfile(value) else shlex.split(value)


def run_klt(klt, steps, *args, hide=()):
    """Run one artifact verb, appending its portable outcome to STEPS."""
    limit = float(os.environ.get("LAYOUT_CUSTODY_TIMEOUT_S", "3600"))
    try:
        done = subprocess.run([*klt, *args], capture_output=True, text=True, timeout=limit, check=False)
    except UnicodeDecodeError:
        raise CustodyError(f"klt {args[0]} {args[1]} returned undecodable output") from None
    except subprocess.TimeoutExpired:
        raise CustodyError(f"klt {args[0]} {args[1]} did not finish within {limit:g} s") from None
    except OSError as exc:
        raise CustodyError(f"cannot run {klt[0]}: {exc.strerror}") from None

    def portable(text):
        for path in hide:
            text = text.replace(path, "<produced-gds>")
        return text[-4000:]

    steps.append({"command": ["klt", *(portable(a) for a in args)], "exit_code": done.returncode,
                  "stdout": portable(done.stdout), "stderr": portable(done.stderr)})
    return done


def record_path(out):
    """OUT as the path its files have in the tree. The runners cd to the repository root."""
    try:
        return Path(os.path.realpath(out)).relative_to(os.path.realpath(os.getcwd())).as_posix()
    except ValueError:
        raise CustodyError(f"{out} is outside the working tree, so its GDS has no repository path "
                           "to be named by") from None


def manifest_entry(manifest, name=None):
    """The entry of MANIFEST for the stream NAME (default: its only entry)."""
    entries = read_json(manifest).get("entries")
    if not isinstance(entries, list) or len(entries) != 1 or not isinstance(entries[0], dict):
        raise CustodyError(f"{manifest} must contain one artifact entry")
    entry = entries[0]
    if name is not None and entry.get("name") != name:
        raise CustodyError(f"{manifest} does not name {name}")
    digest, uri = entry.get("sha256"), entry.get("uri")
    if not (isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest)
            and type(entry.get("size")) is int and entry["size"] > 0 and isinstance(entry.get("name"), str)
            and isinstance(uri, str) and re.fullmatch(r"artifact:[^/\s]\S*/" + digest, uri)
            and entry.get("media_type") == MEDIA_TYPE):
        raise CustodyError(f"{manifest}: the entry needs a name, sha256, size, an artifact: URI "
                           f"ending in that sha256, and media_type {MEDIA_TYPE}")
    return entry


def store_verified(report, manifest, entry):
    """Check the pinned grader's store report contract for our single-entry selector."""
    if not isinstance(report, dict) or report.get("mode") != "store":
        raise CustodyError('the verification report is not `mode: "store"`: a --local run, or a klt '
                           "before ea83103c, does not show that the store supplied the bytes")
    if report.get("manifest") != manifest:
        raise CustodyError(f"the verification report is for {report.get('manifest')!r}, not {manifest}")
    if "error" in report or "root" in report:
        raise CustodyError("a store verification report cannot contain error or root")
    if report.get("status") != "ok":
        raise CustodyError(f"the verification report has status {report.get('status')!r}, expected 'ok'")
    for key, expected in (("schema_version", 1), ("entry_count", 1), ("failed_count", 0)):
        if type(report.get(key)) is not int or report[key] != expected:
            raise CustodyError(f"the verification report requires integer {key} = {expected}")
    rows = report.get("entries")
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
        raise CustodyError("the verification report's entries must contain exactly one row")
    row = rows[0]
    if row.get("status") != "ok":
        raise CustodyError(f"the store verification reported {row.get('status')!r}, not ok")
    identity = ("name", "uri", "size", "sha256")
    for key in identity:
        if row.get(key) != entry[key] or type(row.get(key)) is not type(entry[key]):
            raise CustodyError(f"the verification row's {key} differs from the manifest entry")
    if row.keys() - {"status", *identity}:
        raise CustodyError("the verification row has unexpected fields")


def store(src, out, size, digest, describe):
    """Upload SRC, verify it from the store and write the three record files."""
    klt, steps, manifest, report = artifact_klt(), [], None, None
    try:
        record = record_path(out)
        name, manifest, report = (f"{record}/{n}" for n in (GDS, MANIFEST, VERIFICATION))
        if os.path.exists(manifest):
            manifest = report = None  # an earlier revision's evidence: not this run's to remove
            raise CustodyError(f"{record}/{MANIFEST} exists: each revision gets its own manifest")
        put = run_klt(klt, steps, "artifact", "put", src, "--name", name, "--media-type", MEDIA_TYPE,
                      "--manifest", manifest, "--format", "json", hide=(src,))
        if put.returncode != 0:
            raise CustodyError(f"klt artifact put exited {put.returncode}")
        entry = manifest_entry(manifest, name)
        if (entry["sha256"], entry["size"]) != (digest, size):
            raise CustodyError("the manifest entry does not name the bytes klt produced")
        verify = run_klt(klt, steps, "artifact", "verify", f"{manifest}#{name}", "--format", "json")
        if verify.returncode != 0:
            raise CustodyError(f"klt artifact verify exited {verify.returncode}")
        try:
            result = json.loads(verify.stdout)
        except (ValueError, RecursionError):
            raise CustodyError("klt artifact verify printed no JSON report") from None
        store_verified(result, manifest, entry)
    except CustodyError as exc:
        kept = read_json(manifest) if manifest else None
        for leftover in filter(None, (manifest, report)):
            if os.path.exists(leftover):
                os.unlink(leftover)
        failure = {"schema": "layout-custody-failure/1", "error": str(exc), "raw_bytes": size,
                   "raw_sha256": digest, "limit_bytes": LIMIT_BYTES, "steps": steps,
                   # What put wrote, kept as a diagnostic: it is no claim of custody.
                   "unverified_manifest": kept or None}
        Path(out, FAILURE).write_text(json.dumps(failure, indent=2) + "\n")
        raise
    Path(report).write_text(json.dumps(result, indent=2) + "\n")
    summary = {"schema": "layout-store-summary/1", "name": name, "sha256": digest, "size": size,
               "media_type": MEDIA_TYPE, "uri": entry["uri"], "manifest": MANIFEST,
               "verification": VERIFICATION, **describe,
               "checks": [{"check": "artifact_store_verification", "status": "ok", "mode": "store",
                           "report": VERIFICATION},
                          *({"check": c, "status": "not_run",
                             "note": "not run when the stream was recorded; a later run is its own record"}
                            for c in ("drc", "lvs", "sta"))],
               "predicted": True}
    Path(out, SUMMARY).write_text(json.dumps(summary, indent=2) + "\n")
    return entry


def hold(src, out, describe, finished=True):
    """Hold the GDS klt wrote at SRC for the record OUT.

    Returns (artifact name, its sha256, the run.json custody block); the name
    is None when nothing is held. DESCRIBE supplies the summary's
    design_revision, pins and command. An over-limit stream of a run that did
    not finish is not uploaded.
    """
    size, digest = os.path.getsize(src), sha256(src)
    block = {"limit_bytes": LIMIT_BYTES, "raw_bytes": size, "raw_sha256": digest}
    if size <= LIMIT_BYTES:
        dest = os.path.join(out, GDS_GZ)
        copy_artifact(src, dest, gz=True)
        return GDS_GZ, sha256(dest), {"held": "git", "file": GDS_GZ, **block}
    if not finished:
        return None, None, {"held": "none", **block,
                            "reason": "the run did not finish, so its over-limit stream was not uploaded"}
    try:
        entry = store(src, out, size, digest, describe)
    except CustodyError as exc:
        return None, None, {"held": "none", **block, "reason": str(exc), "diagnostics": FAILURE}
    return GDS, digest, {"held": "store", "name": entry["name"], "sha256": digest, "size": size,
                         "media_type": MEDIA_TYPE, "uri": entry["uri"], "manifest": MANIFEST,
                         "verification": VERIFICATION, "summary": SUMMARY, **block}


def pdk_pins(pdk_root):
    """sha256 of the ASAP7 views, Liberty files and layer map, as tool-versions.txt lists them."""
    base = Path(pdk_root or "/nonexistent") / "asap7"
    files = [*sorted(base.glob("asap7sc7p5t_28/lib/*.lib")), *sorted(base.glob("asap7sc7p5t_28/views/*")),
             base / "klayout/tech/asap7.map"]
    return {"name": "asap7", "pin": "spec/decisions/0001-asap7-pin-and-klt-bring-up.md",
            "files": {str(f.relative_to(base)): sha256(f) for f in files if f.is_file()}}


def stored_entry(record):
    """The manifest entry of a record whose GDS is in the store, else None."""
    manifest = os.path.join(record, MANIFEST)
    if not os.path.isfile(manifest):
        return None
    directory = Path(os.path.abspath(record))
    return manifest_entry(manifest, f"layout/records/{directory.name}/{GDS}")


def local_layout(record, gds=None, fetch=True, require_manifest=False):
    """(path of the record's GDS bytes, its manifest entry or None).

    A Git record's stream is its tracked npu_top.gds.gz. A stored stream is
    read from GDS (a copy the caller obtained, such as the release asset) or
    RECORD/npu_top.gds, fetched with `klt artifact get` when that is absent.
    Either way the bytes re-hash to the manifest entry before anything reads
    them.
    """
    entry = stored_entry(record)
    if entry is None:
        if require_manifest or gds is not None:
            raise CustodyError(f"{record}/{GDS} requires {MANIFEST}")
        path = os.path.join(record, GDS_GZ)
        if not os.path.isfile(path):
            raise CustodyError(f"no GDS in {record}: neither {GDS_GZ} nor {MANIFEST}")
        return path, None
    path = gds or os.path.join(record, GDS)
    fetched = not os.path.isfile(path)
    if fetched:
        if gds or not fetch:
            raise CustodyError(f"the stored layout {entry['name']} is not at {path}")
        manifest = os.path.join(record, MANIFEST)
        steps = []
        got = run_klt(artifact_klt(), steps, "artifact", "get", f"{manifest}#{entry['name']}", "-o", path)
        if got.returncode != 0 or not os.path.isfile(path):
            raise CustodyError(f"klt artifact get exited {got.returncode} for {entry['name']}: "
                               f"{got.stderr.strip()[-400:] or 'no diagnostic'} (the store is reachable "
                               "from fleet identities only; elsewhere pass a copy, such as the release asset)")
    if os.path.getsize(path) != entry["size"] or sha256(path) != entry["sha256"]:
        if fetched:
            os.unlink(path)  # never leave bytes that are not the stream at its path
        raise CustodyError(f"{path} is not the stored layout {entry['name']}: its bytes do not "
                           "re-hash to the manifest entry")
    return path, entry


def fetch_input(path):
    """Resolve a record directory or an explicit stream from the repository root.

    A raw record path always names a stored stream, even if the cache is
    present and the manifest has gone missing. External files and tracked
    gzip inputs pass through to the caller's own checks.
    """
    if os.path.isdir(path):
        return local_layout(path)[0]
    # The DRC record writer publishes the resolved path. An alias to a
    # cache must pass the same check as the path it will publish.
    for candidate in (path, os.path.realpath(path)):
        record, name = os.path.split(candidate)
        raw_record = Path(os.path.abspath(candidate)).match(f"layout/records/*/{GDS}")
        if raw_record or os.path.isfile(os.path.join(record, MANIFEST)):
            if name != GDS:
                raise CustodyError(f"{path}: the stored stream in this record is {GDS}")
            return local_layout(record, require_manifest=True)[0]
    if not os.path.isfile(path):
        raise CustodyError(f"no stream {path}")
    return path


def check_regenerated(record, regenerated):
    """(what was compared, recorded sha256, regenerated sha256) for a raw regenerated GDS.

    A stored stream is compared with its manifest entry's sha256, which needs
    no store. A Git record keeps the tracked-file comparison: the deterministic
    compression of the regenerated stream against the tracked npu_top.gds.gz.
    """
    entry = stored_entry(record)
    if entry is not None:
        return "the manifest entry's sha256", entry["sha256"], sha256(regenerated)
    with tempfile.TemporaryDirectory() as tmp:
        again = os.path.join(tmp, GDS_GZ)
        copy_artifact(regenerated, again, gz=True)
        return f"the tracked {GDS_GZ}", sha256(os.path.join(record, GDS_GZ)), sha256(again)


def uncompressed_sha256(path, out=None):
    """(sha256, size) of PATH's bytes, through gzip when it is a gzip file;
    the uncompressed bytes are also written to OUT when one is given."""
    with open(path, "rb") as probe:
        zipped = probe.read(2) == b"\x1f\x8b"  # a GDS stream starts with a HEADER record, 00 06
    digest, size = hashlib.sha256(), 0
    with (gzip.open if zipped else open)(path, "rb") as fh, open(out or os.devnull, "wb") as copy:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
            size += len(chunk)
            copy.write(chunk)
    return digest.hexdigest(), size


def tracked_blobs(root):
    """Yield repo-relative paths and blob IDs from the index, even in a shallow checkout."""
    index = subprocess.run(["git", "-C", root, "ls-files", "--stage", "-z"], capture_output=True, text=True,
                           check=True).stdout
    for line in index.split("\0"):
        if line:
            metadata, path = line.split("\t", 1)
            _, blob, _ = metadata.split()
            yield path, blob


def check_tree(root="."):
    """Problems a hosted check can find without the store: a list of strings.

    No new over-limit layout is tracked (raw, compressed, split or through
    LFS). Each stored one has its manifest entry, verification and summary.
    Neither test store supplies custody evidence.
    """
    problems, stored = [], {}
    attributes = subprocess.run(["git", "-C", root, "grep", "-l", "filter=lfs", "--", "*.gitattributes"],
                                capture_output=True, text=True).stdout.split()
    problems += [f"{path}: Git LFS is not used for large files" for path in attributes]
    names, git_streams, candidates = {}, {}, []
    for path, blob in tracked_blobs(root):
        record, name = os.path.split(path)
        names.setdefault(record, set()).add(name)
        if HISTORICAL_GDS.get(path) == blob:
            continue  # Only these exact files are exempt from the size and duplicate checks.
        if path in HISTORICAL_GDS:
            problems.append(f"{path}: the historical GDS blob has changed")
        lower = name.lower()
        stream = lower.endswith((".gds", ".gds.gz"))
        unexpected = record.startswith("layout/records/") and name not in (GDS, GDS_GZ)
        part = re.search(r"(?:^|[._-])part[._-]?\d+\.gds(?:\.gz)?$", lower)
        if ".gds" in lower and name not in STORE_SIDECARS and (not stream or unexpected or part):
            problems.append(f"{path}: unexpected GDS filename. Do not split the stream.")
        candidates.append((path, stream))

    for record, files in sorted(names.items()):
        here = os.path.join(root, record)
        meta = read_json(os.path.join(here, "run.json")) if "run.json" in files else {}
        run = meta.get("layout_custody") or {}
        artifacts = meta.get("artifact_sha256") or {}
        if files & STORE_SIDECARS or run.get("held") == "store" or GDS in artifacts:
            try:
                if MANIFEST not in files:
                    raise CustodyError(f"stored layout requires a tracked {MANIFEST}")
                entry = manifest_entry(os.path.join(here, MANIFEST), f"{record}/{GDS}")
                if entry["size"] <= LIMIT_BYTES:
                    raise CustodyError("a stream at or below the limit stays in Git")
                for owner in TEST_STORE_OWNERS:
                    if f"/{owner}/" in entry["uri"]:
                        raise CustodyError(f"test store {owner} cannot establish custody")
                missing = sorted({VERIFICATION, SUMMARY, "run.json"} - files)
                if missing:
                    raise CustodyError(f"not tracked beside the manifest: {', '.join(missing)}")
                store_verified(read_json(os.path.join(here, VERIFICATION)), f"{record}/{MANIFEST}", entry)
                summary = read_json(os.path.join(here, SUMMARY))
                absent = [k for k in SUMMARY_KEYS if summary.get(k) in (None, "", [], {})]
                if absent or any(summary[k] != entry[k] for k in ("name", "sha256", "size", "media_type")):
                    raise CustodyError(f"{SUMMARY} is incomplete or describes another stream: {absent}")
                if (run.get("held"), run.get("sha256")) != ("store", entry["sha256"]):
                    raise CustodyError("run.json does not record this stored stream")
                release = read_json(os.path.join(here, RELEASE))
                if RELEASE in files and (release.get("sha256") != entry["sha256"]
                                         or not str(release.get("url", "")).startswith("https://")):
                    raise CustodyError(f"{RELEASE} needs an https url and the manifest entry's sha256")
                stored[entry["sha256"]] = (entry["size"], record)
            except CustodyError as exc:
                problems.append(f"{record}: {exc}")
            if files & {GDS, GDS_GZ}:
                problems.append(f"{record}: the stored stream is tracked in Git as well")
        elif GDS in files:
            problems.append(f"{record}/{GDS}: a raw stream is tracked; records hold {GDS_GZ} or a manifest")
        elif GDS_GZ in files:
            git_streams[os.path.join(record, GDS_GZ)] = run
        elif run.get("held") == "git" or GDS_GZ in artifacts:
            problems.append(f"{record}: Git custody requires a tracked {GDS_GZ}")
    # Measure every GDS as produced, even before the first stored record.
    # Also look for copies of stored bytes under unrelated filenames.
    sizes = {size for size, _ in stored.values()}
    for path, stream in candidates:
        full = os.path.join(root, path)
        possible_copy = (stored and os.path.isfile(full)
                         and (path.lower().endswith(".gz") or os.path.getsize(full) in sizes))
        if not (stream or possible_copy):
            continue
        digest, size = uncompressed_sha256(full)
        if stream and size > LIMIT_BYTES:
            problems.append(f"{path}: {size} bytes as produced is over the {LIMIT_BYTES}-byte "
                            "limit; compression does not make it committable")
        elif path in git_streams:
            run = git_streams[path]
            if (run.get("held"), run.get("raw_bytes"), run.get("raw_sha256")) != ("git", size, digest):
                problems.append(f"{path}: run.json does not record the tracked stream's size as produced")
        if digest in stored:
            problems.append(f"{path}: tracked bytes of the stored stream of {stored[digest][1]}")
    return problems


def preflight():
    """Why an over-limit stream could not be held from here, or None.

    Every routed stream so far is over the limit (the 1 x 1 smoke stream is
    7 MB), so a long run asks first. The artifact client uploads and verifies
    a probe against a loopback store (local_store.py) with the commands
    store() runs, and the report is held to the same check. That shows the
    client can produce the evidence; it does not show the fleet store answers.
    """
    if not os.environ.get("KLT_ARTIFACT_BROKER"):
        return "KLT_ARTIFACT_BROKER is not set: the artifact store cannot be reached from here"
    # klt names the object's repository from KLT_ARTIFACT_REPO, else the origin remote.
    if not os.environ.get("KLT_ARTIFACT_REPO") and subprocess.run(
            ["git", "remote", "get-url", "origin"], capture_output=True).returncode != 0:
        return ("KLT_ARTIFACT_REPO is not set and this tree has no origin remote (a batch job's source "
                "tarball has none): klt cannot name the repository the stream belongs to")
    from local_store import LocalStore

    klt = artifact_klt()
    with tempfile.TemporaryDirectory() as tmp, LocalStore(Path(tmp, "store")) as loopback:
        probe, manifest = os.path.join(tmp, "probe.gds"), os.path.join(tmp, MANIFEST)
        Path(probe).write_bytes(b"\x00\x06\x00\x02probe")
        common = ("--broker", loopback.url, "--format", "json")
        try:
            put = run_klt(klt, [], "artifact", "put", probe, "--name", "probe/" + GDS, "--repo", "probe/probe",
                          "--media-type", MEDIA_TYPE, "--manifest", manifest, *common)
            entry = manifest_entry(manifest, "probe/" + GDS)
            verify = run_klt(klt, [], "artifact", "verify", f"{manifest}#probe/{GDS}", *common)
            store_verified(json.loads(verify.stdout or "null"), manifest, entry)
        except (CustodyError, ValueError, RecursionError) as exc:
            detail = (put.stderr if "put" in locals() and put.returncode else "").strip()[-300:]
            return (f"the artifact client ({' '.join(klt)}) cannot produce store verification evidence: "
                    f"{exc}{'; ' + detail if detail else ''} (set KLT_ARTIFACT to a klt at or after ea83103c)")
    return None


def main(argv):
    command, args = (argv[0] if argv else None), argv[1:]
    try:
        if command == "fetch" and len(args) == 1:
            print(fetch_input(args[0]))
        elif command == "check-regenerated" and len(args) == 2:
            what, recorded, again = check_regenerated(*args)
            if recorded != again:
                sys.exit(f"layout_custody: the regenerated stream does not match {what}: "
                         f"{again} is not {recorded}")
            print(f"regenerated stream matches {what}: {recorded}")
        elif command == "check-release-asset" and len(args) in (2, 3):
            entry = stored_entry(args[0])
            if entry is None:
                raise CustodyError(f"{args[0]} holds no stored layout: no {MANIFEST}")
            out = args[2] if len(args) == 3 else None
            digest, size = uncompressed_sha256(args[1], out)
            if (digest, size) != (entry["sha256"], entry["size"]):
                if out:
                    os.unlink(out)  # never leave bytes that are not the stream
                sys.exit(f"layout_custody: {args[1]} is not {entry['name']}: uncompressed sha256 "
                         f"{digest} ({size} bytes), the manifest entry has {entry['sha256']} "
                         f"({entry['size']} bytes)")
            print(f"uncompressed sha256 {digest} ({size} bytes) matches the manifest entry {entry['name']}")
        elif command == "check-tree" and not args:
            problems = check_tree()
            if problems:
                sys.exit("layout_custody: " + "\nlayout_custody: ".join(problems))
            print("No new over-limit layout is tracked. Each stored layout has its manifest, verification and summary.")
        elif command == "preflight" and not args:
            problem = preflight()
            if problem:
                sys.exit(f"layout_custody: {problem}")
            print("the artifact client and broker setting can hold an over-limit stream")
        else:
            sys.exit(__doc__.split("\n\n")[1])
    except CustodyError as exc:
        sys.exit(f"layout_custody: {exc}")


if __name__ == "__main__":
    main(sys.argv[1:])
