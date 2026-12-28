#!/usr/bin/env bash
#
# verification/port/cold_start.sh -- this port's one-command cold start for the
# shipped testbenches (T1 item 9). Locally authored; not a stamped file.
# See verification/port/COLD_START.md.
#
# Needs python3 (with venv), Icarus Verilog 13.0 on PATH, and network access
# for pip on the first run. Exits 0 only if the suite passes at ARRAY_N 8 and 4
# and the negative control catches its one-bit mutation at both sizes.

set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "${REPO}"

# The harness reads these; drop inherited values so that the run uses the
# shipped sources, tests and ledger and nothing else. NPU_SEED is left alone.
unset HDL_TOPLEVEL HDL_SOURCES HDL_PARAMS TEST_MODULE TEST_DIR TESTCASE \
  RECORDS_DIR BUILD_DIR PYTHON

# The ASAP7 seam (spec/decisions/0006-simulation-memory-seam.md).
export NPU_RTL_DIR=rtl/common
export NPU_PDK_DIR=rtl/pdk/asap7-sim
export EXPECT_ICARUS=13.0

[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/pip install -q -r verification/requirements.txt

for n in 8 4; do
  .venv/bin/python verification/runner.py --param "ARRAY_N=${n}"
done

for n in 8 4; do
  ./verification/check_mutation.sh "${n}"
done
