#!/usr/bin/env python3
"""Regression test for .gitignore's treatment of run.sh's scratch directory.

    python3 -I layout/flow/tests/test-work-dir.py

Plain asserts, standard library and git only. Run by
.github/workflows/flow-tests.yml.

What is pinned: git ignores every file run.sh's scratch holds but not the
directory itself. run.sh writes the klt request there, the request sets
`portable_paths`, and klt at the pinned build reports a run's outputs as
`{"path": null, "scope": "external"}` when the repository excludes the
request's directory. With `layout/flow/work/` ignored as a directory,
write-record.py got no artifact paths and recorded a completed route as
`did_not_finish` (issue #136; klayout-tools#10993 keeps the redaction).

The question asked here is the one klt asks, `git check-ignore` on the
request's directory, in a throwaway repository holding this .gitignore.
"""
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

FLOW = Path(__file__).resolve().parents[1]
REPO = FLOW.parents[1]
# The host's own git configuration must not decide the answer.
ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def main():
    m = re.search(r'^WORK="\$\{HERE\}/([\w.-]+)"$', (FLOW / "run.sh").read_text(encoding="utf-8"), re.M)
    assert m, 'run.sh no longer sets WORK="${HERE}/<name>"'
    work = f"layout/flow/{m.group(1)}"
    with tempfile.TemporaryDirectory() as d:
        repo = Path(d)
        subprocess.run(["git", "init", "-q", d], env=ENV, check=True)
        shutil.copy(REPO / ".gitignore", repo / ".gitignore")
        files = [f"{work}/{rel}" for rel in (
            "request.json", "report.json", "npu_top_pnr.v", "gen-libs/npu_sram_bank_tt.lib",
            ".klt/place-and-route/npu_top.gds", ".klt/place-and-route/openroad-logs/id-1/stdout.log")]
        for rel in files:
            (repo / rel).parent.mkdir(parents=True, exist_ok=True)
            (repo / rel).touch()

        def ignored(path):
            rc = subprocess.run(["git", "-C", d, "check-ignore", "-q", path], env=ENV).returncode
            assert rc in (0, 1), f"git check-ignore {path}: exit {rc}"
            return rc == 0

        assert not ignored(work), (
            f"git excludes {work}/, so klt returns no artifact paths for a request in it: "
            "ignore its files, not the directory")
        committable = [rel for rel in files if not ignored(rel)]
        assert not committable, f"scratch files git would commit: {committable}"
    print("test-work-dir: all checks passed")


if __name__ == "__main__":
    main()
