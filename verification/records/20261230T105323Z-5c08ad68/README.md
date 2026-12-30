# 2026-12-30 smoke test: klt accepts an SDF-annotated report on the post-route n8 design

Append-only record. Tool results against a predictive timing model (ASAP7);
nothing here is a measurement.

**Outcome: `test_workload_mm_smoke` passed bit-exactly and klt 0.10.16
returned a report ([`fv.json.gz`](fv.json.gz), exit 0) with
`environment.sdf.annotated: true`.** The transcript holds no `intermodpath`
diagnostic. **One of 11 tests ran, so item 7 stays `unmet`** and the manifest
does not cite this report.

- Unmodified pin. Netlist and SDF are the simulation copies
  `verification/postroute/prepare_sim.py` derives at commit `d883e04fd6ca3c2f594ab9d4f74c2b82d9fb91dc`
  ([digests and rewrite counts](simulation-inputs.json)): 4,856 internal bus
  bits on scalar wires, 215 port loads behind zero-delay buffers, no delay
  value changed.
- `partial: true`: klt dropped 133,643 `COND`-expression `IOPATH` entries
  (unconditional arcs kept) and 4,585 timing checks, and renamed 53,498
  instances. The extraction left 864 drivers unannotated. The bank pins are
  annotated; the bank internals are zero-delay.
- Route: the December 8 netlist with the December 26 routed-SPEF export,
  library corner `RVT_SS`, triplet member `max`. It is **not** the route of
  item 2's stream.
- Runtime: 1 h 02 min wall, 2,406,712 KiB (2.30 GiB) peak RSS. The test's 2,915 s of wall time
  include annotation.
- klt's report hashes the raw files of the run. The copies here have checkout
  and home paths replaced, so their digests differ.

Replay: check out the commit above and run
`TESTCASE=test_workload_mm_smoke verification/postroute/run.sh`.
