#!/usr/bin/env python3
"""A store-held layout earns T1 item 2 offline, from committed evidence (issue #212).

    python3 layout/flow/tests/test-store-grade.py      # klt (the signoff pin) on PATH, or KLT

The pinned klt with a temporary record and a loopback store
(layout/flow/local_store.py) in place of the fleet broker. Nothing is
uploaded anywhere, and no record, envelope or report of this repository is
touched. Run by the `grade` job of .github/workflows/signoff.yml, which
installs the pin.

The stream is the smallest tracked one, the 1 x 1 smoke route: 7,010,934
bytes as produced, so over the limit although it compresses to 538 kB.

1. write-merge-record.py holds it through `klt artifact put` and a
   store-backed `klt artifact verify`; `klt artifact get` brings the bytes
   back for `klt signoff --attest 2`, at the path the manifest entry names.
2. The envelope, the manifest, the verification report and a block manifest
   are committed; the stream is not. A clean clone, with no GDS and no broker
   configured, grades item 2 `met`: `layout_read: false`, both
   `input_verified` fields null, twice with identical output, and the store
   is not contacted. The fixture is not custody evidence, and
   `layout_custody.py check-tree` rejects both this record and a second
   record written with tests/stub_artifact_klt.py in the same clone.
3. The same clone grades item 2 `unmet` when the verification is a --local
   report, a report without the mode and URI (a klt before ea83103c), a
   `missing` row, a row for another name or another digest, when only the
   manifest or only the summary is cited, when the block pins another digest,
   and when item 3 cites a DRC report on another stream.
4. With `--artifact-manifest` the grader fetches: `input_verified: true` while
   the store has the stream, `unmet` once it has lost it.
5. A refused upload, a stream the store loses and one it corrupts each leave
   `did_not_finish` with custody-failure.json, and regeneration is compared
   with the manifest entry: one changed byte fails.

ASAP7 is a predictive PDK; nothing here is fabricated or measured.
"""
import gzip
import json
import os
import shlex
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
from local_store import LocalStore  # noqa: E402

KLT = shlex.split(os.environ.get("KLT", "klt"))
SMOKE = REPO / "layout/records/2026-12-25-workdir-smoke-asap7-n1/npu_top.gds.gz"
OTHER_DRC = "layout/tool-scaling/2027-01-01-drc-8x8-flat-2.report.json"
BLOCK = "manifests/block.json"
ENVELOPE = "manifests/attestations/item-2.json"


def run(argv, cwd, env, ok=(0,)):
    done = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True, timeout=900)
    assert done.returncode in ok, (argv, done.returncode, done.stdout[-2000:], done.stderr[-2000:])
    return done


