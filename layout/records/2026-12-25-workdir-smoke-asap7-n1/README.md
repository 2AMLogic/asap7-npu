# Artifact paths from run.sh's scratch directory, small routed case (issue #136)

Predicted results against ASAP7, a predictive PDK. This block is never
fabricated. This is **not** an NPU result: the design is the hand-written
`layout/flow/smoke/2026-12-25-asap7-n1` netlist, one `npu_sram_bank` and a few
flops. The `n1` in the name only satisfies `run.sh`'s record naming.

## What it shows

At the pinned klt (`klayout-tools`
`729b48415455543d2bc2fc8c4d4f29a757c20177`, tag v0.10.2), with `.gitignore`
ignoring the files of `layout/flow/work/` but not the directory, klt returns
repo-relative artifact paths, and `run.sh` records the completed route as
`finished` with the GDS, DEF and post-route netlist (`run.json`
`artifact_sha256`). The earlier `records/2026-12-25-sweep-smoke-asap7-n1`, on
the same netlist and pin, got no paths and is left as written.

No DRC, LVS or timing claim follows from this record.

## How it was run

On a shared dispatch host, not the batch image (OpenROAD
`26Q3-1510-g6cb3f2b704`, 2 threads, klt installed from the pin into a venv):

```
KLT=<venv>/bin/klt RECORD_DATE=2026-12-25-workdir-smoke FLOW_TIMEOUT_S=1500 \
  layout/flow/run.sh layout/flow/smoke/2026-12-25-asap7-n1
```
