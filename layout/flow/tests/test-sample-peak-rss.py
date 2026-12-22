#!/usr/bin/env python3
"""Regression tests for layout/flow/sample-peak-rss.py, run.sh's memory sampler.

    python3 -I layout/flow/tests/test-sample-peak-rss.py

Plain asserts, standard library only. Run by .github/workflows/flow-tests.yml.

What is pinned: the sampler reports the peak resident set of a descendant
process even after that process has exited, it never reports itself, and it
exits by itself once the root process is gone, so a run.sh that is killed
outright does not leave it behind. A published peak is never lost either: the
sampler rewrites its output after every sample and run.sh kills it as soon as
the flow ends, so a kill can land inside an update, and the file must come out
of that still holding the previous complete value. Linux only (/proc); on
another system the test exits 0 without checking, as the sampler is only ever
run by the batch job.

No tool, PDK or batch-fleet job is involved. ASAP7 is a predictive PDK and this
block is never fabricated.
"""
import os
import signal
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLER = os.path.join(os.path.dirname(HERE), "sample-peak-rss.py")

KILL_ON_WRITE = '''#!/usr/bin/env python3
"""Run sample-peak-rss.py and SIGTERM it the moment it opens a file to write.

    python3 kill-on-write.py SAMPLER ROOT_PID OUT INTERVAL_S

The signal lands after the open has taken effect, so a sampler that rewrites
OUT in place is caught with OUT already truncated and nothing written back.
"""
import builtins
import os
import runpy
import signal
import sys

sampler, root, out, interval = sys.argv[1:5]
real_open = builtins.open


def open_(file, mode="r", *args, **kwargs):
    fh = real_open(file, mode, *args, **kwargs)
    if "w" in mode:
        os.kill(os.getpid(), signal.SIGTERM)
    return fh


builtins.open = open_
sys.argv = [sampler, root, out, interval]
runpy.run_path(sampler, run_name="__main__")
'''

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

PUBLISHED = "10442312\n"
with tempfile.TemporaryDirectory() as d:
    out = os.path.join(d, "peak-rss.txt")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(PUBLISHED)
    driver = os.path.join(d, "kill-on-write.py")
    with open(driver, "w", encoding="utf-8") as fh:
        fh.write(KILL_ON_WRITE)
    sampler = subprocess.Popen([sys.executable, "-I", driver, SAMPLER, str(os.getpid()),
                                out, "0.05"])
    try:
        sampler.wait(timeout=30)
    except subprocess.TimeoutExpired:
        sampler.kill()
        sampler.wait(timeout=30)
    with open(out, encoding="utf-8") as fh:
        published = fh.read()
    check("a published peak survives the sampler being killed mid-update",
          sampler.returncode == -signal.SIGTERM and published == PUBLISHED,
          f"rc={sampler.returncode}, file={published!r}")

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
