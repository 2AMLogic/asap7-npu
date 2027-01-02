#!/usr/bin/env python3
"""A stand-in for the `klt artifact` verbs over a directory, for tests that run without klt.

    STUB_STORE=<dir> stub_artifact_klt.py artifact put|verify|get ...

It prints what klt at ea83103c prints for the calls layout_custody.py makes;
test-store-grade.py holds the real client to the same flow against
local_store.py. Each call is appended to $STUB_STORE/calls.jsonl.
STUB_STORE_FAULT names one departure: `put_refused`, `verify_missing`,
`verify_local` (the report of a --local run), `verify_old` (the report of a
klt before ea83103c: no mode, no URI), `verify_other` (an `ok` row for other
bytes), `verify_failed` (failed report with an ok row), `verify_malformed`
(non-list entries), `get_missing`, `get_corrupt` (bytes that do not re-hash,
written anyway, as no client should).
"""
import hashlib
import json
import os
import sys
from pathlib import Path


def main(argv):
    assert argv[0] == "artifact", argv
    verb, args = argv[1], argv[2:]
    store, fault = Path(os.environ["STUB_STORE"]), os.environ.get("STUB_STORE_FAULT", "")
    store.mkdir(parents=True, exist_ok=True)
    with open(store / "calls.jsonl", "a") as log:
        log.write(json.dumps(argv) + "\n")

    def option(name):
        return args[args.index(name) + 1] if name in args else None

    def selected(ref):
        manifest, _, selector = ref.partition("#")
        entries = json.loads(Path(manifest).read_text())["entries"]
        return manifest, [e for e in entries if not selector or selector in (e["name"], e["sha256"])]

    if verb == "put":
        if fault == "put_refused":
            sys.exit("klt artifact put: artifact broker refused put (HTTP 403): not_granted")
        data = Path(args[0]).read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        (store / digest).write_bytes(data)
        entry = {"sha256": digest, "size": len(data), "kind": "evidence",
                 "producer": {"tool": "klt", "version": "stub", "loom.repo": "stub/repo", "commit": None},
                 "uri": f"artifact:evidence/stub__repo/{digest[:2]}/{digest}",
                 "name": option("--name"), "media_type": option("--media-type")}
        Path(option("--manifest")).write_text(json.dumps({"schema_version": 1, "entries": [entry]}, indent=2) + "\n")
        print(json.dumps({"schema_version": 1, "status": "stored", "manifest": option("--manifest"),
                          "entries": [entry], "merge": {"appended": 1, "restamped": 0}}))
    elif verb == "verify":
        manifest, entries = selected(args[0])
        rows = []
        for entry in entries:
            held = store / entry["sha256"]
            status = "ok" if held.is_file() and fault != "verify_missing" else "missing"
            row = {"sha256": entry["sha256"], "name": entry["name"], "size": entry["size"],
                   "uri": entry["uri"], "status": status}
            if fault == "verify_old":
                del row["uri"]
            if fault == "verify_other":
                row["sha256"] = hashlib.sha256(b"other bytes").hexdigest()
            rows.append(row)
        failed = sum(row["status"] != "ok" for row in rows)
        report = {"schema_version": 1, "manifest": manifest, "status": "failed" if failed else "ok",
                  "mode": "local" if fault == "verify_local" else "store",
                  "entry_count": len(rows), "failed_count": failed, "entries": rows}
        if fault == "verify_old":
            del report["mode"]
        # A zero exit code cannot turn a failed or malformed report into evidence.
        if fault == "verify_failed":
            report.update(status="failed", failed_count=1)
        if fault == "verify_malformed":
            report["entries"] = 1
        print(json.dumps(report, indent=2))
        sys.exit(3 if failed else 0)
    elif verb == "get":
        _, (entry,) = selected(args[0])
        held, out = store / entry["sha256"], Path(option("-o"))
        if fault == "get_missing" or not held.is_file():
            sys.exit("klt artifact get: artifact broker refused get (HTTP 404): not_found")
        data = bytearray(held.read_bytes())
        if fault == "get_corrupt":
            data[-1] ^= 1
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(bytes(data))
        print(f"verified {entry['sha256']}  {len(data)} bytes -> {out}")
    else:
        sys.exit(f"stub klt: unsupported artifact verb {verb}")


if __name__ == "__main__":
    main(sys.argv[1:])
