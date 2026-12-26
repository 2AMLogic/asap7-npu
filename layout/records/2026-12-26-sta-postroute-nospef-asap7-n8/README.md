# 2026-12-26 post-route multi-corner `klt sta`, `ARRAY_N = 8`: no SPEF (fallback), 2.0 ns

Append-only record. A tool result against a predictive model, not a
measurement. **Not a passing result and not an item-5 citation**: timing
fails at every corner. Produced by `layout/flow/sta-postroute.sh` with
`STA_SPEF=none` (`FLOW_TIMEOUT_S=600`): the committed routed DEF
(`layout/records/2026-12-08-asap7-n8/npu_top.def.gz`, decompressed and
verified against that record's `artifact_sha256`), the three spec corners
(`RVT_SS`, `RVT_TT`, `RVT_FF`), a propagated clock, the placeholder macro
Liberty views, and **no SPEF** (`spef_path: null`, `spef_annotation: null`,
`power_basis.parasitics: estimate_only`): wire parasitics are what OpenSTA
derives from the LEF and DEF alone, so every number here is optimistic
relative to an annotated run.

**Why it exists.** The SPEF-annotated run of the same request
(`../2026-12-26-sta-postroute-asap7-n8`) does not finish: `klt sta`'s own
pre-`read_spef` name-correlation evidence loop is quadratic in the number of
SPEF nets (klayout-tools #11351). This run has no such loop and finished in
188 s for all three corners, so it is the routed design's only three-corner
result today. It is the fallback bound, recorded so the failing corners and
paths are on record while the annotated run stays open (issue #81).

## Results (all three corners `timing_status: "constrained"`,
`constraint_completeness: "complete"`, `clock_mode: "propagated"`, period
2.0 ns, I/O delays 0.0 ns)

| Corner | WNS setup (ns) | TNS setup (ns) | WNS hold (ns) | fmax (MHz) | Setup viol. | Hold viol. | Max clock latency (ns) |
|---|---|---|---|---|---|---|---|
| RVT_SS | -0.62705 | -23.4943 | -0.34520 | 380.655 | 70 | 212 | 0.47538 |
| RVT_TT | +0.24534 | 0 | -0.23841 | 569.910 | 0 | 212 | 0.30640 |
| RVT_FF | +0.67980 | 0 | -0.17746 | 757.463 | 0 | 217 | 0.21608 |

**Setup fails at SS** (worst `u_ctrl/_2266_/QN -> u_rq/_28969_/D`, -0.627 ns;
at TT and FF the same endpoint has +0.245 ns and +0.680 ns). **Hold fails at
all three corners** on the same boundary path,
`wb_adr_i[2] -> u_banks/g_bank_1_u_bank/rw_addr[0]` (-0.345, -0.238,
-0.177 ns): an input with a 0.0 ns input delay through one OAI and one
inverter (0.082 ns of data path at SS) into a bank-macro address pin, against
a clock that the propagated tree delivers 0.22 to 0.48 ns late at the macro.
That is the flow's stated input (`input_delay_ns: 0`) meeting a propagated
clock: a boundary-condition result to resolve in closure work (an input
delay or hold buffering on the bank inputs), not a wire-parasitics one.

The spec's 1.0 ns target is not evaluated by a separate run: SS fails at
2.0 ns with optimistic parasitics, so 1.0 ns cannot close.

**Macro-arc treatment.** The four `npu_sram_bank` instances are timed, not
blackboxed (`blackboxed_cells: []`), with the placeholder Liberty views
(RULE lib-anchored-placeholder-v1) read at every corner; their arcs are in
every aggregate, so any number through a macro pin is a placeholder result.
Per-instance worst paths are in `instance_paths`: the worst path into each
bank has positive setup slack at every corner (`u_ctrl/_2308_/QN ->
u_banks/g_bank_0_u_bank/rw_addr[9]`, +0.844 ns at SS). Every hold path
named above ends on a macro pin with the placeholder hold check.

**FF caveat.** The RVT_FF corner is provisional: its deck includes
`SIMPLE_RVT_FF_nldm_211120`, whose header says 0.7 V / 25 C rather than the
corner's 0.77 V / 0 C (spec/npu.md, PVT corners); the file is made mergeable
by `layout/flow/sta-add-corners.sh`'s header rule and nothing else is
edited. The FF numbers are a disclosure, not a ratified sign-off corner.

No clock uncertainty, no timing derate, no SDF (`sdf: null`).

## Files

`sta-request.json` (the committed `layout/flow/sta-postroute-request.json`
at 2.0 ns without `spef`), `sta.json` (the `klt sta` response, verbatim),
`openroad-logs/` (the three per-corner engine transcripts klt retained),
`inputs.sha256`, `tool-versions.txt` (klt 0.10.12 `90e4f507`, OpenROAD
`26Q3-1510-g6cb3f2b704`, the normalised PDK Liberty and LEF hashes, the
decompressed DEF's sha256), `time-v.txt`, `run.json`.

Wall time 188.05 s for the whole request; host-side klt peak RSS 307,200 KiB
(the engine runs in the `openroad` wrapper's container and is not in that
figure). The host was shared and loaded (load average 52 to 82 over the
run).

Reproduce: `layout/flow/sta-postroute.sh` with `STA_SPEF=none` (see its
header). `klt sta <record>/sta-request.json --check <record>/sta.json` is the
`klt`-side check; it needs the staged inputs the script rebuilds.
