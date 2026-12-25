# 2026-12-07 ASAP7 place-and-route rerun, `ARRAY_N = 8`: did not finish

Append-only record. A tool result against a predictive model, not a measurement.

**Outcome: `did_not_finish`**, like the run it repeats. This is the second shard
of the same `repo-script` submission as `2026-12-07-asap7-n8`: the same source
tarball (sha256 in `run.json`), unpacked on a second on-demand `m6i.4xlarge`,
16 vCPU, 16 OpenROAD threads, at the same time. It exists to show what a
clean-clone rerun of the flow reproduces; read `../2026-12-07-asap7-n8/README.md`
for the run itself.

| | |
|---|---|
| Outcome | `klt` exit 124 at the flow's 6600 s timeout, in the detailed router's 45th iteration (iterations 0 to 43 complete in the transcript) |
| Job | `rs-20261207T171042Z-e3828f9b-s01`, image `ami-08688417b66e0c74d` |
| Tools | `klt 0.9.0`, OpenROAD `26Q4-1310-g98c6045c72`, Yosys 0.68+ |
| Wall | 1:50:00 (`time-v.txt`) |
| Peak memory | 12,045.59 MB as the tool reports it at its last complete iteration (`DRT-0267`); `run.json`'s `peak_rss_kib` is `/usr/bin/time`'s smaller figure for the reason given in the first record |

## What the rerun reproduced

Compared with `2026-12-07-asap7-n8`, after replacing the job-specific path:

- The floorplan, place and CTS transcripts are identical apart from their
  `Runtime:` lines.
- The route transcript reports the same DRC violation count at each of its 44
  completed iterations, 0 through 43 (49,974 down to 396). The first record's
  transcript runs one iteration further (395 at 44); this one is cut earlier
  because the kill caught the stream at a different point.
- Within the part both route transcripts reach, the only differing lines are
  the `elapsed time` and `cpu time` ones.

So the flow is deterministic for this input on this instance type and thread
count, as far as a run that did not finish can show: two independent clean
clones agreed at every step both of them reached. A routed stream was not
produced, so this record makes no claim about GDS bytes.

## Files

As in `2026-12-07-asap7-n8`; the route transcript is
`openroad-logs/97516595f5b24bd986967f8d50f5ebdd/stdout.log`.
