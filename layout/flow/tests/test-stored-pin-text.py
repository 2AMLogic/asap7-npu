#!/usr/bin/env python3
"""The pin readback on a stream held in the artifact store (issue #212).

    python -I layout/flow/tests/test-stored-pin-text.py [RECORD]

RECORD (default: the record of the stream attested for T1 item 2) is a record
tracked in Git. In a temporary tree this builds the record the same stream
would have had under the fleet rule on large generated files: its raw bytes,
which are over the limit, go through layout_custody.hold() to a stand-in store
(tests/stub_artifact_klt.py) and the record keeps a manifest entry instead of
the stream. test-record-pin-text.py then runs on that record.

Pinned, on bytes verified against the manifest entry:

1. fetched with `klt artifact get`, the comparison passes and prints the same
   per-layer lines as on the tracked stream;
2. the negative control flow-tests.yml runs on the December 28 stream holds
   here too: with the M4/M5/M6 pin-text mappings removed from the map the run
   fails and names the layers, so a stored stream does not hide missing names;
3. a copy that is not the stream (one byte changed), a stream missing from the
   store, and no store at all each fail before the comparison starts;
4. a copy handed over with --gds, as the release asset is where the store is
   not reachable, is held to the same manifest entry.

Requires the KLayout Python module, as test-record-pin-text.py does. Nothing
is uploaded anywhere. ASAP7 is a predictive PDK.
"""
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FLOW = HERE.parent
REPO = FLOW.parents[1]
sys.path.insert(0, str(FLOW))
import layout_custody as custody  # noqa: E402

PIN_TEXT = HERE / "test-record-pin-text.py"
STUB = HERE / "stub_artifact_klt.py"


def main():
    source = Path(sys.argv[1] if len(sys.argv) > 1 else
                  os.path.dirname(json.loads((REPO / "manifests/attestations/item-2.json").read_text())["source"]))
    source = source if source.is_absolute() else REPO / source
    run = json.loads((source / "run.json").read_text())
    def_gz = source / "npu_top.def.gz"
    if not def_gz.exists():
        def_gz = source.parent / os.path.basename(run["def_record"].rstrip("/")) / "npu_top.def.gz"

    with tempfile.TemporaryDirectory() as tmp:
        root, store = Path(tmp) / "repo", Path(tmp) / "store"
        record = root / "layout/records" / source.name
        record.mkdir(parents=True)
        (record / "npu_top.def.gz").symlink_to(def_gz)
        produced = Path(tmp) / "produced.gds"
        with gzip.open(source / "npu_top.gds.gz", "rb") as packed, open(produced, "wb") as raw:
            shutil.copyfileobj(packed, raw)
        assert produced.stat().st_size > custody.LIMIT_BYTES, "the stream is not over the limit as produced"
        base = {**os.environ, "KLT_ARTIFACT": str(STUB), "STUB_STORE": str(store)}
        base.pop("STUB_STORE_FAULT", None)
        os.environ.update(base)
        os.chdir(root)
        name, digest, block = custody.hold(str(produced), f"layout/records/{source.name}", {
            "design_revision": {"record": source.name}, "pins": {"tools": {}, "pdk": {}},
            "command": {"runner": "test-stored-pin-text.py"}})
        assert (name, block["held"]) == (custody.GDS, "store"), block
        (record / "run.json").write_text(json.dumps({**run, "artifact_sha256": {name: digest}, "layout_custody": block}))
        assert not (record / custody.GDS_GZ).exists() and not (record / custody.GDS).exists()
        os.chdir(HERE)
        incomplete = Path(tmp) / "incomplete.map"
        incomplete.write_text(re.sub(r"(?m)^NAME M[456]/PIN .*\n", "", (FLOW / "asap7.map").read_text()))

        def readback(target, *args, **variables):
            return subprocess.run([sys.executable, "-I", str(PIN_TEXT), str(target), *args],
                                  capture_output=True, text=True, env={**base, **variables}, timeout=900)

        def layers(result):
            return [line for line in result.stdout.splitlines() if not line.startswith("record:")]

        # 3. nothing to read: the store has lost the stream, or there is no client
        local = record / custody.GDS
        for variables, message in (({"STUB_STORE_FAULT": "get_missing"}, "klt artifact get exited 1"),
                                   ({"STUB_STORE_FAULT": "get_corrupt"}, "do not re-hash to the manifest entry"),
                                   ({"KLT_ARTIFACT": str(Path(tmp) / "no-klt")}, "cannot run")):
            for extra in ((), (str(incomplete),)):
                result = readback(record, *extra, **variables)
                assert result.returncode != 0 and result.stderr.startswith("FAIL: ") and message in result.stderr, result
                assert "top cell" not in result.stdout and not local.exists(), result

        # 1. fetched and verified, the stored stream reads as the tracked one does
        tracked, stored = readback(source), readback(record)
        assert tracked.returncode == 0 and tracked.stdout.endswith("PASS\n"), tracked
        assert stored.returncode == 0 and layers(stored) == layers(tracked), (stored, tracked.stdout)
        assert f"verified against the manifest entry sha256 {digest}" in stored.stdout, stored.stdout
        assert local.stat().st_size == produced.stat().st_size

        # 2. the negative control, on those verified bytes
        control = readback(record, str(incomplete))
        assert control.returncode != 0, control
        assert control.stderr.strip() == "FAIL: missing NAME mapping for DEF pin layers: M4, M5, M6", control.stderr
        assert f"manifest entry sha256 {digest}" in control.stdout, control.stdout

        # 3. one byte changed in the local copy: refused before the comparison, with either map
        with open(local, "r+b") as fh:
            fh.seek(-1, os.SEEK_END)
            last = fh.read(1)
            fh.seek(-1, os.SEEK_END)
            fh.write(bytes([last[0] ^ 1]))
        for extra in ((), (str(incomplete),)):
            result = readback(record, *extra)
            assert result.returncode != 0 and "do not re-hash to the manifest entry" in result.stderr, result
            assert "top cell" not in result.stdout and "missing NAME" not in result.stderr, result
        local.unlink()

        # 4. a copy handed over where the store is not reachable
        offline = {"KLT_ARTIFACT": str(Path(tmp) / "no-klt")}
        given = readback(record, "--gds", str(produced), **offline)
        assert given.returncode == 0 and layers(given) == layers(tracked), given
        assert readback(record, str(incomplete), "--gds", str(produced), **offline).returncode != 0
        with open(produced, "r+b") as fh:
            fh.write(b"\x01")
        wrong = readback(record, "--gds", str(produced), **offline)
        assert wrong.returncode != 0 and "do not re-hash to the manifest entry" in wrong.stderr, wrong
    print(f"test-stored-pin-text: all checks passed on {source.name} as stored bytes")


if __name__ == "__main__":
    main()
