#!/usr/bin/env python3
"""A loopback artifact broker over a directory, for the custody probe and the tests.

It answers the wire contract of `klt artifact` (`POST /v1/put|get|stat`, then
the upload or download at the URL it hands out), so a klt client can be shown
to upload, verify and fetch without the fleet broker. It is never a custody
store: a verification report made against it is a probe or a test fixture,
not evidence that the fleet store holds a layout.

So that such a report cannot pass for evidence, every key it answers is under
`evidence/loopback__not-custody/`, whatever repository was asked for. klt
copies the key into the manifest entry's `uri` and the verify row, and
`layout_custody.py check-tree` refuses a committed record that carries it.
(klt after ea83103c ships `klt artifact test-store`, whose reports are marked
`mode: "test_store"` and refused by `klt signoff`. The fixture that must grade
`met`, tests/test-store-grade.py, needs a `mode: "store"` report, so it uses
this one, in a temporary directory.)

`requests` counts the answers it has given, so a test can show that a step
made none. `faults` changes its answers: `refuse_put` (403 on put), `lose` (a stored
object is gone by the time it is read) and `corrupt` (a download has one byte
changed).
"""
import http.server
import json
import threading
from pathlib import Path


# The repository segment of every key: not a repository, and not custody.
KEY_OWNER = "loopback__not-custody"


class LocalStore:
    def __init__(self, directory, faults=()):
        self.directory, self.faults, self.requests = Path(directory), set(faults), 0
        handler = type("Handler", (_Handler,), {"store": self})
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()

    def path(self, key):
        return self.directory / key.replace("/", "__")


class _Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def answer(self, status, body, json_body=True):
        self.store.requests += 1
        data = json.dumps(body).encode() if json_body else body
        self.send_response(status)
        self.send_header("Content-Type", "application/json" if json_body else "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        store, op = self.store, self.path.rsplit("/", 1)[-1]
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        digest = body["sha256"]
        key = f"{body['kind']}/{KEY_OWNER}/{digest[:2]}/{digest}"
        held = store.path(key)
        exists = held.is_file() and "lose" not in store.faults
        url = f"{store.url}/object/{key}"
        if op == "put" and "refuse_put" in store.faults:
            self.answer(403, {"error": "not_granted", "message": "the loopback store refuses this put"})
        elif op == "put":
            self.answer(200, {"key": key, "exists": True} if held.is_file() else
                        {"key": key, "exists": False, "url": url, "method": "PUT", "headers": {}})
        elif op == "stat":
            self.answer(200, {"key": key, "exists": exists, "size": held.stat().st_size if exists else None})
        elif op == "get" and exists:
            self.answer(200, {"key": key, "url": url, "method": "GET", "headers": {}})
        else:
            self.answer(404, {"error": "not_found", "message": "no such object"})

    def do_PUT(self):
        held = self.store.path(self.path.split("/object/", 1)[1])
        held.parent.mkdir(parents=True, exist_ok=True)
        held.write_bytes(self.rfile.read(int(self.headers["Content-Length"])))
        self.answer(200, {})

    def do_GET(self):
        data = bytearray(self.store.path(self.path.split("/object/", 1)[1]).read_bytes())
        if "corrupt" in self.store.faults:
            data[-1] ^= 1
        self.answer(200, bytes(data), json_body=False)
