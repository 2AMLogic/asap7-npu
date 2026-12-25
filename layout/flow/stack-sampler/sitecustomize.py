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
"""
import os

_path = os.environ.get("KLT_STACK_SAMPLES")
if _path:
    import faulthandler

    # Held for the life of the process: faulthandler keeps only the descriptor.
    _samples = open(_path, "a", encoding="utf-8")
    faulthandler.dump_traceback_later(
        float(os.environ.get("KLT_STACK_INTERVAL_S", "30")), repeat=True, file=_samples)
