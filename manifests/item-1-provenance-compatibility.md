# T1 item 1 reader/writer provenance compatibility (`0.8.1.dev70` vs `0.10.0`)

Minimal reader/writer compatibility case for T1 item 1 (`manifests/inventories/item-1.json` and `manifests/attestations/item-1.json`), verified on a clean checkout of `asap7-npu` at `881d7b7064ccd75aff9b53cdae94c7f90831ae0b` (2026-12-13).

**Outcome:** The repository's pinned `klt` writer (`0.8.1.dev70+gce6583fe1e8f`) cannot emit `provenance.input.paths`, and its `--attest 1 --check` step rejects a `0.10.0`-emitted envelope as `drifted` (exit 3). Because no supported regeneration path under the existing workflow pin binds all eleven attested members and passes both the pinned grader and the pinned `--check` gate, the existing CI evidence and workflow pin stay intact. Upstream tracking: `2AMLogic/klayout-tools#4764` (item-1 `provenance.input.paths` writer change, v0.9.0), `#5640` (item-1 `provenance_narrower_than_attested` reader floor, enforced by the 0.10.0 reader; the 0.9.0–0.9.2 readers still grade the committed envelope `met`), and `#5767` (consolidated into `#5730`, cross-version `--check` shape drift).

## Versions

| Role | Package spec | Reported `klt --version` | Git commit |
|---|---|---|---|
| Workflow pin (authority) | `klayout-tools @ git+https://github.com/2AMLogic/klayout-tools@ce6583fe1e8ffc01c8e47731a19f5e8abc217f15` | `klt 0.8.1.dev70+gce6583fe1e8f` | `ce6583fe1e8ffc01c8e47731a19f5e8abc217f15` |
| Comparison release | `klayout-tools==0.10.0` | `klt 0.10.0` | `9152898a2cde84ba0ec2d95b1053ba3274053108` |

## How the inventory and attested paths enter the envelope

`manifests/inventories/item-1.json` (`sha256:727fa9858cd0b7af9e0a0cc99c89d0a52d0e826cfcbc15e84f7665d6a82c090d`) lists 10 `sources`, 1 `derived` netlist (11 attested members), and 1 freshness check (`rtl/synth/check-fresh.sh`).

- **Pinned writer (`0.8.1.dev70+gce6583fe1e8f`)**: `klayout_tools.signoff_attest._run_checks()` records all 11 members as `check: "present"` entries with per-file SHA-256 `content_hash` inside `attestation.checks[]` (plus the freshness command check, 12/12 passing). `build_attestation()` hardcodes `provenance.input` to the single inventory path:
  - `provenance.input.path`: `{"path": "manifests/inventories/item-1.json", "scope": "repo"}`
  - `provenance.input.content_hash`: `sha256:727fa9858cd0b7af9e0a0cc99c89d0a52d0e826cfcbc15e84f7665d6a82c090d`
  - No CLI flag or inventory key in `0.8.1.dev70` emits `provenance.input.paths`.
  - Its reader (`klayout_tools.signoff._fold_generic_input_set()`) already reads `provenance.input.paths` when present and has no `#5640` breadth floor refusing single-path envelopes; however `check_attestation()` regenerates the single-path envelope and diffs all non-volatile fields against the committed file.
- **`0.10.0` writer**: `klayout_tools.signoff_attest_input.input_binding()` collects all 10 `sources`, the 1 `derived` path, and `manifests/inventories/item-1.json` itself (12 repo-scoped paths) into `provenance.input.paths`, sets `provenance.input.content_hash` to their combined `member_set_digest` (`sha256:dfd836a4bb9452f31081666b60f28119e7f45caee78bcac9be2804762b698ecc`), and adds `attestation.description`, `provenance.klt_git_commit`, and `provenance.klt_reinstall_spec`.
- **`0.10.0` reader**: `klayout_tools.signoff_evidence_pin.generic_binding_check()` / `provenance_narrowing()` rejects any item-1 envelope whose `attestation.checks[]` carries at least one `present` entry while `provenance.input` lacks `paths` (`unmet` / `provenance_narrower_than_attested`).

## Verified member paths and on-disk digests (`881d7b7064cc`)

