#!/usr/bin/env python3
"""klt 0.10.15 (1b91a1d1) with one local change, used only to get past the
physical-only pass's per-cell model lookup (klayout-tools#11968).

`_collect_sdf_physical_only_instances` asks `_sdf_cell_model_is_physical_only`
once per distinct cell name, and that predicate scans every source text
with `\\bmodule\\s+<cell>\\b.*?\\bendmodule\\b`. The #11246 wrapper pass makes
every wrapped instance its own module name, so the loop runs once per
wrapped instance, not once per library cell. This launcher replaces the
predicate with a lookup in a one-pass index of every `module` header and
`endmodule` position per source text. The chunk a header maps to (the
header's `module` keyword through the first `endmodule` after the name), the
comment stripping, the timing-capable test and the non-overlapping order
are klt's own, and any cell name that is not a plain identifier falls
through to klt's predicate. Everything else is the installed pin.

Run it from an environment that has the pinned klt installed with its
`functional-verification` extra:

    uv venv ./klt-venv
    uv pip install --python ./klt-venv/bin/python \
      "klayout-tools[functional-verification] @ git+https://github.com/2AMLogic/klayout-tools@1b91a1d15f443eec46f0f42506c2b3ff4dcd9fcf"
    KLT="./klt-venv/bin/python cell-index-launcher.py" TESTCASE=test_workload_mm_smoke \
      verification/postroute/run.sh

A report from this launcher is NOT the pin's report: its `provenance` names
the pin, but the process is not the pin's code.
"""
import bisect
import re

from klayout_tools import functional_verification_sdf as sdf

_orig = sdf._sdf_cell_model_is_physical_only
_HEADER = re.compile(r"\bmodule\s+")
_ENDMODULE = re.compile(r"\bendmodule\b")
_IDENTIFIER = re.compile(r"[A-Za-z0-9_]+")
_PLAIN = re.compile(r"[A-Za-z0-9_]+\Z")
_INDEX = None


def _build(source_texts):
    headers = {}
    ends = []
    for text_index, text in enumerate(source_texts):
        ends.append([match.start() for match in _ENDMODULE.finditer(text)])
        for match in _HEADER.finditer(text):
            name = _IDENTIFIER.match(text, match.end())
            if name is not None:
                headers.setdefault(name.group(0), []).append(
                    (text_index, match.start(), name.end())
                )
    return headers, ends, source_texts


def _indexed(cell, source_texts):
    global _INDEX
    if not _PLAIN.match(cell):
        return _orig(cell, source_texts)
    if _INDEX is None or _INDEX[2] is not source_texts:
        _INDEX = _build(source_texts)
    headers, ends, _ = _INDEX
    found = False
    current, last_end = -1, -1
    for text_index, start, name_end in headers.get(cell, ()):
        if text_index != current:
            current, last_end = text_index, -1
        if start < last_end:
            continue  # inside the previous match; finditer would not retry it
        text = source_texts[text_index]
        after = bisect.bisect_left(ends[text_index], name_end)
        if after == len(ends[text_index]):
            continue  # no endmodule after this header: the regex cannot match it
        last_end = ends[text_index][after] + len("endmodule")
        chunk = sdf._VERILOG_COMMENT_RE.sub(" ", text[start:last_end])
        found = True
        if sdf._VERILOG_TIMING_CAPABLE_RE.search(chunk):
            return False
    return found


sdf._sdf_cell_model_is_physical_only = _indexed

if __name__ == "__main__":
    import sys

    from klayout_tools.cli import main

    sys.exit(main())
