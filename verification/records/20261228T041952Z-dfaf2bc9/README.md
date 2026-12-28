# 2026-12-28 throughput probe: the 0.10.14 request with the 4,311 refused cells folded

Append-only record (the `verification/records/` ledger's rules apply). A
tool result against a predictive timing model (ASAP7). **Not evidence for
T1 item 7**: the SDF this run used is a modified copy of the archived export.

## Why this run exists

At klt 0.10.14 the archived post-route request is refused before the build
([sibling record](../20261228T033742Z-74f6d3b2/)): 4,311 XOR/XNOR instances
whose SDF name is an escaped identifier with a single `/` cannot be carried
by the conditional-path wrapper (klayout-tools#11653), and klt will not
build a request in which an uncovered arc would simulate at zero delay
(#9513). The issue's open "Runtime" risk needs a simulator to start. klt's
documented waiver is an unconditional `IOPATH` with delay operands on the
arc, so this run gives the 4,311 cells one:

`fold-refused-cond.py` reads klt's own refusal (`error.json` of the sibling
record), and for each instance it names inserts, ahead of the `COND`
entries, `(IOPATH A Y …)` and `(IOPATH B Y …)` whose six operands are the
per-member **maximum of the two `COND` entries on the same arc** (the two
states of the other input). Every other byte of the SDF is unchanged, so
the 15,232 wrapped instances keep their state-dependent delays.

| | value |
|---|---|
| source | `simulation.ns.sdf` of the sibling record, `2cabf6a0a5b2fa72a060ea964d97ef8dd6c3aed7b85016748420a159424887fd` |
| folded copy | `495925ded7ac3d4c54777d88193402ffff916b015877211f4b42e1fa73e94a0e` (`fold-summary.json`) |
| cells folded | 4,311: 3,019 `XNOR2xp5`, 1,288 `XOR2xp5`, 4 `XNOR2x2`; 2 arcs each |
| everything else | identical to the sibling record's request (netlist, bank model, cell models, stamped bench, seed, `corner: max`) |

The fold is a timing approximation, not the SDF: a folded arc runs at the
slowest state-dependent delay for every state. #11246's curation rejected
that fold as a substitute for carrying the delays, and this record does not
propose it as one. The run is a **throughput probe only**.

## What happened

The fold cleared klt's pre-build gate: the pipeline passed the #11246 pass
without the #9513 refusal, wrote the 15,232 wrappers, and went on to the
#5296 drop of the now-twinned `COND` expressions
(`klt_sdf_cond_expression_dropped.sdf`, 04:31:10Z). It then **stalled**:
no further artifact appeared in the 54 minutes after it (klt at ~90% of one core, resident size flat, no allocation), and the run was stopped at 66 min when the operator's time budget ended. Whether it would have reached the build, and when, is not known.

No simulator started, so **simulation throughput was not measured** and
the GEMM mismatch of the 15:24 attempt was not re-checked.

## Timing (shared 16-vCPU worker, load average 15 to 40 during the run, one process)

| Stage | Wall |
|---|---|
| #2897 rename + header normalisation | 46 s |
| `COND` cells, per-cell plan + indexed `_locate`, wrapper file | 4 min 47 s |
| retyped netlist copy + annotation SDF + #5296 drop | 5 min 45 s |
| after `klt_sdf_cond_expression_dropped.sdf` | > 54 min, no artifact (stopped) |
| total | 66 min 10 s (stopped) |

This run went through `locate-index-launcher.py` (sibling record) for the
same reason as the sibling's timing column: the unmodified `_locate` would
add about 100 minutes before any of this. Everything after the #11246 pass
is the pin's own code.

Each pass that follows in the pipeline was replayed in isolation on this
run's own intermediate files (`_apply_sdf_alias_port_drop` 36 s,
physical-only drop 81 s, bus-port-source drop 8 s, internal-bus drop 50 s,
empty-delay drop 0.1 s), so the stall is not reproduced by calling the
passes on their own; it was located only by the absence of further
artifacts. Reported as a comment on
[klayout-tools#11654](https://github.com/2AMLogic/klayout-tools/issues/11654).

## Reproduce

Regenerate the SDF exactly as the sibling record does, then:

```
python3 -I fold-refused-cond.py <run>/simulation.ns.sdf \
  ../20261228T033742Z-74f6d3b2/error.json folded.ns.sdf
klt functional-verification request.json --format json
```

`request.json` is the submitted request with paths relative to this
directory and the folded SDF as `options.sdf.file`. The launcher is in the
sibling record. Expect no result within an hour on a loaded host; klt prints no progress during these passes.
