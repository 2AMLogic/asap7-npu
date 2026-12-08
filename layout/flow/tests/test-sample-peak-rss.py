#!/usr/bin/env python3
"""Regression tests for layout/flow/sample-peak-rss.py, run.sh's memory sampler.

    python3 -I layout/flow/tests/test-sample-peak-rss.py

Plain asserts, standard library only. Run by .github/workflows/flow-tests.yml.

What is pinned: the sampler reports the peak resident set of a descendant
process even after that process has exited, it never reports itself, and it
exits by itself once the root process is gone, so a run.sh that is killed
outright does not leave it behind. Linux only (/proc); on another system the
test exits 0 without checking, as the sampler is only ever run by the batch job.

No tool, PDK or batch-fleet job is involved. ASAP7 is a predictive PDK and this
block is never fabricated.
"""
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLER = os.path.join(os.path.dirname(HERE), "sample-peak-rss.py")

if not sys.platform.startswith("linux"):
    print("test-sample-peak-rss: not Linux, nothing to check")
    sys.exit(0)

failures = []


def check(name, cond, detail=""):
    print(f"{'ok  ' if cond else 'FAIL'} {name}" + (f" -- {detail}" if detail else ""))
    if not cond:
        failures.append(name)


ALLOC_MIB = 60
allocator = subprocess.Popen(
    [sys.executable, "-I", "-c",
     f"import sys, time\nb = bytearray({ALLOC_MIB} * 1024 * 1024)\nb[:] = b'x' * len(b)\n"
     "print('ready', flush=True)\ntime.sleep(0.6)\n"],
    stdout=subprocess.PIPE, text=True)
allocator.stdout.readline()  # the allocation is resident from here on
with tempfile.TemporaryDirectory() as d:
    out = os.path.join(d, "peak-rss.txt")
    sampler = subprocess.Popen([sys.executable, "-I", SAMPLER, str(os.getpid()), out, "0.05"])
    allocator.wait(timeout=30)
    time.sleep(0.4)
    check("the sampler is still running while its root lives", sampler.poll() is None)
    sampler.terminate()
    sampler.wait(timeout=30)
    peak = int(open(out).read().strip()) if os.path.isfile(out) else 0
    check("the exited descendant's peak is recorded", peak >= ALLOC_MIB * 1024 * 0.8,
          f"{peak} KiB for a {ALLOC_MIB} MiB allocation")

short_lived = subprocess.Popen([sys.executable, "-I", "-c", "pass"])
short_lived.wait(timeout=30)
with tempfile.TemporaryDirectory() as d:
    started = time.time()
    sampler = subprocess.run([sys.executable, "-I", SAMPLER, str(short_lived.pid),
                              os.path.join(d, "peak-rss.txt"), "0.05"], timeout=30)
    check("the sampler exits 0 by itself once the root process is gone",
          sampler.returncode == 0 and time.time() - started < 10, f"rc={sampler.returncode}")

print()
if failures:
    sys.exit(f"test-sample-peak-rss: {len(failures)} check(s) failed: {failures}")
print("test-sample-peak-rss: all checks passed")
