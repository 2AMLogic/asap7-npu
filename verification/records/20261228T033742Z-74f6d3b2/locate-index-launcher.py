#!/usr/bin/env python3
"""klt 0.10.14 (06e558f0) with one local change, used only to time the
#11246 conditional-path pass (klayout-tools #11654).

`_locate` in that pass rescans the whole annotation scope once per SDF cell
to prove the instance is declared exactly once. This launcher replaces it
with a lookup in a one-pass index of every `<module-type token>
<instance token> (` position in the scope, built with a generalised form of
the same regex. The uniqueness count and the `;`-bounded module-item check
are klt's own, and any lookup the index does not settle exactly falls
through to klt's `_locate`. Everything else is the installed pin.

Run it from an environment that has the pinned klt installed with its
`functional-verification` extra:

    uv venv ./klt-venv
    uv pip install --python ./klt-venv/bin/python \
      "klayout-tools[functional-verification] @ git+https://github.com/2AMLogic/klayout-tools@06e558f074904665748c3c4c62f544a0a5dba083"
    KLT="python3 locate-index-launcher.py" TESTCASE=test_workload_mm_smoke \
      verification/postroute/run.sh

A report from this launcher is NOT the pin's report: its `provenance` names
the pin, but the process is not the pin's code. Use it for timing only.
"""
import re
import sys

from klayout_tools import functional_verification_sdf_cond_wrapper as cw
from klayout_tools.functional_verification_sdf_unit_syntax import _sdf_matching_paren

_orig_locate = cw._locate
_INDEX = {}
_ITEM = re.compile(
    r"(?<![\w$.])([A-Za-z_][A-Za-z0-9_$]*)(?![\w$])\s+(\\?\S+?)(?![\w$])\s*\("
)


def _index(chunk):
    idx = {}
    for m in _ITEM.finditer(chunk):
        inst = m.group(2)
        if inst.startswith("\\"):
            inst = inst[1:]
        idx.setdefault((m.group(1), inst), []).append(m.start())
    return idx


def _indexed_locate(scope, celltype, instance):
    key = scope.chunk
    if key not in _INDEX:
        _INDEX[key] = _index(key)
    hits = _INDEX[key].get((celltype, instance))
    if not hits:
        return _orig_locate(scope, celltype, instance)
    if len(hits) != 1:
        raise cw._Uncovered(
            f"{celltype} {instance} is not declared once as a plain single "
            f"instance in module {scope.name!r}"
        )
    start = hits[0]
    pat = re.compile(
        rf"(?<![\w$.]){re.escape(celltype)}(?![\w$])\s+{re.escape(instance)}(?![\w$])\s*\("
    )
    m = pat.match(scope.chunk, start)
    if m is None or m.start() != start:
        return _orig_locate(scope, celltype, instance)
    close = _sdf_matching_paren(scope.chunk, m.end() - 1)
    if not scope.chunk[: m.start()].rstrip().endswith(";") or not scope.chunk[
        close + 1 :
    ].lstrip().startswith(";"):
        raise cw._Uncovered(
            f"instance {instance!r} of {celltype} is not a module item of its own "
            "in the annotation scope"
        )
    return (
        scope.host,
        scope.offset + m.start(),
        scope.offset + m.start() + len(celltype),
    )


cw._locate = _indexed_locate

from klayout_tools.cli import main  # noqa: E402

sys.exit(main())
