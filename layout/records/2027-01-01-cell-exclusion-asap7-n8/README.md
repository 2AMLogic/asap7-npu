# 2027-01-01 8 x 8 route without the ten `SDT.ACTIVE.AUX.2` masters, `ARRAY_N = 8`: finished

Append-only record. A tool result against a predictive model (ASAP7), not a
measurement; this block is never fabricated.

**Outcome: `finished`.** `klt place-and-route` exited 0 with `status: ok`, 0
router violations, and the routed GDS, DEF and post-route netlist are in this
record. It is the first route of the netlist synthesized without the ten
library masters of [decision 0008](../../../spec/decisions/0008-sdt-active-aux-2-library-cells.md),
and the first route at klt `557ca43a`. No instance of any of the ten is in
the DEF or the stream.

| | |
|---|---|
| Design | `npu_top`, `ARRAY_N = 8`, from `rtl/synth/records/2027-01-01-asap7-n8/` |
| Source | `5817b4b7`, job `rs-20270101T235000Z-5817b4b7-1956f9b496dfb1b1ca6d9a7804ad6b12-s00` |
| Host | on-demand `m6i.4xlarge`, 16 vCPU, 16 OpenROAD threads, the only job on its instance |
| Tools | klt `557ca43a` (`flow/batch-requirements.txt`), OpenROAD `26Q4-1310-g98c6045c72`, Yosys 0.68+ (`tool-versions.txt`) |
| Runtime | 30:19 wall (1,819.45 s); klt's DEF-to-GDS step 373 s |
| Peak memory | 9,501,068 KiB, process-tree sample (`peak-rss.txt`); `/usr/bin/time -v` reports 9,500,152 KiB |

## What changed in the request

`request.json` against `../2027-01-01-deck-grid-asap7-n8/request.json`, the
route attested for item 2 until now: two keys, and nothing else.

| Setting | January 1 deck-grid route | This route |
|---|---|---|
| `library.dont_use` | absent | the ten masters, copied from the synthesis record's `constraints.dont_use` |
| `library.cts_buffer` | `BUFx4_ASAP7_75t_R`, one of the ten | `BUFx5_ASAP7_75t_R` |

Two inputs outside the request differ as well, so this is not a one-variable
comparison with that route:

- **The netlist.** `npu_top_pnr_in.v` is prepared from
  `rtl/synth/records/2027-01-01-asap7-n8`, which maps without the ten masters
  (1,278 `OAI22xp5` where the netlist before had 1,278 `OAI22xp33`).
- **The klt pin**, `557ca43a` in place of `6d58cf55`. The same request and
  netlist at the pin before are in
  [`../2027-01-01-cell-exclusion-6d58cf55-asap7-n8`](../2027-01-01-cell-exclusion-6d58cf55-asap7-n8/README.md).
  The two DEFs differ (655,127 against 659,579 components), so the pin changes
  the placed design and not only the DEF-to-GDS step. One difference the
  reports show is the `HB*xp*_ASAP7*` default exclusion below.

## The excluded masters

`report.json` `cell_exclusions` lists the ten in `requested` and in
`effective`, with `validated: true`. `effective` has an eleventh entry the
request does not name: the pattern `HB*xp*_ASAP7*`, a `library_defaults`
exclusion of klt `557ca43a` that the report lists as lifted for hold repair.
The route at the pin before has no library default. [`sdt-aux2-cell-counts.py`](../../studies/sdt-aux2-cell-counts.py)
on this stream and DEF gives `total: 0` and
`DEF instances of affected library masters: 0`
([log](../../drc-attribution/records/2027-01-02-cell-exclusion-asap7-n8/sdt-cell-counts.txt));
on the January 1 route it gave 8,465. The clock tree has 848 `BUFx5` buffers
(`clkbuf_*` components of the DEF).

## The stream

| File | Raw size | sha256 of the committed file |
|---|---|---|
| `npu_top.gds.gz` | 141,803,216 bytes | `fcfc8f6d3d38d4e0158aa473a0378ff26d1ced402237ac99352e776eae61304f` |
| `npu_top.def.gz` | 131,762,705 bytes | `67437f4014706b07894ca3ddb400ed39055c2083a95bfaed717fba8239ac82cb` |
| `npu_top_postroute.v` | 341,336 lines | `3b2d588c178f1872b45994b71e5045f09bada35d1b283eb119bf64b50a99c299` |

