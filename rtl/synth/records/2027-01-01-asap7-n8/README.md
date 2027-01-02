# 2027-01-01 ASAP7 synthesis, `ARRAY_N = 8`, without the ten `SDT.ACTIVE.AUX.2` masters

Append-only record. A tool result against a predictive model, not a measurement;
this block is never fabricated. It replaces
[`../2026-10-27-asap7-n8`](../2026-10-27-asap7-n8/README.md) as the netlist the
place-and-route flow reads (#214); that record stays as it was.

| | |
|---|---|
| Design | `npu_top`, `ARRAY_N = 8`, `npu_sram_bank` black-boxed (4 instances' area excluded) |
| Cells | `asap7sc7p5t_28` @ `f970bd3`, RVT, TT, Liberty normalised by `../../make-pdk-root.sh`; the five files hash as in the 2026-10-27 record (`pdk-liberty.sha256`) |
| Tools | `klt 0.10.19.dev237+gbf6b636815bd`, Yosys 0.67+post, the build of the 2026-10-27 record |
| Result | 77,840 instances; area 7,770.82 um^2 (sequential 1,336.99); latches 0, comb loops 0 |
| Runtime | 6:03.00 wall, 295.19 s user, 3.38 s system (one job, on a dispatch worker with a load average above 30) |
| Peak memory | 498,312 kB maximum resident set (`/usr/bin/time -v`, `time-v.txt`) |
| Timing | none (`timing: null`) |

## What changed in the request

`synth-request.json` adds `constraints.dont_use`: the ten masters of the pinned
library whose SDT is drawn off an ACTIVE horizontal edge, which the adopted DRC
deck reports as `SDT.ACTIVE.AUX.2`
([decision 0008](../../../../spec/decisions/0008-sdt-active-aux-2-library-cells.md)).
Nothing else in the request or in the sources changed (`inputs.sha256`).

The envelope's `cell_exclusions` has all ten in `effective` with
`validated: true`: klt matched each name against the Liberty's cells and
passed it to `abc` as `-dont_use` (`synth_npu_top.ys`).

| Master (`_ASAP7_75t_R`) | 2026-10-27 netlist | This netlist |
|---|---:|---:|
| `OAI22xp33` | 1,278 | 0 |
| `AO33x2` | 1 | 0 |
| the other eight (`BUFx2`, `BUFx4`, `BUFx4f`, `CKINVDCx9p33`, `ICGx2p67DC`, `ICGx4DC`, `ICGx5p33DC`, `ICGx6p67DC`) | 0 | 0 |
| `OAI22xp5` | 0 | 1,278 |

Counts are the envelope's `instance_counts_by_type`, over the flattened design.
Decision 0008 counts 585 and 1 for the first two rows: those are instance
statements in the netlist text, where `npu_pe` appears once and is placed 64
times. Sixteen other cell types differ by one to three instances. The netlist
has six more instances and 0.31 um^2 more area than the one before it.

## Not established here

- No equivalence check of this netlist against the 2026-10-27 one was run.
  The bit-exact suite runs on the RTL; no gate-level simulation of this
  netlist has run.
- No timing. The larger-drive `OAI22xp5` changes load and delay; the
  place-and-route record that reads this netlist carries the predicted slacks.

## Files

`envelope.json` (klt response, verbatim), `npu_top_synth.v` (netlist; its sha256
is `netlist_sha256` in the envelope), `synth-request.json`, `inputs.sha256`
(what `../../check-fresh.sh` re-hashes), `pdk-liberty.sha256`, `time-v.txt`,
`npu_top_stats.json`, `synth_npu_top.ys`, `npu_top_blackboxes.txt`,
`klt-version.txt`, `yosys-version.txt`.

`synth_npu_top.ys` and `npu_top_stats.json` name klt's merged Liberty by the
placeholder `<klt-cache>` where the run had a home-directory path, and
`time-v.txt` names the PDK root as `<pdk-root>`. The envelope's `netlist_path`
names the scratch run directory (`rtl/synth/.klt/...`) that was copied here.

## Reproduce

```
KLT_YOSYS_TIMEOUT_S=3000 rtl/synth/synth.sh <pdk-root>
```

A first run without the variable was stopped by klt's 300 s Yosys budget while
`abc` was mapping; `abc` took 278 s of this run. `klt synthesize --check`
against this envelope needs the ASAP7 root from `make-pdk-root.sh`.
