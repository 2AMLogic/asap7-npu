#!/usr/bin/env python3
"""Exercise batch klt selection without running OpenROAD or installing klt.

The launcher also says, before dispatching, whether the job can hold a GDS
over the Git limit in the artifact store (layout_custody.py preflight): no
broker setting, or an artifact client that cannot produce store verification
evidence, is a warning in the log and the route still runs.
"""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import venv


def executable(path, body):
    path.write_text("#!/bin/bash\n" + body, encoding="utf-8")
    path.chmod(0o755)


def main():
    source = Path(__file__).resolve().parents[1]
    pin, wrong_pin = "a" * 40, "b" * 40
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        flow = root / "layout" / "flow"
        flow.mkdir(parents=True)
        batch = flow / "batch-route.sh"
        shutil.copy2(source / batch.name, batch)
        for name in ("batch-klt.sh", "layout_custody.py", "local_store.py", "record_common.py"):
            shutil.copy2(source / name, flow)
        (flow / "batch-requirements.txt").write_text(
            f"klayout-tools @ git+https://example.invalid/klayout-tools@{pin}\n",
            encoding="utf-8",
        )
        executable(flow / "run.sh", '"${KLT:-klt}" place-and-route\necho "opts=${VIA_IN_PIN-unset},${VIA_PAD_MAX_PLACEMENTS-unset}"\n')
        executable(flow / "merge-def.sh", 'echo "merge-def $* $KLT_COMMIT $FLOW_TIMEOUT_S ${VIA_PAD_MAX_PLACEMENTS-} ${KLT_STACK_INTERVAL_S-}"\n')

        job_venv = root / "job venv"
        venv.EnvBuilder(with_pip=False).create(job_venv)
        scripts = job_venv / "bin"
        site = Path(subprocess.check_output(
            [scripts / "python3", "-I", "-c", 'import sysconfig; print(sysconfig.get_path("purelib"))'],
            text=True,
        ).strip())
        pinned = scripts / "klt"
        executable(pinned, 'echo "pinned-klt $*"\n')
        shadow = root / "shadow"
        shadow.mkdir()
        executable(shadow / "klt", 'echo "shadow-klt $*"\n')

        dist = site / "klayout_tools-1.0.dist-info"
        dist.mkdir()
        (dist / "METADATA").write_text("Name: klayout-tools\nVersion: 1.0\n", encoding="utf-8")
        record = dist / "RECORD"
        cli_record = f"{os.path.relpath(pinned, site)},,\n"
        record.write_text(cli_record, encoding="utf-8")
        direct_url = dist / "direct_url.json"

        def set_commit(commit):
            direct_url.write_text(json.dumps({"vcs_info": {"commit_id": commit}}), encoding="utf-8")

        def route(*args, **overrides):
            env = {**os.environ, "PATH": f"{shadow}:{scripts}:{os.environ['PATH']}"}
            for key in ("KLT", "KLT_PIN_CHECK", "VIA_IN_PIN", "VIA_PAD_MAX_PLACEMENTS", "KLT_STACK_INTERVAL_S",
                        "KLT_ARTIFACT", "KLT_ARTIFACT_BROKER", "KLT_ARTIFACT_REPO", "STUB_STORE_FAULT"):
                env.pop(key, None)
            return subprocess.run(
                [batch, "fixture", *args], env={**env, **overrides},
                capture_output=True, text=True, timeout=20,
            )

        set_commit(pin)
        for overrides in ({}, {"KLT": str(shadow / "klt")}):
            result = route(**overrides)
            assert result.returncode == 0, result.stderr
            assert f"klt pin {pin} ({pinned}); pinned-klt --version" in result.stdout, result.stdout
            # the launcher logs the verified klt's version once, before dispatching
            assert result.stdout.count("pinned-klt --version") == 1, result.stdout
            assert "pinned-klt place-and-route" in result.stdout, result.stdout
            assert "shadow-klt" not in result.stdout, result.stdout

        # Whether the job can hold an over-limit GDS is logged before the route, which runs either way.
        warning = "WARNING: this job cannot hold a GDS over the Git limit"
        result = route()
        assert result.returncode == 0 and f"{warning}: KLT_ARTIFACT_BROKER is not set" in result.stderr, result
        broker = {"KLT_ARTIFACT_BROKER": "http://127.0.0.1:1"}
        result = route(**broker, GIT_CEILING_DIRECTORIES=str(root.parent))  # a source tarball: no origin remote
        assert result.returncode == 0 and f"{warning}: KLT_ARTIFACT_REPO is not set" in result.stderr, result
        broker["KLT_ARTIFACT_REPO"] = "owner/name"
        result = route(**broker)  # the route klt here prints no verification report
        assert result.returncode == 0 and "pinned-klt place-and-route" in result.stdout, result
        assert f"{warning}: the artifact client ({pinned}) cannot produce store verification" in result.stderr, result
        client = {**broker, "KLT_ARTIFACT": str(source / "tests/stub_artifact_klt.py"), "STUB_STORE": str(root / "store")}
        result = route(**client)
        assert result.returncode == 0 and warning not in result.stderr, result
        assert "batch-route: the artifact client and broker setting can hold an over-limit stream" in result.stdout
        assert "pinned-klt place-and-route" in result.stdout, result.stdout
        result = route(**client, STUB_STORE_FAULT="verify_old")  # a klt before ea83103c
        assert result.returncode == 0 and f"{warning}: the artifact client" in result.stderr, result
        assert "at or after ea83103c" in result.stderr and "pinned-klt place-and-route" in result.stdout, result

        def_sha = "c" * 64
        for def_record in ("a-record", "layout/records/2026-12-29-cap=1000000-asap7-n8"):
            result = route("42", def_record, def_sha)
            assert result.returncode == 0, result.stderr
            assert f"merge-def {def_record} {def_sha} {pin} 42  " in result.stdout, result.stdout
            assert "place-and-route" not in result.stdout, result.stdout
        # argument 5 is merge-def.sh's via bound, passed as its environment variable
        result = route("42", "a-record", "a-sha", "1000000")
        assert result.returncode == 0, result.stderr
        assert f"merge-def a-record a-sha {pin} 42 1000000 " in result.stdout, result.stdout
        # argument 6 is the stack sampler's interval, 0 for none
        result = route("42", "a-record", "a-sha", "1000000", "0")
        assert result.returncode == 0, result.stderr
        assert f"merge-def a-record a-sha {pin} 42 1000000 0" in result.stdout, result.stdout

        # a full route with no options, then with request options (issue #170)
        result = route("42")
        assert result.returncode == 0 and "opts=unset,unset" in result.stdout, result
        result = route("42", "VIA_PAD_MAX_PLACEMENTS=1000000")
        assert result.returncode == 0 and "opts=unset,1000000" in result.stdout, result
        result = route("42", "VIA_IN_PIN=M1:M2", "VIA_PAD_MAX_PLACEMENTS=1000000")
        assert result.returncode == 0 and "opts=M1:M2,1000000" in result.stdout, result
        assert "merge-def" not in result.stdout, result.stdout
        result = route("42", "VIA_IN_PIN=M1:M2", "KLT=/bin/true")
        assert result.returncode == 2 and "unknown route option" in result.stderr, result
        assert "place-and-route" not in result.stdout, result.stdout

        set_commit(wrong_pin)
        result = route(KLT_PIN_CHECK="0")
        assert result.returncode == 2 and "not the pinned build" in result.stderr, result
        assert "place-and-route" not in result.stdout, result.stdout

        set_commit(pin)
        record.write_text("", encoding="utf-8")
        result = route()
        assert result.returncode == 2 and "no installed klt executable" in result.stderr, result
        assert "place-and-route" not in result.stdout, result.stdout

    print("test-batch-route: all checks passed")


if __name__ == "__main__":
    main()