All 12 repo-scoped paths emitted in `0.10.0`'s `provenance.input.paths` match on-disk SHA-256 digests, and the 11 non-inventory members match `attestation.checks[]` in both envelopes:

| Role | Path (`scope: "repo"`) | SHA-256 |
|---|---|---|
| inventory | `manifests/inventories/item-1.json` | `sha256:727fa9858cd0b7af9e0a0cc99c89d0a52d0e826cfcbc15e84f7665d6a82c090d` |
| source | `reuse.lock.json` | `sha256:b248261123be8c2391c186b1cb6f6477cb84ee719a4e8f5f2c782be5ca98fd6b` |
| source | `rtl/common/npu_array.v` | `sha256:15c92e6fe78c8b80a59089cd2f9273207e7ee30d85461af3751ccf641875ce20` |
| source | `rtl/common/npu_banks.v` | `sha256:aabd40e1c4974db5fc1adddedbd8710af6c78bc17119af0f690ce42a845bf864` |
| source | `rtl/common/npu_ctrl.v` | `sha256:27f7b5b92edc1c3be95c7d00e377270edc42776cb9db7852d88404bd7b984c6d` |
| source | `rtl/common/npu_host.v` | `sha256:ae5cf6522a91c1b4ec650e708570a6a1eaae083a9fdf06048856cec0f69cf24e` |
| source | `rtl/common/npu_pe.v` | `sha256:1ea252c7c3060d5b2e5fecb41b5f668afc4f09982065e45e8832551276551bf5` |
| source | `rtl/common/npu_requant.v` | `sha256:e0b0b881ce2961e6c1b53f7c59313bd25ffbd9f51b107955a0a8488a8ad393be` |
| source | `rtl/common/npu_top.v` | `sha256:a34f636ad59911bd1f54e5ca449118aa215f732cff1f4ec8c295cc39ebf00841` |
| source | `rtl/pdk/asap7/npu_sram_bank.v` | `sha256:d8ab4d159584fa5d8e64f329322ff2482c983c042a747054cd3c22c16682f1f9` |
| derived | `rtl/synth/records/2026-10-27-asap7-n8/npu_top_synth.v` | `sha256:ec783d565f0c770890e83c698d34d9edf00ee472269ad954fd5380cf7724330c` |
| source | `rtl/synth/synth-request.json` | `sha256:97a9a2c17242b3eeaf4ee78369e1c442fc863a9c4b07bb2346c0c180ac9c0501` |

Combined `0.10.0` input-set digest (`provenance.input.content_hash`):
`sha256:dfd836a4bb9452f31081666b60f28119e7f45caee78bcac9be2804762b698ecc`.

## Minimal reproduction (from a disposable clean checkout)

