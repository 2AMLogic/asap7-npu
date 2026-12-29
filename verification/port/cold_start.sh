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

# Use the shipped inputs and execute the full suite. NPU_SEED selects
# reproducible random data without changing how many cases run.
unset HDL_TOPLEVEL HDL_SOURCES HDL_PARAMS TEST_MODULE TEST_DIR TESTCASE \
  RECORDS_DIR BUILD_DIR PYTHON PYTHONOPTIMIZE PYTEST_CURRENT_TEST \
  COCOTB_TESTCASE COCOTB_TEST_FILTER ARRAY_N NPU_RESULTS_FILE

# The ASAP7 seam (spec/decisions/0006-simulation-memory-seam.md).
export NPU_RTL_DIR=rtl/common
export NPU_PDK_DIR=rtl/pdk/asap7-sim
export EXPECT_ICARUS=13.0
export NPU_RANDOM_RUNS=8
export PYTHONPATH="${REPO}/verification/tests"

[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/python -m pip install -q -r verification/requirements.txt

# Pass each source separately because the stamped runner's default list
# splits absolute paths on whitespace.
sources=(
  "${NPU_RTL_DIR}"/npu_{top,host,ctrl,banks,array,pe,requant}.v
  "${NPU_PDK_DIR}/npu_sram_bank.v"
)
scratch="$(mktemp -d)"
trap 'rm -rf -- "${scratch}"' EXIT

for n in 8 4; do
  run_dir="${scratch}/suite-${n}"
  .venv/bin/python verification/runner.py --sources "${sources[@]}" \
    --param "ARRAY_N=${n}" --build-dir "${run_dir}" --test-dir "${run_dir}"

  # The runner's ledger counts skipped XML cases in its test total.
  .venv/bin/python - "${run_dir}" "${n}" "${NPU_RANDOM_RUNS}" <<'PY'
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

run_dir, size, expected_gemms = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])
cases = list(ET.parse(run_dir / "results.xml").iter("testcase"))
passed = sum(
    all(case.find(tag) is None for tag in ("skipped", "failure", "error"))
    for case in cases
)
if passed != 11 or len(cases) != 11:
    sys.exit(f"ARRAY_N={size}: expected 11 passing tests, got {passed} of {len(cases)}")

results = json.loads((run_dir / "npu_results.json").read_text())
random_run = results.get("random", {})
gemms = random_run.get("gemms")
if gemms != expected_gemms or random_run.get("mismatches") != 0:
    sys.exit(f"ARRAY_N={size}: expected {expected_gemms} matching random GEMMs, got {random_run}")
print(f"ARRAY_N={size}: verified {passed} passing tests and {gemms} matching random GEMMs")
PY
done

for n in 8 4; do
  TEST_DIR="${scratch}/mutation-${n}" ./verification/check_mutation.sh "${n}"
done
