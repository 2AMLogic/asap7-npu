#!/usr/bin/env python3
"""layout/flow/tests/test-record-pin-text.py RECORD_DIR [MAP] [--gds COPY] -- the
top-level pin names of a committed record's GDS, read back (issue #105).

Reads the record's GDS with the KLayout Python module: RECORD_DIR/npu_top.gds.gz
for a stream tracked in Git, or, for one the record holds in the fleet artifact
store (issue #212, layout_custody.py), its bytes at RECORD_DIR/npu_top.gds,
fetched with `klt artifact get` when absent (that needs the artifact broker: a
fleet worker) or given as `--gds COPY` (the release asset, where the store is
not reachable). Stored bytes are re-hashed against the manifest entry first,
and the comparison does not start on bytes that do not match. Collects every
text on the top cell, and compares the distinct names on each of the layer
map's pin-text layers (`NAME <LEF layer>/PIN <gds> 251` in asap7.map) with the
pin names the source DEF declares on that metal. The source DEF is
RECORD_DIR/npu_top.def.gz, or the DEF of the record run.json `def_record`
names (a DEF replay). Prints one line per text layer and exits `PASS` when the
name sets agree, `FAIL` with the differences otherwise. A text layer the map
declares that carries no text and whose metal has no DEF pin is not a
difference. Every metal with a DEF pin must have a NAME mapping. It needs
the KLayout Python module and fails without it:

    uv run --no-project --with klayout==0.30.12 \\
        python -I layout/flow/tests/test-record-pin-text.py layout/records/<record>
"""
import gzip
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))  # `python -I` leaves the flow directory off sys.path
from layout_custody import CustodyError, local_layout  # noqa: E402


def declared_names(def_gz):
    """{LEF layer: pin names} out of a DEF's PINS section, in DEF order."""
    names, name = {}, None
    with gzip.open(def_gz, "rt") as f:
        in_pins = False
        for line in f:
            if line.startswith("PINS "):
                in_pins = True
            elif in_pins and line.startswith("END PINS"):
                break
            elif in_pins:
                if line.lstrip().startswith("- "):
                    name = line.split()[1]
                for metal in re.findall(r"\+ LAYER (\S+) ", line):
                    names.setdefault(metal, set()).add(name)
    assert names, f"no PINS section in {def_gz}"
    return names


def text_layers(map_path):
    """[(LEF layer, (gds layer, datatype))] of the map's `NAME <layer>/PIN` lines."""
    pairs = []
    for line in open(map_path):
        m = re.match(r"NAME (\S+)/PIN (\d+) (\d+)", line)
        if m:
            pairs.append((m[1], (int(m[2]), int(m[3]))))
    return pairs


def read_texts(gds_path, out_path):
    """Child process: the GDS read, so KLayout's warnings are captured."""
    import klayout.db as kdb

    layout = kdb.Layout()
    layout.read(gds_path)
    top = layout.top_cell()
    texts = {}
    for index in layout.layer_indexes():
        info = layout.get_info(index)
        strings = {s.text.string for s in top.shapes(index).each() if s.is_text()}
        if strings:
            texts[f"{info.layer}/{info.datatype}"] = sorted(strings)
    box = top.bbox().to_dtype(layout.dbu)
    json.dump({"dbu": layout.dbu, "top": top.name,
               "bbox_um": [round(box.width(), 3), round(box.height(), 3)], "texts": texts},
              open(out_path, "w"))


def main():
    args, copy = sys.argv[1:], None
    if "--gds" in args:
        at = args.index("--gds")
        copy = os.path.abspath(args[at + 1])
        del args[at:at + 2]
    record = os.path.abspath(args[0])
    map_path = os.path.abspath(args[1] if len(args) > 1
                               else os.path.join(HERE, "..", "asap7.map"))
    run = json.load(open(os.path.join(record, "run.json")))
    def_gz = os.path.join(record, "npu_top.def.gz")
    if not os.path.exists(def_gz):
        def_gz = os.path.join(record, "..", os.path.basename(run["def_record"].rstrip("/")), "npu_top.def.gz")
    try:
        # A stored stream: bytes that re-hash to the manifest entry, or nothing.
        gds_gz, stored = local_layout(record, gds=copy)
    except CustodyError as exc:
        sys.exit(f"FAIL: {exc}")
    assert os.path.getsize(gds_gz) > 0, f"empty GDS: {gds_gz}"
    held = (f"bytes, verified against the manifest entry sha256 {stored['sha256']}" if stored
            else "bytes compressed")
    print(f"record: {os.path.basename(record)}; gds: {os.path.basename(gds_gz)}"
          f" ({os.path.getsize(gds_gz)} {held}); def: {os.path.relpath(def_gz, record)};"
          f" map: {map_path}")

    declared = declared_names(def_gz)
    pairs = text_layers(map_path)
    unmapped = sorted(declared.keys() - {lef for lef, _ in pairs})
    if unmapped:
        sys.exit(f"FAIL: missing NAME mapping for DEF pin layers: {', '.join(unmapped)}")

    with tempfile.TemporaryDirectory() as tmp:
        out_path = os.path.join(tmp, "texts.json")
        subprocess.run([sys.executable, "-I", os.path.abspath(__file__), "--read", gds_gz, out_path],
                       capture_output=True, text=True, check=True)
        data = json.load(open(out_path))
    print(f"top cell {data['top']}, dbu {data['dbu']} um,"
          f" bbox {data['bbox_um'][0]:.2f} x {data['bbox_um'][1]:.2f} um")

    failures, mapped = [], set()
    for lef, gds in pairs:
        found = set(data["texts"].get(f"{gds[0]}/{gds[1]}", ()))
        want = declared.get(lef, set())
        mapped.add(f"{gds[0]}/{gds[1]}")
        missing, extra = want - found, found - want
        print(f"{gds[0]}/{gds[1]} ({lef}): {len(found)} distinct names, {len(want)} in the DEF")
        if missing or extra:
            failures.append(f"{gds[0]}/{gds[1]}: missing {sorted(missing)[:5]} ({len(missing)}),"
                            f" unexpected {sorted(extra)[:5]} ({len(extra)})")
    for key in sorted(set(data["texts"]) - mapped):
        failures.append(f"text outside the map's pin-text layers: {key} ({len(data['texts'][key])} names)")

    if failures:
        sys.exit("FAIL\n" + "\n".join(failures))
    print("PASS")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--read"]:
        read_texts(sys.argv[2], sys.argv[3])
    else:
        main()
