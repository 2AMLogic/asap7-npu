#!/usr/bin/env bash
# From the repo root, with the pinned klt in the active Python environment.
set -euo pipefail
case_dir=layout/lvs/2027-01-01-deck-grid
out=${1:?usage: run.sh NEW_OUTPUT_DIR}
(cd "$case_dir" && sha256sum -c inputs.sha256)
mkdir -- "$out"
python3 -I - > "$out/host.json" <<'PY'
import hashlib
import json
import os
import platform
import sys
from importlib.metadata import distribution
from pathlib import Path

import klayout.db
from klayout_tools.decks import asap7
from klayout_tools.env_provenance import opaque_host_id

dist = distribution("klayout-tools")
commit = json.loads(dist.read_text("direct_url.json"))["vcs_info"]["commit_id"]
if commit != "377a371962bfb448fdf6ff67c444ed79983102dc" or klayout.db.__version__ != "0.30.14":
    sys.exit("expected klt 377a3719 and KLayout 0.30.14")
print(json.dumps({
    "id": opaque_host_id(), "cpu_cores": os.cpu_count(),
    "ram_gib": round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 3),
    "python": platform.python_version(), "klt_version": dist.version, "klt_commit": commit,
    "klayout_version": klayout.db.__version__,
    "deck_sha256": hashlib.sha256(Path(asap7.__file__).read_bytes()).hexdigest(),
}, indent=2))
PY
python3 -I layout/flow/sample-peak-rss.py "$$" "$out/peak-rss.txt" 1 &
sampler=$!
trap 'kill "$sampler" 2>/dev/null || true; wait "$sampler" || true' EXIT
snapshot() {
    date -u +%FT%TZ
    cut -d' ' -f1-3 /proc/loadavg
}
snapshot > "$out/before.txt"
rc=0
python3 -I layout/flow/supervise.py --elapsed "$out/elapsed.txt" -- \
    timeout -k 60 9000 python3 -I "$case_dir/trace-klt.py" lvs "$case_dir/request.json" \
    --progress --format json -o "$out/report.json.gz" \
    > "$out/stdout.txt" 2> "$out/stderr.txt" || rc=$?
snapshot > "$out/after.txt"
echo "$rc" > "$out/exit-code.txt"
exit "$rc"
