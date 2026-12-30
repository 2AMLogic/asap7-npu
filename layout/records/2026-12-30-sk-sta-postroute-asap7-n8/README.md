# 8 × 8 timing-closure trials, December 30: 2.0 ns still fails

Predicted results against ASAP7, a predictive PDK. This block is never
fabricated. The closest route misses the 2.0 ns fallback by 0.175 ns of SS
setup and at most 0.023 ns of hold. The December 28 route missed SS setup by
1.151 ns. Item 5 gets no STA citation.

## Extracted SPEF, three corners, 2.0 ns

Worst slack in ns, violating endpoints in parentheses. Every run reports
`annotation_complete: true` at each corner, a propagated clock and no
unconstrained inputs, endpoints or unclocked registers.

| Route | Adders | ABC delay target | Repair corner, setup / hold margin (ns) | SS setup | SS hold | TT setup | TT hold | FF setup | FF hold |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| [December 28](../2026-12-29-mapped-fallback-sta-postroute-asap7-n8/) | Yosys default | none | TT, none | −1.151 (181) | +0.041 | −0.079 (31) | +0.010 | +0.453 | −0.004 (11) |
| [`ssrepair`](../2026-12-30-ssrepair-sta-postroute-asap7-n8/) | Yosys default | none | SS, 0.4 / 0.02 | −0.352 (60) | +0.025 | +0.443 | +0.014 | +0.824 | −0.002 (7) |
| [`ks`](../2026-12-30-ks-sta-postroute-asap7-n8/) | Kogge-Stone | none | SS, 0.4 / 0.02 | −0.170 (31) | −0.031 (27) | +0.567 | −0.035 (101) | +0.931 | −0.036 (163) |
| **`sk`** (this record) | Sklansky | 1.0 ns | SS, 0.4 / 0.02 | **−0.175 (123)** | **−0.013 (1)** | +0.583 | −0.022 (4) | +0.922 | −0.023 (19) |

- Setup: the worst SS path is `u_ctrl/_1999_/QN` to `u_rq/_26879_/D`, in the
  requantizer's round-and-saturate logic. TT and FF meet setup.
- Hold: the worst path is `wb_adr_i[13]` to `u_banks/_1856_/D` at all three
  corners. Both I/O delays are 0 ns, against a propagated clock.
- Raising the hold margin to 0.06 ns ([`ks-hold`](../2026-12-30-ks-hold-asap7-n8/),
  [`sk-hold`](../2026-12-30-sk-hold-asap7-n8/)) left the router-estimate setup unchanged
  and made router-estimate hold worse. No
  extracted STA was run on either.
