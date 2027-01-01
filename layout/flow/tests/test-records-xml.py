#!/usr/bin/env python3
"""Every archived XML record under verification/records must parse.

Redacting paths with a raw "<checkout>" token once made a JUnit result
unreadable; write it as "&lt;checkout&gt;" in XML.
"""

import pathlib
import sys
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[3]

# Merged before this check existed. Records are append-only, so it is listed
# here rather than edited. Do not add new records to this set.
KNOWN_MALFORMED = {
    "verification/records/20261230T091817Z-b3d23587/results_icarus.xml",
}

files = sorted((ROOT / "verification" / "records").rglob("*.xml"))
failures = []
for path in files:
    name = path.relative_to(ROOT).as_posix()
    if name in KNOWN_MALFORMED:
        continue
    try:
        ET.parse(path)
    except ET.ParseError as error:
        failures.append(f"{name}: {error}")

if not files:
    failures.append("no XML records found under verification/records")
for failure in failures:
    print(f"FAIL {failure}")
if not failures:
    print(f"ok: archived XML records parse ({len(files)} found)")
sys.exit(1 if failures else 0)
