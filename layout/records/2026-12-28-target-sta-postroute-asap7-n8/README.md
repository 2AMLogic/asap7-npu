# Predicted post-route timing at the 1.0 ns target, 8 × 8

The three-corner STA finished in 524.95 s, with a peak RSS of 2,001,608 KiB
on the native worker. All three corners fail setup and hold. The propagated
clock reaches 4,589 sinks at each corner, with zero unconstrained endpoints
and zero unclocked registers. Both I/O delays are 0 ns. [Run](run.json) ·
[Request](sta-request.json) · [STA report](sta.json)

| Corner | Predicted worst setup slack (ns) | Setup violations | Predicted worst hold slack (ns) | Hold violations |
|---|---:|---:|---:|---:|
| RVT_SS | −2.23287 | 3,079 | −0.35264 | 184 |
| RVT_TT | −1.13499 | 1,011 | −0.24190 | 193 |
| RVT_FF | −0.55590 | 210 | −0.17675 | 257 |

The worst setup path runs from `u_ctrl/_2269_/QN` to `u_rq/_28954_/D`
at SS and TT, and from `u_ctrl/_2266_/QN` to `u_rq/_28969_/D` at FF.
At all three corners the worst hold path runs from `wb_dat_i[28]` to
`u_banks/g_bank_2_u_bank/rw_wdata[28]`. At SS, data arrives at 0.138907 ns.
The bank clock arrives at 0.475143 ns and its placeholder hold check adds
0.016400 ns. All four banks' placeholder Liberty arcs count toward the
aggregate slacks. FF is provisional because the `SIMPLE_RVT_FF` header
specifies 0.7 V / 25 °C in the 0.77 V / 0 °C group. [Engine logs](openroad-logs/) ·
[Spec](../../../spec/npu.md#pvt-corners)

## Extraction and annotation

The run reuses the first OpenRCX pass on the December 8 routed DEF. Both
extraction passes have SHA-256 `86261468705a3708801d2399c21933236ab854e3f583313b04d11a04cf418600`
after removing the `*DATE` header. The report's `spef_content_hash` matches
the full first-pass stream, and its `provenance.input.content_hash` matches
the decompressed DEF. One interconnect corner (MinMax0) serves all three
Liberty corners. The physical and timing views come from `asap7sc7p5t_28`
at `f970bd3c3292b79ae4d022a3ec80533534614066`. [Extraction and rules](../2026-12-26-sta-postroute-asap7-n8/) ·
[Input hashes](inputs.sha256)

At each corner, OpenROAD reads the SPEF with zero reader warnings and the
reported path delays change. All 80,118 SPEF names match. Of 80,122 design
nets, four are absent from the SPEF. `VDD` and `VSS` are power and ground
special nets. The DEF connects `wb_adr_i[0]` and `wb_adr_i[1]` only to
their own top-level pins. OpenSTA reports 864 unannotated drivers and zero
partially annotated drivers. `klt` classifies 862 as floating and lists the
two input ports separately. Its verdict is `annotation_complete: false` at
each corner. The supply and input cases reproduce separately on a one-flop
fixture. [Upstream reproducer](https://github.com/2AMLogic/klayout-tools/issues/11618)

## Reproduce

Use native OpenROAD `26Q4-4893-gc5dfe53e3a` on PATH with GNU time and uv.
The engine banners and the executable digest identify the build. For this
run the thread shim prepended `-threads 2` to the standalone version
probe, which exited 1. This accounts for the null `engine_version` in
the report. Each corner's stdout is archived as `stdout.log.gz` using
`gzip -n`. [Tool versions](tool-versions.txt) ·
[OpenROAD release](https://github.com/The-OpenROAD-Project/OpenROAD/releases/tag/26Q4-4893-gc5dfe53e3a)

From the repository root, use a fresh record label for each replay.

```sh
uv venv /tmp/klt-npu-sta
uv pip install --python /tmp/klt-npu-sta/bin/python \
  'klayout-tools @ git+https://github.com/2AMLogic/klayout-tools@de0563078388a905fa5c24861a3b482bf8aab764'
export KLT=/tmp/klt-npu-sta/bin/klt OPENROAD_THREADS=2 FLOW_TIMEOUT_S=1800
export STA_SPEF=layout/records/2026-12-26-sta-postroute-asap7-n8
PERIOD_NS=1.0 RECORD_DATE=replay-target layout/flow/sta-postroute.sh
```