```sh
PIN='klayout-tools @ git+https://github.com/2AMLogic/klayout-tools@ce6583fe1e8ffc01c8e47731a19f5e8abc217f15'

# 1. Grade the committed manifest under both readers (both exit 3: block not yet T1)
uvx --isolated --from "$PIN" \
  klt signoff --manifest manifests/asap7-npu.json --format json > /tmp/grade-pin.json
uvx --isolated --from 'klayout-tools==0.10.0' \
  klt signoff --manifest manifests/asap7-npu.json --format json > /tmp/grade-010.json

# 2. Mint scratch envelopes from the same item-1 inventory at both versions
uvx --isolated --from "$PIN" \
  klt signoff --attest 1 --inventory manifests/inventories/item-1.json -o /tmp/env-pin.json
uvx --isolated --from 'klayout-tools==0.10.0' \
  klt signoff --attest 1 --inventory manifests/inventories/item-1.json -o manifests/attestations/item-1.010-scratch.json

# 3. Cite the 0.10.0 envelope in a scratch manifest under its emitted input-set hash
python3 - <<'PY'
import json
m = json.load(open("manifests/asap7-npu.json"))
env = json.load(open("manifests/attestations/item-1.010-scratch.json"))
m["evidence"]["1"] = {
    "file": "manifests/attestations/item-1.010-scratch.json",
    "content_hash": env["provenance"]["input"]["content_hash"],
}
json.dump(m, open("manifests/asap7-npu.010-scratch.json", "w"), indent=2)
PY

# Grade the scratch manifest with both readers (both exit 3; item 1 is met in both)
uvx --isolated --from "$PIN" \
  klt signoff --manifest manifests/asap7-npu.010-scratch.json --format json > /tmp/scratch-pin.json
uvx --isolated --from 'klayout-tools==0.10.0' \
  klt signoff --manifest manifests/asap7-npu.010-scratch.json --format json > /tmp/scratch-010.json

# 4. Run the pinned workflow's --check against the 0.10.0 envelope (exits 3, status: drifted)
uvx --isolated --from "$PIN" \
  klt signoff --attest 1 \
  --inventory manifests/inventories/item-1.json \
  --check manifests/attestations/item-1.010-scratch.json

# 5. Stale-evidence check: perturb one inventoried source, test, then restore
cp rtl/common/npu_pe.v /tmp/npu_pe.v.orig
printf '\n' >> rtl/common/npu_pe.v
uvx --isolated --from 'klayout-tools==0.10.0' \
  klt signoff --manifest manifests/asap7-npu.010-scratch.json --format json > /tmp/stale-010.json
uvx --isolated --from "$PIN" \
  klt signoff --attest 1 \
  --inventory manifests/inventories/item-1.json \
  --check manifests/attestations/item-1.json
mv /tmp/npu_pe.v.orig rtl/common/npu_pe.v
rm -f manifests/asap7-npu.010-scratch.json manifests/attestations/item-1.010-scratch.json
```

## Observed results and failure outputs

### 1. Committed manifest graded by both readers

- **Pinned (`0.8.1.dev70+gce6583fe1e8f`)**: exit `3`, output byte-identical to `manifests/asap7-npu.signoff.json`; `3/11` T1 items met (`1` N/A), item 1 `met` (`input_verified: true`, single-path binding on `manifests/inventories/item-1.json`).
- **`0.10.0`**: exit `3`; `2/11` T1 items met (`1` N/A; items 2, 6, and 10 unchanged), item 1 `unmet`:

```json
{
  "status": "unmet",
  "reason": "provenance_narrower_than_attested",
  "detail": {
    "missing": [
      "provenance.input.paths"
    ],
    "attested_members": 11,
    "bound_paths": 0
  },
  "citation": null
}
```

### 2. Scratch envelope comparison and scratch manifest cross-read

- `/tmp/env-pin.json` is byte-identical to `manifests/attestations/item-1.json` (`provenance.input.path` = `manifests/inventories/item-1.json`, citation hash `sha256:727fa9858cd0b7af9e0a0cc99c89d0a52d0e826cfcbc15e84f7665d6a82c090d`).
- `item-1.010-scratch.json` emits `provenance.input.paths` (12 files) and input-set citation hash `sha256:dfd836a4bb9452f31081666b60f28119e7f45caee78bcac9be2804762b698ecc`.
- Grading `manifests/asap7-npu.010-scratch.json`: **both** `0.8.1.dev70+gce6583fe1e8f` and `0.10.0` return exit `3` (`3/11` met, `1` N/A) and grade item 1 `met` with `input_verified: true` and all 12 `artifact_binding.members` `"verified"`.

### 3. Cross-version `--attest 1 --check` failure

Running the pinned workflow's `--attest 1 --inventory manifests/inventories/item-1.json --check manifests/attestations/item-1.010-scratch.json` exits `3` (`status: drifted`, `fresh_status: pass`):

```text
report: manifests/attestations/item-1.010-scratch.json
status: drifted

drift:
  attestation.description:
      committed: 'Design sources at ARRAY_N = 8 (interim; 16 x 16 and 32 x 32 are blocked at the origin, decision 0004). Predicted results against a predictive model; never fabricated.'
      fresh:     None
  provenance.input.content_hash:
      committed: 'sha256:dfd836a4bb9452f31081666b60f28119e7f45caee78bcac9be2804762b698ecc'
      fresh:     'sha256:727fa9858cd0b7af9e0a0cc99c89d0a52d0e826cfcbc15e84f7665d6a82c090d'
  provenance.input.path:
      committed: None
      fresh:     {'path': 'manifests/inventories/item-1.json', 'scope': 'repo'}
  provenance.input.paths:
      committed: [ ... 12 repo-scoped {path, content_hash} entries ... ]
      fresh:     None
  provenance.klt_git_commit:
      committed: '9152898a2cde84ba0ec2d95b1053ba3274053108'
      fresh:     None
  provenance.klt_reinstall_spec:
      committed: 'klayout-tools==0.10.0'
      fresh:     None
fresh_status: pass
```

