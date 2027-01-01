# 2026-12-30 smoke test: klt 0.10.16, post-route n8, SS SDF, rewritten simulation copy

Append-only record. Tool results against a predictive timing model (ASAP7);
nothing here is a measurement.

**Outcome: `test_workload_mm_smoke` passed bit-exactly and klt refused the
report (exit 1).** 29 nonzero `INTERCONNECT` entries did not annotate, so
this is not evidence for item 7. The other ten tests did not start.

- The unmodified pin ran the whole request: no launcher, and preparation took
  about 3 min from start to `vvp`.
- None of the 28 arcs rejected on December 29 (24 internal bus bits, 4
  `wb_sel_i` bits) was rejected.
- The 29 rejected entries are from `wb_adr_i[2:3]` and `wb_dat_i[0:3]`, read
  through `assign h_word[..]` / `assign h_wdata[..]`
  ([list](failing-interconnects.txt)). They raised no diagnostic on December 29.
  The cause of the difference is not established. Annotating the same build
  with only the deferred port file, or after the 58 neighbouring or 876 bank
  entries of the main file, gave no diagnostic.
- Netlist and SDF are simulation copies of the routed pair
  ([digests and rewrite counts](simulation-inputs.json)); the script is
  `verification/postroute/prepare_sim.py` at commit `b424efa549064a779e523d2a76894be7f8d5585a`.
- klt dropped 133,643 `COND`-expression `IOPATH` entries (the unconditional
  arcs are kept) and 4,585 timing checks. The extraction left 864 drivers
  unannotated. The bank model has zero-delay internals.
- Route: the December 8 netlist with the December 26 routed-SPEF export. It is
  **not** the route of item 2's stream.

Replay: check out the commit above and run
`TESTCASE=test_workload_mm_smoke verification/postroute/run.sh`.
