#!/usr/bin/env python3
"""Check the arguments received by the executable behind the OpenROAD shim."""

import os
import subprocess
import tempfile
from pathlib import Path


def main():
    shim_dir = Path(__file__).resolve().parents[1] / "bin"
    with tempfile.TemporaryDirectory() as tmp:
        stub = Path(tmp) / "openroad"
        stub.write_text("#!/bin/bash\nprintf '%s\\0' \"$@\"\n", encoding="utf-8")
        stub.chmod(0o755)
        env = {**os.environ, "PATH": f"{shim_dir}:{tmp}:{os.environ['PATH']}"}
        env.pop("OPENROAD_THREADS", None)
        assert subprocess.check_output(["openroad", "-version"], env=env) == b"-version\0"
        stage = [
            "-no_init",
            "-exit",
            "-metrics",
            "floorplan metrics.json",
            "floorplan.tcl",
        ]
        for threads, incoming in [
            (None, []),
            ("16", ["-threads", "1"]),
            ("2", ["-threads", "max", "-threads", "8"]),
        ]:
            args = subprocess.check_output(
                ["openroad", *stage[:2], *incoming, *stage[2:]],
                env=env if threads is None else {**env, "OPENROAD_THREADS": threads},
                text=True,
            ).split("\0")
            assert args == ["-threads", threads or "2", *stage, ""], args

        # A missing value must not consume the next OpenROAD flag.
        for args in [["-threads"], ["-threads", "-exit", "floorplan.tcl"]]:
            result = subprocess.run(
                ["openroad", *args], env=env, capture_output=True, check=False
            )
            assert result.returncode != 0 and not result.stdout, result

    print("test-openroad-shim: all checks passed")


if __name__ == "__main__":
    main()
