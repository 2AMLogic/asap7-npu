#!/usr/bin/env python3
"""Exercise batch klt selection without running OpenROAD or installing klt."""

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
        shutil.copy2(source / "batch-klt.sh", flow)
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
            for key in ("KLT", "KLT_PIN_CHECK", "VIA_IN_PIN", "VIA_PAD_MAX_PLACEMENTS", "KLT_STACK_INTERVAL_S"):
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

        # KLT_REQUIREMENTS names another pin file; the job's klt is held to it
        other = flow / "other-requirements.txt"
        other.write_text(f"klayout-tools @ git+https://example.invalid/klayout-tools@{wrong_pin}\n", encoding="utf-8")
        option = f"KLT_REQUIREMENTS={other.relative_to(root)}"
        result = route("42", option, "VIA_IN_PIN=M1:M2")
        assert result.returncode == 2 and "not the pinned build" in result.stderr, result
        assert "place-and-route" not in result.stdout, result.stdout
        set_commit(wrong_pin)
        result = route("42", option, "VIA_IN_PIN=M1:M2")
        assert result.returncode == 0 and "opts=M1:M2,unset" in result.stdout, result
        assert f"klt pin {wrong_pin} ({pinned})" in result.stdout, result.stdout
        result = route("42", "VIA_IN_PIN=M1:M2", option)
        assert result.returncode == 0 and f"klt pin {wrong_pin} ({pinned})" in result.stdout, result
        result = route("42", "KLT_REQUIREMENTS=layout/flow/absent.txt")
        assert result.returncode == 2 and "no klt pin file" in result.stderr, result
        assert "place-and-route" not in result.stdout, result.stdout
        set_commit(pin)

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
