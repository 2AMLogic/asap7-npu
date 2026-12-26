# 2026-12-26 post-route multi-corner `klt sta`, `ARRAY_N = 8`: SPEF-annotated, 2.0 ns: did not finish

Append-only record. A tool result against a predictive model, not a
measurement. **Outcome `did_not_finish`**: `klt sta` was stopped by the
600 s flow timeout in its first corner (RVT_SS) and wrote no report
(`klt_exit_code: 124`, no `sta.json`). It is not an item-5 citation. The
request is the one item 5 needs, so the record keeps its inputs and the
reproducible SPEF derivation for the run that will finish.

Produced by `layout/flow/sta-postroute.sh` with `FLOW_TIMEOUT_S=600`:
the committed routed DEF (`layout/records/2026-12-08-asap7-n8/npu_top.def.gz`,
decompressed and verified against that record's `artifact_sha256`; the
decompressed sha256 is in `tool-versions.txt`), the three spec corners, a
propagated clock, period 2.0 ns, the placeholder macro Liberty views, and
the SPEF derived here.

## The SPEF derivation (finished, reproducible)

`layout/flow/sta-postroute-rcx.tcl` runs OpenROAD's own extractor
(`extract_parasitics`, OpenRCX) on the DEF and the LEF views alone: the
PDK root's tech and cell LEF and the macro's abstract LEF, no GDS and no
DEF-to-GDS merge, so it does not need a layer-mapped stream. The rules file
is ORFS's `rcx_patterns.rules` for ASAP7. Docker read it from
`openroad/orfs@sha256:bb7f3169…` and the runner verified its SHA-256 as
`32a117e5e866d3de1406e8f18d65b6f1857781f156638941a4769e25ef5252cc`.
The extraction engine came from `openroad` on PATH. Its recorded version
is `26Q3-1510-g6cb3f2b704`. The archive's `openroad-image` field was
printed from the rules-image constant. Engine image identity is unverified.

Two passes (`spef-derivation/`): 24.4 s and 23.0 s wall each, one
interconnect corner (the rules file's defaults, `MinMax0`), 80,291 nets
extracted into 444,583 RC segments and 770,567 coupling capacitances
(`rcx-1.log`, `rcx-2.log`). The two SPEFs are **byte-identical apart from
OpenROAD's `*DATE` line**: without it both hash to
`86261468705a3708801d2399c21933236ab854e3f583313b04d11a04cf418600`
(`spef-derivation/determinism.txt`). The first pass is committed as
`npu_top.spef.gz` (108 MB raw, 80,118 `*D_NET` blocks, the routed nets of
the DEF).

This is an OpenRCX pattern-model extraction on a predictive PDK, not a
foundry-validated one: T1 evidence, not sign-off.

## Why `klt sta` did not finish

`klt sta` 0.10.12 annotates the SPEF only after an evidence block counts
name correlation, and its SPEF-side loop looks each of the 80,118 SPEF net
names up with one `get_nets -quiet`. Replayed on the same loaded design,
that loop took 48 s for its first 10,000 names and 339 s to reach 20,000:
the cost per lookup grows with the number made, so it does not complete on
this design. `read_spef` of the same file takes 16 s. The retained engine
log (`openroad-logs/`) ends after `===KLT_STA_PORT_CHECK_END===`, the last
marker before that loop. Filed as klayout-tools #11351. An earlier run of
the same request with a 1700 s timeout stopped in the same corner.

The no-SPEF run of the same design and request
(`../2026-12-26-sta-postroute-nospef-asap7-n8`) has no such loop and
finished in 188 s; its result, and the failing corners and paths, are there.

## Files

`sta-request.json` (the committed `layout/flow/sta-postroute-request.json`
at 2.0 ns), `npu_top.spef.gz`, `spef-derivation/` (both engine logs, both
`/usr/bin/time -v` outputs, `determinism.txt`), `openroad-logs/` (the
first corner's retained transcript and invocation record),
`inputs.sha256` (request, template, Tcl, macro LEF and Liberty views, the
committed DEF, the synthesis netlist), `tool-versions.txt` (klt 0.10.12
`90e4f507`, OpenROAD `26Q3-1510-g6cb3f2b704`, the image digest, the rules
file hash, the normalised PDK Liberty and LEF hashes), `time-v.txt`,
`run.json`.

`klt sta` wall time 605.01 s to the timeout; host-side klt peak RSS
663,368 KiB (the engine runs in the `openroad` wrapper's container and is
not in that figure). Host load average 65 to 19 over the run.

Reproduce: `layout/flow/sta-postroute.sh` (see its header). With a `klt`
that finishes the name-correlation loop, the same command produces the
three-corner SPEF-annotated report; nothing else in the record needs to
change.
