#!/usr/bin/env python3
"""layout_custody.py: where a record holds its GDS, and what reads it back.

    python3 -I layout/flow/tests/test-layout-custody.py

Plain asserts, standard library only, no klt: the artifact verbs are
tests/stub_artifact_klt.py over a directory standing in for the store, and
the records are temporary. Pinned:

1. The limit is the size as produced. A highly compressible stream of exactly
   5,000,000 bytes stays in Git, gzip-compressed; one byte more goes to the
   store whole, although it would compress to a few kilobytes.
2. A stored record keeps a manifest entry (`name` is the path the stream would
   have had in the tree, raw `sha256`, `media_type`), the store verification
   report and a summary; two revisions keep two manifests.
3. A refused upload, a failed verification, a --local report and the report of
   a klt before ea83103c each leave custody-failure.json and no manifest.
4. Readers get verified bytes or stop: fetched with `klt artifact get`,
   re-hashed here, and refused when missing, corrupt or another stream.
5. Regeneration is compared with the manifest entry's sha256 for a stored
   stream and with the tracked file for a Git record; one byte of difference
   fails either. A release asset is held to the uncompressed sha256.
6. check-tree finds incomplete custody records, GDS fragments, Git LFS,
   new oversized streams and copies of stored bytes. An unchanged historical
   gzip remains valid when a rerun stores identical bytes.

ASAP7 is a predictive PDK; nothing here is fabricated or measured.
"""
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FLOW = HERE.parent
sys.path.insert(0, str(FLOW))
import layout_custody as custody  # noqa: E402

LIMIT = custody.LIMIT_BYTES
DESCRIBE = {"design_revision": {"commit": "0123abcd"}, "pins": {"tools": {"klt": "stub"}, "pdk": {"name": "asap7"}},
            "command": {"runner": "layout/flow/run.sh"}}


def stream(size, fill=b"\0"):
    """A GDS-like stream of SIZE bytes that compresses to almost nothing."""
    return b"\x00\x06\x00\x02" + fill * (size - 4)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def cli(*args, **env):
    return subprocess.run([sys.executable, "-I", str(FLOW / "layout_custody.py"), *args],
                          capture_output=True, text=True, env={**os.environ, **env}, timeout=120)


def hold(root, name, data, **kwargs):
    record = root / "layout/records" / name
    record.mkdir(parents=True)
    src = root / "scratch.gds"
    src.write_bytes(data)
    held = custody.hold(str(src), str(record.relative_to(root)), DESCRIBE, **kwargs)
    (record / "run.json").write_text(json.dumps({"layout_custody": held[2], "artifact_sha256": {held[0]: held[1]}}))
    return record, held