def main():
    version = subprocess.run([*KLT, "--version"], capture_output=True, text=True, check=True).stdout.strip()
    with tempfile.TemporaryDirectory() as tmp, LocalStore(Path(tmp) / "store") as store:
        tmp = Path(tmp)
        repo, work = tmp / "repo", tmp / "work"
        online = {**os.environ, "KLT_ARTIFACT": shlex.join(KLT), "KLT_ARTIFACT_BROKER": store.url,
                  "KLT_ARTIFACT_REPO": "2AMLogic/asap7-npu"}
        offline = {k: v for k, v in online.items() if not k.startswith("KLT_ARTIFACT")}
        git = ["git", "-c", "user.name=test", "-c", "user.email=test@example.invalid"]

        (repo / "layout/records/route").mkdir(parents=True)
        (repo / "layout/records/route/request.json").write_text("{}\n")
        (repo / ".gitignore").write_text("layout/records/*/npu_top.gds\n")
        run([*git, "init", "-q"], repo, offline)

        def merge_record(date, faults=(), env=online):
            """write-merge-record.py for a DEF replay that wrote the smoke stream."""
            shutil.rmtree(work, ignore_errors=True)
            (work / "stage").mkdir(parents=True)
            with gzip.open(SMOKE, "rb") as packed, open(work / "stage/npu_top_from_def.gds", "wb") as raw:
                shutil.copyfileobj(packed, raw)
            (work / "report.json").write_text(json.dumps({"status": "ok", "gds_path": {"path": None}}))
            (work / "npu_top.def").write_text("DESIGN npu_top ;\n")
            (work / "request-overrides.json").write_text("{}")
            out = f"layout/records/{date}-from-def-asap7-n1"
            (repo / out).mkdir()
            store.faults = set(faults)
            done = run([sys.executable, "-I", str(FLOW / "write-merge-record.py"), str(work), out, "0",
                        "2027-01-01T00:00:00Z", "2027-01-01T00:10:00Z", "1 1 1", "1 1 1",
                        "layout/records/route", "0" * 64, "1" * 64, version, "600"], repo, env)
            store.faults = set()
            return out, json.loads((repo / out / "run.json").read_text()), done

        # 1. the writer holds the stream with the real client
        record, meta, _ = merge_record("2027-01-01")
        raw = work / "stage/npu_top_from_def.gds"
        digest, size = custody.sha256(str(raw)), raw.stat().st_size
        assert size == 7_010_934 > custody.LIMIT_BYTES, size
        name, manifest, report = (f"{record}/{n}" for n in (custody.GDS, custody.MANIFEST, custody.VERIFICATION))
        assert meta["outcome"] == "finished" and meta["artifact_sha256"] == {custody.GDS: digest}, meta
        assert meta["layout_custody"]["held"] == "store" and meta["layout_custody"]["name"] == name, meta
        (entry,) = json.loads((repo / manifest).read_text())["entries"]
        assert (entry["name"], entry["sha256"], entry["size"], entry["media_type"]) == (
            name, digest, size, custody.MEDIA_TYPE), entry
        verified = json.loads((repo / report).read_text())
        assert verified["mode"] == "store" and verified["manifest"] == manifest, verified
        assert verified["entries"] == [{"sha256": digest, "name": name, "size": size, "uri": entry["uri"],
                                        "status": "ok"}], verified
        summary = json.loads((repo / record / custody.SUMMARY).read_text())
        assert all(summary.get(key) for key in custody.SUMMARY_KEYS), summary
        assert not (repo / record / custody.GDS_GZ).exists() and not (repo / name).exists()

        # a second revision: its own manifest, the same object in the store
        second, meta2, _ = merge_record("2027-01-02")
        assert meta2["outcome"] == "finished", meta2
        assert json.loads((repo / second / custody.MANIFEST).read_text())["entries"][0]["name"] \
            == f"{second}/{custody.GDS}"
        assert json.loads((repo / manifest).read_text())["entries"] == [entry]

        # 5. failures with the real client: diagnostics, no claim
        for date, fault, reason in (("2027-01-03", "refuse_put", "klt artifact put exited 1"),
                                    ("2027-01-04", "lose", "klt artifact verify exited 3"),
                                    ("2027-01-05", "corrupt", "klt artifact verify exited 3")):
            failed, bad, done = merge_record(date, faults=(fault,))
            assert bad["outcome"] == "did_not_finish" and bad["artifact_sha256"] == {}, (fault, bad)
            assert bad["layout_custody"]["held"] == "none" and reason in bad["layout_custody"]["reason"], (fault, bad)
            assert "the GDS is not held" in done.stderr, done.stderr
            assert not list((repo / failed).glob("npu_top.gds*")), list((repo / failed).iterdir())
            failure = json.loads((repo / failed / custody.FAILURE).read_text())
            assert failure["steps"] and str(tmp) not in json.dumps(failure), failure
            shutil.rmtree(repo / failed)
        shutil.rmtree(repo / second)

        # The directory-backed stub also emits an "ok" store report. Commit
        # that writer's output alongside the loopback record for the CI gate.
        stub, stub_meta, _ = merge_record("2027-01-06", env={
            **offline, "KLT_ARTIFACT": str(HERE / "stub_artifact_klt.py"), "STUB_STORE": str(tmp / "stub"),
            "STUB_STORE_FAULT": ""})
        assert stub_meta["outcome"] == "finished" and stub_meta["layout_custody"]["held"] == "store", stub_meta

        # regeneration is compared with the manifest entry, offline
        regen = [sys.executable, "-I", str(FLOW / "layout_custody.py"), "check-regenerated", record, str(raw)]
        run(regen, repo, offline)
        with open(raw, "r+b") as fh:
            fh.seek(-1, os.SEEK_END)
            last = fh.read(1)
            fh.seek(-1, os.SEEK_END)
            fh.write(bytes([last[0] ^ 1]))
        assert "does not match" in run(regen, repo, offline, ok=(1,)).stderr

        # the bytes come back through `klt artifact get`, to the path the entry names, for the attestation
        fetched = run([sys.executable, "-I", str(FLOW / "layout_custody.py"), "fetch", name], repo, online)
        assert fetched.stdout.strip() == name and custody.sha256(str(repo / name)) == digest
        (repo / "manifests/attestations").mkdir(parents=True)
        attest = [*KLT, "signoff", "--attest", "2", "--input", name]
        run([*attest, "-o", ENVELOPE, "--format", "json"], repo, offline)
        assert json.loads(run([*attest, "--check", ENVELOPE, "--format", "json"], repo, offline).stdout)["status"] == "match"
        envelope = json.loads((repo / ENVELOPE).read_text())
        assert envelope["provenance"]["input"] == {"path": {"path": name, "scope": "repo"},
                                                   "content_hash": f"sha256:{digest}"}, envelope["provenance"]

        def block(**changes):
            spec = {"file": ENVELOPE, "content_hash": f"sha256:{digest}", "artifact_manifest": manifest,
                    "artifact_verification": report, **changes}
            return {"block": "asap7-npu-store-fixture", "kind": "digital",
                    "evidence": {"2": {k: v for k, v in spec.items() if v is not None}}}

        (repo / BLOCK).write_text(json.dumps(block(), indent=2) + "\n")
        shutil.copy(REPO / OTHER_DRC, repo / "other-drc.report.json")
        run([*git, "add", "-A"], repo, offline)
        run([*git, "commit", "-qm", "layout evidence"], repo, offline)
        tracked = run([*git, "ls-files"], repo, offline).stdout.split()
        assert name not in tracked and {manifest, report, ENVELOPE, BLOCK, f"{record}/{custody.SUMMARY}"} <= set(tracked)

        # 2. a clean clone: no GDS, no broker, and the store is not asked
        clone = tmp / "clean"
        run([*git, "clone", "-q", str(repo), str(clone)], tmp, offline)
        assert not (clone / name).exists()
        # Both test stores must be refused by the repository gate even though
        # the pinned grader accepts store reports offline.
        hosted = run([sys.executable, "-I", str(FLOW / "layout_custody.py"), "check-tree"], clone, offline, ok=(1,))
        assert hosted.stderr.splitlines() == [
            f"layout_custody: {path}: test store {owner} cannot establish custody"
            for path, owner in ((record, "loopback__not-custody"), (stub, "stub__repo"))
        ], hosted.stderr

        def grade(*extra, env=offline):
            done = run([*KLT, "signoff", "--manifest", BLOCK, *extra, "--format", "json"], clone, env, ok=(3,))
            return done.stdout, next(i for i in json.loads(done.stdout)["items"] if i["id"] == 2)

        asked = store.requests
        first, item = grade()
        assert grade()[0] == first, "two offline grades differ"
        assert store.requests == asked, "offline grading contacted the store"
        assert item["status"] == "met" and item["reason"] is None, item
        citation = item["citation"]
        assert citation["content_hash_basis"] == "artifact_verification", citation
        assert citation["input_verified"] is None and citation["artifact_binding"]["input_verified"] is None, citation
        assert citation["artifact_verification"] == {
            "mode": "store", "manifest": manifest, "report": report, "name": name, "uri": entry["uri"],
            "size": size, "sha256": digest, "status": "ok", "layout_read": False}, citation
        # an untracked rebuild at the path does not change the offline grade's basis
        shutil.copy(repo / name, clone / name)
        assert grade()[1]["citation"]["input_verified"] is None
        (clone / name).unlink()

        # 3. evidence that does not establish custody leaves the item unmet
        def unmet(label, reasons, files=None, **changes):
            for path, edit in (files or {}).items():
                data = json.loads((clone / path).read_text())
                edit(data)
                (clone / path).write_text(json.dumps(data, indent=2) + "\n")
            spec = block(**{k: v for k, v in changes.items() if k != "evidence"})
            spec["evidence"].update(changes.get("evidence", {}))
            (clone / BLOCK).write_text(json.dumps(spec, indent=2) + "\n")
            run([*git, "add", "-A"], clone, offline)
            row = grade()[1]
            assert row["status"] == "unmet" and row["reason"] in reasons and row["citation"] is None, (label, row)
            print(f"unmet / {row['reason']}: {label}")
            run([*git, "reset", "-q", "--hard", "HEAD"], clone, offline)
            return row["reason"]

        def rows(edit):
            return {report: lambda data: edit(data, data["entries"][0])}

        gone = ("artifact_unavailable",)
        unmet("a --local report", gone, rows(lambda data, row: data.update(mode="local")))
        unmet("a failed report with an ok row", gone, rows(lambda data, row: data.update(status="failed", failed_count=1)))
        unmet("non-list verification entries", gone, rows(lambda data, row: data.update(entries=1)))
        unmet("a report without mode and URI", gone, rows(lambda data, row: (data.pop("mode"), row.pop("uri"))))
        unmet("a missing row", gone, rows(lambda data, row: (data.update(status="failed", failed_count=1),
                                                            row.update(status="missing"))))
        unmet("a row for another name", gone, rows(lambda data, row: row.update(name=f"{second}/{custody.GDS}")))
        unmet("a row for another digest", gone, rows(lambda data, row: row.update(sha256="0" * 64)))
        unmet("a row for another size", gone, rows(lambda data, row: row.update(size=size + 1)))
        unmet("the manifest alone", gone, artifact_verification=None)
        unmet("the summary in place of the verification", gone,
              artifact_verification=f"{record}/{custody.SUMMARY}")
        unmet("neither manifest nor verification: an absent stream", ("unverifiable_provenance",),
              artifact_manifest=None, artifact_verification=None)
        unmet("a block that pins another digest", ("stale_evidence",), content_hash="sha256:" + "0" * 64)
        other = json.loads((REPO / OTHER_DRC).read_text())["provenance"]["input"]["content_hash"]
        assert other != f"sha256:{digest}"
        reason = unmet("a DRC report on another stream", ("layout_stream_mismatch",),
                       evidence={"3": {"file": "other-drc.report.json", "content_hash": other}})
        assert reason == "layout_stream_mismatch"
        assert grade()[0] == first, "the clone did not return to the committed evidence"

        # 4. a fresh fetch, where the store is reachable
        live = grade("--artifact-manifest", manifest, env=online)[1]
        assert live["status"] == "met" and live["citation"]["input_verified"] is True, live
        assert live["citation"]["artifact_binding"]["input_verified"] is True, live
        store.faults = {"lose"}
        lost = grade("--artifact-manifest", manifest, env=online)[1]
        assert lost["status"] == "unmet" and lost["reason"] == "artifact_unavailable", lost
    print(f"test-store-grade: all checks passed with {version}")


if __name__ == "__main__":
    main()
