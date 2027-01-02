# 2027-01-01 8 x 8 route without the ten `SDT.ACTIVE.AUX.2` masters, at the previous klt pin: finished

Append-only record. A tool result against a predictive model (ASAP7), not a
measurement; this block is never fabricated.

**Outcome: `finished`.** The comparison for
[`../2027-01-01-cell-exclusion-asap7-n8`](../2027-01-01-cell-exclusion-asap7-n8/README.md):
the same commit, netlist and request, with klt `6d58cf55`, the pin of the
January 1 deck-grid route, in place of `557ca43a`. `klt place-and-route`
exited 0 with `status: ok` and 0 router violations. This stream is not
attested.

| | |
|---|---|
| Design | `npu_top`, `ARRAY_N = 8`, from `rtl/synth/records/2027-01-01-asap7-n8/` |
| Source | `5817b4b7`, job `rs-20270101T235000Z-5817b4b7-8fd90eba285403c3c6abd38eb26d0d6c-s00` |
| Host | on-demand `m6i.4xlarge`, 16 vCPU, 16 OpenROAD threads, the only job on its instance |
| Tools | klt `6d58cf55` (`flow/batch-route-6d58cf55-requirements.txt`), OpenROAD `26Q4-1310-g98c6045c72`, Yosys 0.68+ (`tool-versions.txt`) |
| Runtime | 28:17 wall (1,697.12 s); klt's DEF-to-GDS step 301 s |
| Peak memory | 9,478,720 KiB, process-tree sample (`peak-rss.txt`); `/usr/bin/time -v` reports 9,477,340 KiB |

`request.json` is byte for byte the other record's (`inputs.sha256` in both).

## Against the route at the new pin

| | This route, `6d58cf55` | `557ca43a` |
|---|---:|---:|
| DEF components | 659,579 | 655,127 |
| DEF nets | 80,453 | 80,391 |
| Detailed-route iterations | 11 | 14 |
| Wirelength | 303,805 um | 304,431 um |
| Vias | 743,371 | 744,936 |
| `m4_grid_repair` targets / repaired / left | 520 / 510 / 10 | 521 / 510 / 11 |
| `power_stack_repair` M3 stub spacings left | 0 of 1,488 | 0 of 1,488 |
| `via_pad_trim` pads trimmed / left | 6 / 5 | 6 / 5 |
| `tip_check` hits (`M1.S.5`, `M3.S.2`) | 27 (22, 5) | 26 (17, 9) |
| `gds_view_rounding` | not reported at this pin | `exact` |
| Predicted setup, `RVT_SS` / `RVT_TT` / `RVT_FF` | -0.61987 / 0.24728 / 0.69667 ns | -0.62537 / 0.24412 / 0.66551 ns |
| Predicted hold, `RVT_SS` / `RVT_TT` / `RVT_FF` | -0.09772 / -0.06951 / -0.05159 ns | -0.10042 / -0.07144 / -0.05301 ns |

The two DEFs differ, so the pins do not produce the same placed design from
one request. One difference the two `report.json` files show:
`cell_exclusions.library_defaults` is empty here and `["HB*xp*_ASAP7*"]` at
`557ca43a`, where it is listed as lifted for hold repair. Whether that alone
accounts for the different DEF is not established here.

Router violations per iteration: 46,115, 10,999, 10,241, 1,910, 666, 296,
131, 75, 14, 2, 0. 0 antenna violations.

## The stream

| File | Raw size | sha256 of the committed file |
|---|---|---|
| `npu_top.gds.gz` | 150,050,198 bytes | `a495373d259e958224bd4524ef13fae9783b7b5f0bb3c878f89175193809907f` |
| `npu_top.def.gz` | 132,003,700 bytes | `b2a5df8c67734e6d3b28fc73939c0a751e8837de0009c4d3fb06e0e5bf03a7b2` |
| `npu_top_postroute.v` | 341,528 lines | `c19b6e31dd69cd20f0b8a818e38bb3f4075195fda4b77d7b219b23e4b22e0c83` |

0.00025 um per database unit, `layer_map.resolution: exact`; the pin names
read back with `flow/tests/test-record-pin-text.py` (KLayout 0.30.12) are the
DEF's. No instance of the ten excluded masters is in the DEF or the stream
([log](../../drc-attribution/records/2027-01-02-cell-exclusion-asap7-n8/sdt-cell-counts-6d58cf55.txt)).
The grid is refined at writeout at this pin, so this stream keeps the merge's
1 nm rounding of the library's gate shapes
([klayout-tools#12174](https://github.com/2AMLogic/klayout-tools/issues/12174)).

Predicted timing is against ASAP7 at the 2.0 ns flow input with estimate-only
parasitics; no target is claimed met, and the macro Liberty views are
placeholders.

## Reproduce

From the repo root at `5817b4b7`:

```
<2am>/infra/aws/repo-script-submit.py --source-dir . --script layout/flow/batch-route.sh \
    --shard "2027-01-01-cell-exclusion-6d58cf55 6600 VIA_IN_PIN=M1:M2 VIA_PAD_MAX_PLACEMENTS=1000000 KLT_REQUIREMENTS=layout/flow/batch-route-6d58cf55-requirements.txt" \
    --output layout/records/2027-01-01-cell-exclusion-6d58cf55-asap7-n8 --issue 214 --capacity on-demand --pip py7zr \
    --requirements layout/flow/batch-route-6d58cf55-requirements.txt --wait-for-capacity 600
```
