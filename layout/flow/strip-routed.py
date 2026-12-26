#!/usr/bin/env python3
"""Drop every net's detailed routing from a routed DEF (issue #82).

usage: strip-routed.py ROUTED_DEF OUT_DEF

OpenROAD's global router, in a fresh session, routes none of a DEF's nets
once they already carry detailed routing, so `estimate_parasitics
-global_routing` refuses to run on the committed routed DEF. This writes a
copy whose NETS carry their connections, USE and properties and nothing
else: placement, CTS, tracks, blockages, special nets and fillers are kept,
so the global-route wire estimate is taken over the route's own geometry.
It changes no committed file.
"""
import sys


def main(src, dst):
    out = []
    in_nets = False
    dropped = 0
    with open(src) as f:
        for line in f:
            if line.startswith("NETS "):
                in_nets = True
            elif line.startswith("END NETS"):
                in_nets = False
            s = line.lstrip()
            if in_nets and s.startswith("NEW "):
                dropped += 1
                continue
            if in_nets and "+ ROUTED" in s:
                dropped += 1
                head = line.split("+ ROUTED")[0].rstrip()
                if not head.strip() and out:
                    head = out.pop().rstrip()
                if head.strip():
                    if not head.rstrip().endswith(";"):
                        head += " ;"
                    out.append(head + "\n")
                continue
            out.append(line)
    with open(dst, "w") as f:
        f.writelines(out)
    print(f"strip-routed.py: dropped {dropped} routing lines -> {dst}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
