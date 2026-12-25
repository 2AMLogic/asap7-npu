# 0006: simulation-only memory seam, and the workflow's two path parameters

- Status: proposed
- Date: 2026-12-25
- Issue: #16 (PR #18)

ASAP7 is a predictive PDK. This block is never fabricated.

## Context

The stamped harness (`sky130-npu` `rtl-v0.1.0`) reads the RTL from
`NPU_RTL_DIR` and the PDK seam from `NPU_PDK_DIR`. It needs
`npu_sram_bank.v` with behaviour (simulation) and `npu_sram_bank_bb.v`
(synthesis view) in the seam directory. `rtl/pdk/asap7/npu_sram_bank.v` is a
black box (decision 0002), so simulating against it reads X from every bank.

## Decision

1. `rtl/pdk/asap7-sim/` is the seam directory for simulation and elaboration:
   - `npu_sram_bank.v`: a behavioural flop-array model authored here. It is
     simulation-only and is not a bitcell, a compiler or a macro view.
   - `npu_sram_bank_bb.v`: a symlink to `../asap7/npu_sram_bank.v`, so the
     black box has one copy.
2. `rtl/pdk/asap7/` stays the synthesis seam. `rtl/synth/` is unchanged.
3. The stamped `.github/workflows/verification.yml` diverges from the origin in
   two `env` values only: `NPU_RTL_DIR: rtl/common` and
   `NPU_PDK_DIR: rtl/pdk/asap7-sim`. Its lock entry records the origin's
   sha256 and carries `diverged` pointing here.
4. Not stamped: `verification/tests/test_relocated_layout.py` (tests the
   origin's own layout, including its sky130 seam) and
   `verification/tests/functional-verification-request.json` (hardcodes the
   origin's sky130 paths). The stamped `verification/README.md` still
   describes the origin's default paths.

## Running locally

```
export NPU_RTL_DIR=rtl/common NPU_PDK_DIR=rtl/pdk/asap7-sim
./rtl/check.sh
.venv/bin/python verification/runner.py
```

Without these variables the stamped defaults do not resolve in this repo.

## Consequences

- A passing bit-exact run shows the RTL matches the golden model with this
  memory model. It says nothing about any memory macro, its timing or its area.
- The model's contract must be kept in step with the black box by hand.