- All four banks' placeholder Liberty arcs count toward these slacks. They
  are not a memory timing result. `SIMPLE_RVT_FF` has a 0.7 V / 25 °C header
  in the 0.77 V / 0 °C group, so FF is provisional
  ([spec](../../../spec/npu.md#pvt-corners)).

The 1.0 ns target is in the
[target record](../2026-12-30-sk-target-sta-postroute-asap7-n8/).

## Synthesis and route settings

All four STA runs use the same RTL, a 2.0 ns clock and 0 ns I/O delays.
The Sklansky request sets `clock_period_ns: 1.0` to give ABC the
[spec's 1 GHz target](../../../spec/npu.md#predicted-clock-post-route-sta-slow-corner)
during technology mapping. Its [Yosys script](../../../rtl/synth/records/2026-12-30-sk-asap7-n8/synth_npu_top.ys)
passes `-D 1000` ps. The [Kogge-Stone](../../../rtl/synth/records/2026-12-30-ks-asap7-n8/synth_npu_top.ys)
and [October 27](../../../rtl/synth/records/2026-10-27-asap7-n8/synth_npu_top.ys)
scripts omit `-D`. Each higher hold-margin run uses its parent route's
synthesis record and ABC setting.

The slack change reflects the combined settings. The Sklansky comparison
cannot isolate the effect of adder topology or route repair because the ABC
delay target also changed. The December 30 routes also use the revised
[netlist preparation](../2026-12-30-prep-netlist-asap7-n8/).

- **Synthesis** requests klt's `arithmetic.adders`
  ([Sklansky](../../../rtl/synth/records/2026-12-30-sk-asap7-n8/),
  [Kogge-Stone](../../../rtl/synth/records/2026-12-30-ks-asap7-n8/)). klt
  proved each substituted adder width (9, 10, 13, 32, 34, 50) equivalent to
  `a + b + cin`. **Whole-netlist equivalence to the RTL was not run**, and
  neither was gate-level simulation.
- **Route** sets `pdk.corner: RVT_SS` with repair margins. The default request
  is unchanged.

Items 1 and 2 still cite the October 27 netlist and its stream. A passing
route on a new netlist would need those citations revisited.

## Reproduce

### Route inputs

Check all five route inventories from the repository root. The four shortened
records now include their prepared netlists. To recover the omitted files,
`prep-netlist.sh` ran on the recorded synthesis inputs
with the pinned Liberty views and local Yosys `0.67+post`. Restoring the
batch Yosys `0.68+` version comment from the Sklansky input produced the
exact SHA-256 in each original inventory. The same check on Sklansky
reproduced the committed file byte for byte.

```sh
for route in ks ks-hold sk sk-hold ssrepair; do
  (cd "layout/records/2026-12-30-${route}-asap7-n8" && sha256sum -c inputs.sha256) || exit 1
done
```

### Restore the two comparison DEFs

The [Kogge-Stone](../2026-12-30-ks-asap7-n8/batch-status.json) and
[default-adder](../2026-12-30-ssrepair-asap7-n8/batch-status.json) records
identify their original batch jobs. With read access to the job bucket,
use the AWS CLI with the fleet's `batch-runner-submit` profile. The
[restore tool](../../flow/restore-route-def.py) reads the job ID and fetches
only `outputs/files/<route>/npu_top.def.gz`. It checks the compressed bytes
against the route's `run.json` and the STA inventory before installing the
file, and refuses to overwrite an existing file.

```sh
for trial in ks ssrepair; do
  sta="layout/records/2026-12-30-${trial}-sta-postroute-asap7-n8"
  AWS_PROFILE=batch-runner-submit AWS_REGION=us-east-1 \
    python3 -I layout/flow/restore-route-def.py "$sta" \
    --jobs-uri s3://2am-batch-jobs-221082181346/jobs || exit 1
  (cd "$sta" && sha256sum -c inputs.sha256) || exit 1
done
```

The fleet expires job outputs after 30 days. Preserve the verified gzip files
with the records before expiry. With a saved copy or a byte-identical rerun,
use `--from` in place of `--jobs-uri`. For example, after collecting the
Kogge-Stone rerun below into `$out`:

```sh
sta=layout/records/2026-12-30-ks-sta-postroute-asap7-n8
python3 -I layout/flow/restore-route-def.py "$sta" \
  --from "$out/s00/files/layout/records/replay-ks-asap7-n8/npu_top.def.gz" || exit 1
(cd "$sta" && sha256sum -c inputs.sha256)
```

For a different DEF digest, keep the rerun as a separate result and run
STA against the new route. The original STA inventory requires the exact
compressed bytes.

### Extract and run STA

Run STA from the repository root with the tools of the
[December 29 target run](../2026-12-29-mapped-target-sta-postroute-asap7-n8/#reproduce)
(native OpenROAD `26Q4-4893-gc5dfe53e3a`, klt `1b91a1d1`, the same RCX rules).
Each trial extracts its own SPEF from its routed DEF.

```sh
for trial in ks ssrepair sk; do
  DEF_RECORD="layout/records/2026-12-30-${trial}-asap7-n8" PERIOD_NS=2.0 \
    FLOW_TIMEOUT_S=2700 RECORD_DATE="replay-${trial}" layout/flow/sta-postroute.sh || exit 1
done
```

### Rerun a route

Use the original 16-thread heavy image ([pins](../2026-12-30-sk-asap7-n8/batch-image.json))
and the klt pin in `flow/batch-requirements.txt`. Use a fresh label in both
the shard and output path. Keep the synthesis record fixed.

```sh
repo-script-submit.py --source-dir . --script layout/flow/batch-route.sh \
  --shard "replay-sk 6600 REPAIR_CORNER=RVT_SS SETUP_MARGIN_NS=0.4 HOLD_MARGIN_NS=0.02 SYNTH_RECORD=rtl/synth/records/2026-12-30-sk-asap7-n8" \
  --output layout/records/replay-sk-asap7-n8 --capacity on-demand --pip py7zr \
  --requirements layout/flow/batch-requirements.txt --wait-for-capacity 600
```

For the other two routes, substitute the following values in the same command.

| Trial | Shard label | Output | `SYNTH_RECORD` |
|---|---|---|---|
| `ks` | `replay-ks` | `layout/records/replay-ks-asap7-n8` | `rtl/synth/records/2026-12-30-ks-asap7-n8` |
| `ssrepair` | `replay-ssrepair` | `layout/records/replay-ssrepair-asap7-n8` | `rtl/synth/records/2026-10-27-asap7-n8` |

Corner stdout logs may be archived with `gzip -n`.