Full `--check` matrix on the unmodified tree:

| Checker version | Envelope writer | Exit | Verdict |
|---|---|---|---|
| `0.8.1.dev70+gce6583fe1e8f` | `0.8.1.dev70+gce6583fe1e8f` (committed) | `0` | `status: match`, `fresh_status: pass` |
| `0.8.1.dev70+gce6583fe1e8f` | `0.10.0` (scratch) | `3` | `status: drifted` (6 fields above), `fresh_status: pass` |
| `0.10.0` | `0.8.1.dev70+gce6583fe1e8f` (committed) | `3` | `status: drifted` (`attestation.description`, `provenance.input.{content_hash,path,paths}`), `fresh_status: pass`, `build_drift: stale` |
| `0.10.0` | `0.10.0` (scratch) | `0` | `status: match`, `fresh_status: pass`, `build_drift: current` |

### 4. Stale-evidence verification (`rtl/common/npu_pe.v` + `\n`)

Appending a trailing newline to `rtl/common/npu_pe.v` changes its digest from `sha256:1ea252c7c3060d5b2e5fecb41b5f668afc4f09982065e45e8832551276551bf5` to `sha256:50bd3d86fcc11f4c016b60dfc2f46b21e37de664bab3c1a473a60cc494879e71`:

- **Scratch manifest (`0.10.0` envelope) graded by `0.10.0` (and likewise by pinned `0.8.1.dev70`)**: exit `3`, item 1 `unmet`, `reason: "stale_evidence"`, with `detail.artifact_binding.members` marking `rtl/common/npu_pe.v` `"status": "stale"` (and the other 11 members `"verified"`).
- **Committed envelope checked by the pinned workflow's `--attest 1 --check`**: exit `3` (`status: drifted`, `fresh_status: fail`):

```text
report: manifests/attestations/item-1.json
status: drifted

drift:
  attestation.checks.5.content_hash:
      committed: 'sha256:1ea252c7c3060d5b2e5fecb41b5f668afc4f09982065e45e8832551276551bf5'
      fresh:     'sha256:50bd3d86fcc11f4c016b60dfc2f46b21e37de664bab3c1a473a60cc494879e71'
  attestation.checks.11.exit_status:
      committed: 0
      fresh:     3
  attestation.checks.11.passed:
      committed: True
      fresh:     False
  attestation.passed_count:
      committed: 12
      fresh:     11
  status:
      committed: 'pass'
      fresh:     'fail'
  summary:
      committed: 'T1 item 1 (Design sources): 12/12 attestation checks passed (klt signoff --attest)'
      fresh:     'T1 item 1 (Design sources): 11/12 attestation checks passed (klt signoff --attest)'
fresh_status: fail
[FAIL] freshness rtl/synth/records/2026-10-27-asap7-n8/npu_top_synth.v: rtl/synth/check-fresh.sh (exit 3)
    | ../common/npu_pe.v: FAILED
    | sha256sum: WARNING: 1 computed checksum did NOT match
    | stale: an input changed
```

(On the committed manifest alone, the pinned grader still reads `met` because the inventory file did not change, and `0.10.0` still reads `provenance_narrower_than_attested` because the breadth floor fires before staleness.)

## Migration constraint

Because the pinned `0.8.1.dev70` `--check` rejects `0.10.0` envelopes and the `0.10.0` reader rejects `0.8.1.dev70` envelopes, adopting `provenance.input.paths` for item 1 must land in one atomic change together with bumping the full commit pin in `.github/workflows/signoff.yml` to `klt >= 0.9.0`, re-attesting items 1 and 10, updating item 1's `content_hash` in `manifests/asap7-npu.json` to the emitted input-set digest, and regenerating `manifests/asap7-npu.signoff.json`.
