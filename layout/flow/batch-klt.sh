# shellcheck shell=bash disable=SC2034
# Sourced by batch runners with their requirements file as argument 1.
# Set PIN, KLT and KLT_VERSION from the job Python environment.
PIN="$(sed -n 's/^klayout-tools @ .*@\([0-9a-f]\{40\}\)$/\1/p' "$1")"
[[ -n "${PIN}" ]] || { echo "batch-klt: no klt pin in $1" >&2; return 2; }
KLT="$(python3 -I - "$PIN" <<'PY'
import json
import os
import sys
import sysconfig
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path

try:
    dist = distribution("klayout-tools")
except PackageNotFoundError:
    sys.exit("batch-klt: klayout-tools is missing from the job's Python environment")

direct_url = json.loads(dist.read_text("direct_url.json") or "{}")
commit = direct_url.get("vcs_info", {}).get("commit_id", "")
pin = sys.argv[1]
if commit != pin:
    sys.exit(f"batch-klt: klt is not the pinned build (have {commit!r}, want {pin})")

cli = Path(sysconfig.get_path("scripts")) / "klt"
if not any(os.path.abspath(dist.locate_file(file)) == str(cli) for file in dist.files or ()):
    sys.exit(f"batch-klt: pinned distribution has no installed klt executable at {cli}")
if cli.is_symlink() or not cli.is_file() or not os.access(cli, os.X_OK):
    sys.exit(f"batch-klt: pinned klt is not an executable file at {cli}")
print(cli)
PY
)" || return 2
KLT_VERSION="$("$KLT" --version)"
