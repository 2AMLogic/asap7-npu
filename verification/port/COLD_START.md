# Cold start (asap7-npu)

ASAP7 is a predictive PDK. This block is never fabricated. The testbenches are
behavioral RTL simulation: no PDK file is read.

[`../README.md`](../README.md) is stamped from `sky130-npu` and describes the
origin's default paths, which do not exist here. Use this page instead.

## Run

Prerequisites: `python3` 3.9+ with `venv`, Icarus Verilog 13.0 on `PATH`, and
network access for `pip` on the first run. From a clean checkout:

```sh
./verification/port/cold_start.sh
```

The script:

1. sets `NPU_RTL_DIR=rtl/common` and `NPU_PDK_DIR=rtl/pdk/asap7-sim`
   ([decision 0006](../../spec/decisions/0006-simulation-memory-seam.md));
2. creates `.venv` if absent and installs
   [`../requirements.txt`](../requirements.txt);
3. runs `test_bitexact` at `ARRAY_N=8` and `ARRAY_N=4` and checks that
   all 11 tests pass and all 8 random GEMMs match at each size;
4. runs [`../check_mutation.sh`](../check_mutation.sh) at both sizes, which
   passes only if a one-bit RTL corruption makes `mm-smoke` mismatch.

Inherited test filters and random workload counts are ignored. Set
`NPU_SEED` to repeat a particular run. Each suite run appends one record
under [`../records/`](../records/) (append-only). The negative control writes
to a temporary directory. The script exits non-zero on the first failure.

`ARRAY_N = 8` is the ratified size (decision 0005); 4 is the harness's second
size. The memory bank is the behavioral model
`rtl/pdk/asap7-sim/npu_sram_bank.v`, not a macro, so a pass says nothing about
a memory's timing or area.

The attestation of this cold start is described in
[`../../manifests/README.md`](../../manifests/README.md) § Item 9 evidence.