DEF: `COMPONENTS 655127`, `PINS 94`, `NETS 80391`, `SPECIALNETS 2`, 1000
database units per micron. GDS: 0.00025 um per database unit
(`report.json` `gds_dbu_um`), `layer_map.resolution: exact`,
`gds_view_rounding.status: exact` with no view listed.

The GDS was read back with `flow/tests/test-record-pin-text.py` (KLayout
0.30.12): the pin names on the text layers are the DEF's, and the test passes.

## The route

Global routing and 14 detailed-route iterations. Violations by the router's
own check: 46,764, 10,944, 10,527, 2,017, 634, 305, 136, 78, 15, 9, 4, 3, 3,
0. 80,391 nets, wirelength 304,431 um, 744,936 vias, 0 antenna violations.

## The DEF-to-GDS step

From `klt.stderr.txt` and `report.json`.

| Pass | Time | Result |
|---|---|---|
| `def_read` | 11.7 s | |
| `library_merge` | 70.9 s | 0.9 s at the pin before |
| `single_pin_nets` | 25.5 s | |
| `min_area_repair` | 21.0 s | `clean`, 0 patches |
| `power_stack_repair` | 16.6 s | `repaired`: 13,223 patches; 0 of 1,488 M3 stub spacings left |
| `m4_grid_repair` | 5.1 s | `violations`: 521 targets, 510 repaired, 11 left |
| `via_pad_trim` | 212.5 s | `trimmed`: 6 pads trimmed, 5 left |
| `dbu_refine` | 0.0 s | 6.5 s at the pin before |
| `gds_write` | 7.1 s | |

## What did not close

- **`m4_grid_repair` left 11 targets**, 15 on the January 1 route. Each is a
  router V3/V4 stack off the M4 track
  ([`def-offtrack-m4.txt`](../../drc-attribution/records/2027-01-02-cell-exclusion-asap7-n8/def-offtrack-m4.txt)).
- **The tip check reports 26 hits, all on via landing pads**: 17 `M1.S.5`
  and 9 `M3.S.2` (`report.json` `via_pad_trim.tip_check`), 24 on the January 1
  route.
- **Whether wiring touches the macro supply pins was not measured**
  (first `report.json` warning).
- **Antenna repair did not run** (`antenna_diode: null`); the check ran.
- No metal density fill, and density rules are not evaluated.

The DRC verdict of this stream, and the cause of each remaining marker, are in
[`../../README.md`](../../README.md#drc) and
[`../../drc-attribution/records/2027-01-02-cell-exclusion-asap7-n8/`](../../drc-attribution/records/2027-01-02-cell-exclusion-asap7-n8/README.md).

## Predicted timing

Predicted against ASAP7 at the 2.0 ns flow input, with estimate-only
parasitics. No target is claimed met. Slacks in ns.

| Corner | Setup | Hold | Setup, January 1 route | Hold, January 1 route |
|---|---|---|---|---|
| `RVT_SS` | -0.62537 | -0.10042 | -0.61924 | -0.12062 |
| `RVT_TT` | 0.24412 | -0.07144 | 0.24726 | -0.08551 |
| `RVT_FF` (provisional) | 0.66551 | -0.05301 | 0.67641 | -0.06374 |

The macro Liberty views are placeholders, so no slack through a memory bank is
a memory timing result. No OpenRCX extraction or post-route `klt sta` has run
on this DEF; the item 5 records are on the December 28 DEF.

## Not established here

- No equivalence check or gate-level simulation of the new netlist has run;
  the bit-exact suite runs on the RTL.
- One job ran; no second job has reproduced the bytes.
- No LVS has run on this route.

## Reproduce

From the repo root at `5817b4b7`:

```
<2am>/infra/aws/repo-script-submit.py --source-dir . --script layout/flow/batch-route.sh \
    --shard "2027-01-01-cell-exclusion 6600 VIA_IN_PIN=M1:M2 VIA_PAD_MAX_PLACEMENTS=1000000" \
    --output layout/records/2027-01-01-cell-exclusion-asap7-n8 --issue 214 --capacity on-demand --pip py7zr \
    --requirements layout/flow/batch-requirements.txt --wait-for-capacity 600
```

`batch-run.json`, `batch-status.json` and `batch-harness.log` are the job's
own records.
