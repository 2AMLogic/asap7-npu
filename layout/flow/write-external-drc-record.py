#!/usr/bin/env python3
"""Describe the DRC worker (`host`, run on the worker in the klt environment)."""
import json
import os
import socket
import sys


def host():
    from klayout_tools.env_provenance import opaque_host_id

    with open("/proc/meminfo", encoding="utf-8") as fh:
        mem_kib = next(int(line.split()[1]) for line in fh if line.startswith("MemTotal:"))
    with open("/proc/loadavg", encoding="utf-8") as fh:
        load = " ".join(fh.read().split()[:3])
    print(json.dumps({"id": opaque_host_id(socket.gethostname()), "cpu_cores": os.cpu_count(),
                      "ram_gib": round(mem_kib / 1048576, 1), "load": f"load average before {load}"}))


if __name__ == "__main__":
    if sys.argv[1:] == ["host"]:
        host()
