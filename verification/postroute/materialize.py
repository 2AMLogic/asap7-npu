"""Prepare a verified post-route request and an SDF in the ASAP7 models' ns unit."""

import gzip
import hashlib
import json
from decimal import Decimal
from pathlib import Path
import re
import shutil
import sys


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def verify(path, expected):
    if digest(path) != expected:
        sys.exit(f"SHA-256 mismatch: {path}")


# OpenSTA writes one arc or timing check per line (possibly inside COND).
# Match its numeric operands after the keyword so PVT, port indices and
# condition expressions retain their original spelling.
TIMED_ENTRY = re.compile(
    r"\((?:IOPATH|INTERCONNECT|SETUP|HOLD|SETUPHOLD|RECOVERY|REMOVAL|RECREM|WIDTH|PERIOD|SKEW)\s"
)
OPERAND = re.compile(r"\(([-+.0-9:eE]+)\)")


def ns_operand(match):
    values = match[1].split(":")
    members = (format(Decimal(v).scaleb(-3), "f") if v else "" for v in values)
    return "(" + ":".join(members) + ")"


def write_simulation_sdf(source, destination):
    """Convert the recorded OpenSTA ps stream without rounding to simulator ticks."""
    scale_seen = False
    with source.open() as src, destination.open("w") as dst:
        for line in src:
            if line.lstrip().startswith("(TIMESCALE"):
                if line.strip() != "(TIMESCALE 1ps)" or scale_seen:
                    raise ValueError(f"unexpected OpenSTA TIMESCALE: {line.strip()}")
                line = line.replace("1ps", "1ns")
                scale_seen = True
            elif entry := TIMED_ENTRY.search(line):
                start = entry.end()
                line = line[:start] + OPERAND.sub(ns_operand, line[start:])
            dst.write(line)
    if not scale_seen:
        raise ValueError("missing OpenSTA TIMESCALE")


def materialize(record, output, testcase):
    template = Path(__file__).with_name("functional-verification-request.json")
    request = json.loads(template.read_text())
    run = json.loads((record / "run.json").read_text())
    route = Path(run["route_record"])
    netlist = route / "npu_top_postroute.v"
    # Path also normalizes ./ in the digest keys of older export records.
    route_hashes = {Path(k): v for k, v in run["route_record_sha256"].items()}
    verify(netlist, route_hashes[netlist])

    sdf = run["sdf"]
    archive = record / sdf["file"]
    verify(archive, sdf["sha256_gz"])
    stream = output.parent / "export.sdf"
    with gzip.open(archive, "rb") as src, stream.open("wb") as dst:
        shutil.copyfileobj(src, dst)
    verify(stream, sdf["sha256_stream"])

    simulation = output.parent / "simulation.ns.sdf"
    write_simulation_sdf(stream, simulation)
    simulation.with_suffix(".sdf.sha256").write_text(f"{digest(simulation)}  {simulation.name}\n")

    request["sources"] = [str(netlist.resolve())] + [
        str((template.parent / name).resolve()) for name in request["sources"]
    ]
    bench = request["testbench"]
    bench["search_path"] = str((template.parent / bench["search_path"]).resolve())
    if testcase:
        bench["testcase"] = testcase
    request["options"]["sdf"]["file"] = str(simulation.resolve())
    output.write_text(json.dumps(request, indent=2) + "\n")


if __name__ == "__main__":
    materialize(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