def main():
    assert LIMIT == 5_000_000
    with tempfile.TemporaryDirectory() as tmp:
        root, store = Path(tmp) / "repo", Path(tmp) / "store"
        root.mkdir()
        os.chdir(root)
        os.environ.update(KLT_ARTIFACT=str(HERE / "stub_artifact_klt.py"), STUB_STORE=str(store))
        os.environ.pop("STUB_STORE_FAULT", None)

        # 1. at the limit: Git, compressed; the store is not called
        at = stream(LIMIT)
        record, (name, digest, block) = hold(root, "at-limit", at)
        archive = (record / custody.GDS_GZ).read_bytes()
        assert name == custody.GDS_GZ and digest == sha(archive) and gzip.decompress(archive) == at
        assert block == {"held": "git", "file": custody.GDS_GZ, "limit_bytes": LIMIT,
                         "raw_bytes": LIMIT, "raw_sha256": sha(at)}, block
        assert not store.exists() and sorted(p.name for p in record.iterdir()) == [custody.GDS_GZ, "run.json"]

        # one byte over: the store gets the original bytes, Git a manifest, a report and a summary
        over = stream(LIMIT + 1)
        assert len(gzip.compress(over)) < 10_000, "the over-limit fixture must be one compression would hide"
        first, (name, digest, block) = hold(root, "over-limit", over)
        logical = "layout/records/over-limit/npu_top.gds"
        assert (name, digest) == (custody.GDS, sha(over)) and (store / sha(over)).read_bytes() == over
        assert sorted(p.name for p in first.iterdir()) == [
            custody.MANIFEST, custody.SUMMARY, custody.VERIFICATION, "run.json"], sorted(first.iterdir())
        entry = json.loads((first / custody.MANIFEST).read_text())["entries"]
        assert len(entry) == 1 and (entry[0]["name"], entry[0]["sha256"], entry[0]["size"], entry[0]["media_type"]) == (
            logical, sha(over), LIMIT + 1, "application/x-gdsii"), entry
        report = json.loads((first / custody.VERIFICATION).read_text())
        assert report["mode"] == "store" and report["manifest"] == f"layout/records/over-limit/{custody.MANIFEST}"
        assert report["entries"] == [{"sha256": sha(over), "name": logical, "size": LIMIT + 1,
                                      "uri": entry[0]["uri"], "status": "ok"}], report
        summary = json.loads((first / custody.SUMMARY).read_text())
        assert all(summary.get(key) for key in custody.SUMMARY_KEYS), summary
        assert summary["design_revision"] == DESCRIBE["design_revision"] and summary["pins"] == DESCRIBE["pins"]
        assert summary["command"] == DESCRIBE["command"] and summary["predicted"] is True
        assert summary["checks"][0] == {"check": "artifact_store_verification", "status": "ok", "mode": "store",
                                        "report": custody.VERIFICATION}
        assert block["held"] == "store" and block["name"] == logical and block["sha256"] == sha(over), block

        # 2. a second revision keeps its own manifest; the first is untouched
        before = [(first / name).read_bytes() for name in (custody.MANIFEST, custody.VERIFICATION, custody.SUMMARY)]
        revised = stream(LIMIT + 1, b"\1")
        second, _ = hold(root, "over-limit-r2", revised)
        evidence = lambda: [(first / name).read_bytes()  # noqa: E731
                            for name in (custody.MANIFEST, custody.VERIFICATION, custody.SUMMARY)]
        assert evidence() == before
        names = [json.loads((r / custody.MANIFEST).read_text())["entries"][0]["name"] for r in (first, second)]
        assert names == [logical, "layout/records/over-limit-r2/npu_top.gds"], names
        # a record's manifest is never merged into: a second stream for it is refused
        again = custody.hold(str(root / "scratch.gds"), "layout/records/over-limit", DESCRIBE)
        assert again[0] is None and "each revision gets its own manifest" in again[2]["reason"], again
        assert evidence() == before, "a refused second stream removed the first revision's evidence"
        (first / custody.FAILURE).unlink()

        # an over-limit stream of a run that did not finish is not uploaded
        calls = (store / "calls.jsonl").read_text()
        unfinished, (name, _, block) = hold(root, "unfinished", over, finished=False)
        assert name is None and block["held"] == "none" and "did not finish" in block["reason"], block
        assert (store / "calls.jsonl").read_text() == calls and [p.name for p in unfinished.iterdir()] == ["run.json"]

        # 3. failures leave diagnostics and no claim of custody
        for fault, message in (("put_refused", "klt artifact put exited 1"),
                               ("verify_missing", "klt artifact verify exited 3"),
                               ("verify_local", 'not `mode: "store"`'),
                               ("verify_old", 'not `mode: "store"`'),
                               ("verify_other", "sha256 differs from the manifest entry")):
            os.environ["STUB_STORE_FAULT"] = fault
            failed, (name, digest, block) = hold(root, f"failed-{fault}", over)
            assert (name, digest) == (None, None) and block["held"] == "none", (fault, block)
            assert message in block["reason"] and block["diagnostics"] == custody.FAILURE, (fault, block)
            assert sorted(p.name for p in failed.iterdir()) == [custody.FAILURE, "run.json"], (fault, list(failed.iterdir()))
            failure = json.loads((failed / custody.FAILURE).read_text())
            assert failure["error"] == block["reason"] and failure["raw_sha256"] == sha(over), failure
            assert failure["steps"][0]["command"][:4] == ["klt", "artifact", "put", "<produced-gds>"], failure
            assert str(root) not in json.dumps(failure), "the diagnostics name a host path"
            assert (failure["unverified_manifest"] is None) == (fault == "put_refused"), failure
            shutil.rmtree(failed)
        del os.environ["STUB_STORE_FAULT"]
        # no client at all
        os.environ["KLT_ARTIFACT"] = str(root / "no-such-klt")
        failed, (name, _, block) = hold(root, "no-client", over)
        assert name is None and "cannot run" in block["reason"], block
        shutil.rmtree(failed)
        os.environ["KLT_ARTIFACT"] = str(HERE / "stub_artifact_klt.py")
        # a record outside the working tree has no repository path to be named by
        outside = Path(tmp) / "outside"
        outside.mkdir()
        block = custody.hold(str(root / "scratch.gds"), str(outside), DESCRIBE)[2]
        assert block["held"] == "none" and "outside the working tree" in block["reason"], block

        # 4. readers: verified bytes or nothing
        assert custody.local_layout(str(root / "layout/records/at-limit")) == (
            str(root / "layout/records/at-limit" / custody.GDS_GZ), None)
        local = first / custody.GDS
        fetched = cli("fetch", logical)  # by the logical path, as batch-drc.sh names it
        assert fetched.returncode == 0 and fetched.stdout.strip() == "layout/records/over-limit/npu_top.gds", fetched
        assert local.read_bytes() == over
        assert cli("fetch", "layout/records/over-limit").returncode == 0  # a present copy is re-hashed, not re-fetched
        # The final two path components alone do not identify the record.
        manifest = first / custody.MANIFEST
        saved = manifest.read_bytes()
        wrong = json.loads(saved)
        wrong["entries"][0]["name"] = "other/" + logical
        manifest.write_text(json.dumps(wrong))
        refused = cli("fetch", logical)
        assert refused.returncode == 1 and "does not name" in refused.stderr, refused
        manifest.write_bytes(saved)
        # A raw input cannot fall back to a sibling gzip file.
        raw = root / "layout/records/at-limit" / custody.GDS
        raw.write_bytes(at)
        refused = cli("fetch", str(raw))
        assert refused.returncode == 1 and custody.MANIFEST in refused.stderr, refused
        raw.unlink()
        local.write_bytes(over[:-1] + b"\1")  # a local copy that is not the stream
        stale = cli("fetch", logical)
        assert stale.returncode == 1 and "do not re-hash to the manifest entry" in stale.stderr, stale
        local.unlink()
        for fault, message in (("get_missing", "klt artifact get exited 1"),
                               ("get_corrupt", "do not re-hash to the manifest entry")):
            refused = cli("fetch", logical, STUB_STORE_FAULT=fault)
            assert refused.returncode == 1 and message in refused.stderr, (fault, refused)
            assert not local.exists(), f"{fault}: bytes that are not the stream were left at its path"
        # a copy the caller supplies (the release asset) is held to the same entry
        copy = Path(tmp) / "asset.gds"
        copy.write_bytes(over)
        assert custody.local_layout(str(first), gds=str(copy))[0] == str(copy)
        copy.write_bytes(revised)
        for gds in (str(copy), str(Path(tmp) / "absent.gds")):
            try:
                custody.local_layout(str(first), gds=gds)
            except custody.CustodyError:
                pass
            else:
                raise AssertionError(f"{gds} was accepted as the stored layout")
        assert cli("fetch", "layout/records/none").returncode == 1

        # 5. regeneration: the manifest entry for a stored stream, the tracked file for a Git record
        regenerated = Path(tmp) / "regenerated.gds"
        for record_name, data in (("over-limit", over), ("at-limit", at)):
            regenerated.write_bytes(data)
            same = cli("check-regenerated", f"layout/records/{record_name}", str(regenerated), KLT_ARTIFACT="/bin/false")
            assert same.returncode == 0 and "matches" in same.stdout, same
            regenerated.write_bytes(data[:-1] + b"\1")
            differs = cli("check-regenerated", f"layout/records/{record_name}", str(regenerated))
            assert differs.returncode == 1 and "does not match" in differs.stderr, differs
        assert "manifest entry" in same.stdout or "tracked" in same.stdout
        # the release asset: compressed or not, held to the uncompressed sha256
        asset = Path(tmp) / "npu_top.gds.gz"
        for data, ok in ((gzip.compress(over), True), (over, True), (gzip.compress(over[:-1] + b"\1"), False),
                         (gzip.compress(revised), False)):
            asset.write_bytes(data)
            checked = cli("check-release-asset", "layout/records/over-limit", str(asset))
            assert (checked.returncode == 0) == ok, checked
            assert (sha(over) in checked.stdout) if ok else ("is not" in checked.stderr), checked
        assert cli("check-release-asset", "layout/records/at-limit", str(asset)).returncode == 1
        # given OUT, a matching asset is unpacked there for a reader without the store; another is not
        unpacked = Path(tmp) / "unpacked.gds"
        for data, ok in ((gzip.compress(revised), False), (gzip.compress(over), True)):
            asset.write_bytes(data)
            checked = cli("check-release-asset", "layout/records/over-limit", str(asset), str(unpacked))
            assert (checked.returncode == 0) == ok and unpacked.exists() == ok, checked
        assert custody.local_layout(str(first), gds=str(unpacked))[0] == str(unpacked)

        # 6. the hosted tree check
        def git(*args):
            subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)

        def tree():
            git("add", "-A")
            return custody.check_tree(str(root))

        def example_store(directory):
            # test-store-grade.py checks that the gate rejects both real test
            # clients. Use a synthetic repository for the other tree checks.
            for path in directory.glob("*.json"):
                path.write_bytes(path.read_bytes().replace(b"/stub__repo/", b"/example__design/"))

        example_store(first)
        example_store(second)
        (root / "scratch.gds").unlink()
        git("init", "-q")
        # With only the publication directory in the index there are no
        # recorded digests. The size and split rules still apply.
        publish = root / "layout/publish"
        publish.mkdir()
        (publish / "small.gds.gz").write_bytes(gzip.compress(at))
        git("add", "layout/publish")
        assert custody.check_tree(root) == []
        for filename, data in (("asap7-npu.gds.gz", gzip.compress(over)),
                               ("npu_top_from_def.gds", over),
                               ("copy.GDS.GZ", gzip.compress(over)),
                               ("npu_top.gds.part-0", over[:LIMIT]),
                               ("npu_top.gds.part-1", over[LIMIT:]),
                               ("copy.part-0.gds.gz", gzip.compress(over[:LIMIT])),
                               ("copy.gds.gz.001", b"fragment")):
            (publish / filename).write_bytes(data)
        git("add", "layout/publish")
        problems = custody.check_tree(root)
        for path in publish.iterdir():
            assert any(str(path.relative_to(root)) in p for p in problems) == (path.name != "small.gds.gz"), problems
        shutil.rmtree(publish)

        # An unfinished run that claims no stream needs no custody files.
        assert tree() == [], tree()
        assert cli("check-tree").returncode == 0
        for path, data, message in (
                (first / custody.GDS, over, "the stored stream is tracked in Git as well"),
                (first / custody.GDS_GZ, gzip.compress(over), "the stored stream is tracked in Git as well"),
                (root / "docs/copy.gds.gz", gzip.compress(over), "tracked bytes of the stored stream"),
                (root / "docs/copy.bin", over, "tracked bytes of the stored stream"),
                (root / ".gitattributes", b"*.gds filter=lfs diff=lfs merge=lfs -text\n", "Git LFS is not used")):
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(data)
            assert any(message in problem for problem in tree()), (path, tree())
            failed = cli("check-tree")
            assert failed.returncode == 1 and message in failed.stderr, failed
            path.unlink()
        # a new record cannot track an over-limit stream by compressing it, nor leave its size unrecorded
        sneaked = root / "layout/records/compressed"
        sneaked.mkdir()
        (sneaked / custody.GDS_GZ).write_bytes(gzip.compress(over))
        (sneaked / "run.json").write_text("{}")
        assert any("compression does not make it committable" in p for p in tree()), tree()
        (sneaked / custody.GDS_GZ).write_bytes(gzip.compress(at))
        assert any("does not record the tracked stream's size" in p for p in tree()), tree()
        shutil.rmtree(sneaked)
        # Fragments alone must trigger the check, even without run.json.
        split = root / "layout/records/split"
        split.mkdir()
        for suffix in (".part-", ".gz."):
            parts = [split / (custody.GDS + suffix + str(i)) for i in range(2)]
            parts[0].write_bytes(over[:LIMIT])
            parts[1].write_bytes(over[LIMIT:])
            problems = tree()
            for part in parts:
                assert any(part.name in p for p in problems), problems
                part.unlink()

        # a stored record needs all of its evidence, and a store-mode ok row
        row = json.loads((first / custody.VERIFICATION).read_text())["entries"][0]
        for name, change, message in (
                (custody.MANIFEST, None, custody.MANIFEST),
                (custody.VERIFICATION, None, "not tracked beside the manifest"),
                (custody.SUMMARY, None, "not tracked beside the manifest"),
                (custody.VERIFICATION, {"mode": "local"}, 'not `mode: "store"`'),
                (custody.VERIFICATION, {"status": "failed", "failed_count": 1}, "status"),
                (custody.VERIFICATION, {"schema_version": True}, "schema_version"),
                (custody.VERIFICATION, {"failed_count": False}, "failed_count"),
                (custody.VERIFICATION, {"entry_count": 2}, "entry_count"),
                (custody.VERIFICATION, {"root": "local"}, "root"),
                (custody.VERIFICATION, {"error": None}, "error"),
                (custody.VERIFICATION, {"entries": 1}, "entries"),
                (custody.VERIFICATION, {"entries": [None]}, "entries"),
                (custody.VERIFICATION, {"entries": [row, row]}, "entries"),
                (custody.VERIFICATION, {"entries": [{**row, "size": float(row["size"])}]}, "size differs"),
                (custody.VERIFICATION, {"entries": [{**row, "path": logical}]}, "unexpected fields"),
                (custody.SUMMARY, {"sha256": sha(revised)}, "describes another stream"),
                (custody.SUMMARY, {"command": None}, "is incomplete")):
            saved = (first / name).read_bytes()
            if change is None:
                (first / name).unlink()
            else:
                (first / name).write_text(json.dumps({**json.loads(saved), **change}))
            assert any(message in p for p in tree()), (name, change, tree())
            (first / name).write_bytes(saved)
        # run.json alone can claim either form of custody. A lone sidecar
        # must also be noticed, even without a run.json to point to it.
        orphan = root / "layout/records/orphan"
        orphan.mkdir()
        for meta, missing in (({"layout_custody": {"held": "git"}}, custody.GDS_GZ),
                              ({"layout_custody": {"held": "store"}}, custody.MANIFEST),
                              ({"artifact_sha256": {custody.GDS_GZ: sha(archive)}}, custody.GDS_GZ),
                              ({"artifact_sha256": {custody.GDS: sha(over)}}, custody.MANIFEST)):
            claim = orphan / "run.json"
            claim.write_text(json.dumps(meta))
            assert any(missing in p for p in tree()), (meta, tree())
            claim.unlink()
        for name in (custody.VERIFICATION, custody.SUMMARY, custody.RELEASE):
            (orphan / name).write_text("{}")
            assert any(custody.MANIFEST in p for p in tree()), (name, tree())
            (orphan / name).unlink()
        assert tree() == [], tree()
        # the pointer to the published asset states the uncompressed sha256 of the manifest entry
        pointer = first / custody.RELEASE
        for url, digest, ok in (("https://github.com/o/r/releases/download/t/npu_top.gds.gz", sha(over), True),
                                ("https://github.com/o/r/releases/download/t/npu_top.gds.gz", sha(revised), False),
                                ("http://example.org/npu_top.gds.gz", sha(over), False)):
            pointer.write_text(json.dumps({"url": url, "sha256": digest}))
            assert (tree() == []) == ok, (url, digest, tree())
        pointer.unlink()

        # Only the exact historical path and blob are exempt. Reusing a
        # directory name elsewhere or replacing the original must fail.
        smoke = Path("layout/records/2026-12-25-workdir-smoke-asap7-n1") / custody.GDS_GZ
        historical = root / smoke
        historical.parent.mkdir()
        packed = (FLOW.parents[1] / smoke).read_bytes()
        historical.write_bytes(gzip.compress(stream(LIMIT + 1, b"\2")))
        assert any(str(smoke) in p for p in tree()), tree()
        historical.write_bytes(packed)
        duplicate = root / "copy" / smoke
        duplicate.parent.mkdir(parents=True)
        duplicate.write_bytes(packed)
        assert any("compression does not make it committable" in p for p in tree()), tree()
        duplicate.unlink()
        rerun, _ = hold(root, "rerun", gzip.decompress(packed))
        example_store(rerun)
        (root / "scratch.gds").unlink()
        assert tree() == [], tree()
        duplicate.write_bytes(packed)
        assert any("tracked bytes of the stored stream" in p and "copy/" in p for p in tree()), tree()
        duplicate.unlink()

        # the preflight: a broker setting, and a client that can produce the evidence
        reachable = {"KLT_ARTIFACT_BROKER": "http://127.0.0.1:1", "KLT_ARTIFACT_REPO": "owner/name"}
        ready = cli("preflight", **reachable)
        assert ready.returncode == 0, ready
        old = cli("preflight", **reachable, STUB_STORE_FAULT="verify_old")
        assert old.returncode == 1 and "at or after ea83103c" in old.stderr, old
        # this temporary tree has no origin remote, as a batch job's source tarball has none
        unnamed = {k: v for k, v in os.environ.items() if k != "KLT_ARTIFACT_REPO"}
        unnamed["KLT_ARTIFACT_BROKER"] = "http://127.0.0.1:1"
        norepo = subprocess.run([sys.executable, "-I", str(FLOW / "layout_custody.py"), "preflight"],
                                capture_output=True, text=True, env=unnamed, timeout=60)
        assert norepo.returncode == 1 and "KLT_ARTIFACT_REPO is not set" in norepo.stderr, norepo
        unset = {k: v for k, v in os.environ.items() if k != "KLT_ARTIFACT_BROKER"}
        nobroker = subprocess.run([sys.executable, "-I", str(FLOW / "layout_custody.py"), "preflight"],
                                  capture_output=True, text=True, env=unset, timeout=60)
        assert nobroker.returncode == 1 and "KLT_ARTIFACT_BROKER is not set" in nobroker.stderr, nobroker
        os.chdir(HERE)

    # the tree this test ships in holds no over-limit layout outside the records that predate the rule
    here = subprocess.run(["git", "-C", str(FLOW), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if here.returncode == 0:
        problems = custody.check_tree(here.stdout.strip())
        assert problems == [], problems
    print("test-layout-custody: all checks passed")


if __name__ == "__main__":
    main()
