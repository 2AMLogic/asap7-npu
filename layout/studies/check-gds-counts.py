"""Check the study's comparison table against n8 and an optional v1.1 .gds.gz.

Usage: python3 -I layout/studies/check-gds-counts.py [path/to/chip_v1p1.gds.gz]
"""
import gzip
import sys
from collections import Counter, defaultdict
from functools import cache
from io import BufferedReader
from pathlib import Path
from struct import Struct

HERE = Path(__file__).resolve().parent
STUDY = HERE / "2026-12-26-arxiv-2612.36377-comparison.md"
N8 = HERE.parent / "records/2026-12-08-asap7-n8/npu_top.gds.gz"
HEADER = Struct(">HBB")  # length including header, record type, data type


def census(path, top):
    shapes = Counter()
    children = defaultdict(Counter)
    cell = None
    ends = 0
    with gzip.open(path, "rb") as compressed, BufferedReader(compressed) as stream:
        while header := stream.read(4):
            size, kind, _ = HEADER.unpack(header)
            if size < 4 or size % 2:
                raise ValueError(f"Invalid GDS record length {size}")
            payload = stream.read(size - 4)
            if len(payload) != size - 4:
                raise ValueError("Incomplete GDS record")
            if kind == 0x06:  # STRNAME
                cell = payload.rstrip(b"\0")
            elif kind in (0x08, 0x09, 0x0C):  # BOUNDARY, PATH, TEXT
                shapes[cell] += 1
            elif kind == 0x12:  # SNAME, one per SREF in these two streams
                children[cell][payload.rstrip(b"\0")] += 1
            elif kind == 0x11:  # ENDEL terminates exactly one element
                ends += 1
            elif kind in (0x0B, 0x2D):  # AREF, BOX
                raise ValueError(f"Unexpected element type {kind:#x} in {path}")

    stored = shapes.total()
    refs = sum(edges.total() for edges in children.values())
    if ends != stored + refs:
        raise ValueError(f"{ends:,} ENDEL records for {stored:,} shapes and {refs:,} references")

    @cache
    def flat(name):
        # An unresolved SRAM name contributes zero shapes and zero children.
        shape_count = shapes[name]
        ref_count = 0
        for child, copies in children[name].items():
            child_shapes, child_refs = flat(child)
            shape_count += copies * child_shapes
            ref_count += copies * (1 + child_refs)
        return shape_count, ref_count

    flat_shapes, flat_refs = flat(top)
    return {"Stored shapes": stored, "Flat shapes": flat_shapes,
            "Stored references": refs, "Flat references": flat_refs}


def check(path, top, column):
    rows = [line.split("|") for line in STUDY.read_text().splitlines() if line.startswith("|")]
    for label, actual in census(path, top).items():
        entry, = (row[column].strip() for row in rows if row[1].strip() == label)
        if int(entry.replace(",", "")) != actual:
            raise SystemExit(f"{path.name}: study reports {entry} {label.lower()}, counted {actual:,}")
        print(f"{path.name} {label.lower()}: {actual:,}")


if __name__ == "__main__":
    if len(sys.argv) > 2:
        raise SystemExit(__doc__)
    check(N8, b"npu_top", 3)
    if len(sys.argv) == 2:
        check(Path(sys.argv[1]), b"npu_chip", 2)
