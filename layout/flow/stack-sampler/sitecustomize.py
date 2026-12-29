"""Periodic Python stack samples of a klt process, for layout/flow/merge-def.sh.

merge-def.sh puts this directory on PYTHONPATH for the klt command only, so the
interpreter imports this module at startup. It arms `faulthandler`'s watchdog:
a C thread that writes every thread's Python stack to the file named by
KLT_STACK_SAMPLES every KLT_STACK_INTERVAL_S seconds. The watchdog does not
take the interpreter lock, so it keeps reporting while one long native KLayout
call holds it (a Python signal handler would not run until that call returned).
It writes straight to the file descriptor, so samples taken before a kill stay.
Sample k (from 1) is taken k intervals after the process started. Nothing
happens when KLT_STACK_SAMPLES is unset.

Off by default (merge-def.sh, KLT_STACK_INTERVAL_S). The dump reads each
thread's frames without the interpreter lock, and a dump taken while the main
thread pushes and pops frames quickly can fault the process: two DEF replays
of a large block died with SIGSEGV at a dump, in two different passes
(layout/records/2026-12-29-from-def-asap7-n8 and -repro-), where the
2026-12-25 replay took 219 dumps harmlessly with its main thread inside long
native calls. Arm it for a pass known to sit in native calls, and read a dump
cut mid-line as this failure, not as the tool's.
"""
import os

_path = os.environ.get("KLT_STACK_SAMPLES")
if _path:
    import faulthandler

    # Held for the life of the process: faulthandler keeps only the descriptor.
    _samples = open(_path, "a", encoding="utf-8")
    faulthandler.dump_traceback_later(
        float(os.environ.get("KLT_STACK_INTERVAL_S", "30")), repeat=True, file=_samples)
