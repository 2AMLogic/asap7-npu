# manifests/

The block's signoff manifest and its graded report. `klt signoff` grades the
manifest against the T1 evidence tiers; CI re-grades it on every PR and push.

| File | Role |
|---|---|
| `asap7-npu.json` | The block manifest. Hand-edited: one `evidence` entry per T1 item, each citing a file and a `content_hash` (see "What `content_hash` cites"). An item with no entry grades `unmet`. |
| `asap7-npu.signoff.json` | The graded report. **Generated; do not hand-edit.** |
| `spec-rows.json` | Hand-edited: one `id` per requirement row of `spec/npu.md` for T1 item 6 (ids are slugs, defined in the file's `note`; the Open questions table is excluded). |
| `item6-na-statement.json` | Hand-edited: one `{id, class, reason}` per spec row, same id set as `spec-rows.json`, saying why the row is not statistical. Both item 6 files are hash-cited from the manifest. |
| `inventories/item-10.json` | Hand-edited attestation inventory for T1 item 10 (repo hygiene). Its hash is the one the manifest cites for item 10. |
| `attestations/item-10.json` | The `klt signoff --attest 10` envelope. **Generated; do not hand-edit.** It is the file the manifest cites for item 10 — under the inventory's hash, not its own. |
| `inventories/item-9.json` | Hand-edited attestation inventory for T1 item 9 (testbenches shipped). Its hash is the one the manifest cites for item 9. |
| `attestations/item-9.json` | The `klt signoff --attest 9` envelope. **Generated; do not hand-edit.** |
| `inventories/item-1.json` | Lists the design-source inputs for item 1. The inventory is itself one member of the attested input set. |
| `attestations/item-1.json` | The `klt signoff --attest 1` envelope. **Generated; do not hand-edit.** Item 1 cites its input-set digest at `provenance.input.content_hash`. |
| `item-1-provenance-compatibility.md` | Minimal reader/writer compatibility reproducer for item 1 between the former `0.8.1.dev70` pin and `klt 0.10.0`. |
| `attestations/item-2.json` | The `klt signoff --attest 2 --input` envelope for T1 item 2 (layout), bound to the committed routed GDS. **Generated; do not hand-edit.** |

The `klt` pin is a full commit SHA recorded in one place:
[`.github/workflows/signoff.yml`](../.github/workflows/signoff.yml). It is
`377a3719` (v0.10.16), the pin since issue #82: its `klt
functional-verification` keeps the conditional-path wrappers of v0.10.14 and
v0.10.15 (klayout-tools #11246, #11653), indexes the physical-only pass that
stalled the post-route request at v0.10.15 (#11968), and refuses before the
build the two nonzero `INTERCONNECT` shapes Icarus cannot annotate (#11977,
#11990). All four envelopes (items 1, 2, 9 and 10) are re-attested at this
pin in the same change.

## What `content_hash` cites

Read the hash from the evidence type used by each item.

| Item | Value to put in the manifest |
|---|---|
| 1, design sources | Copy `provenance.input.content_hash` from the item 1 envelope. It binds every path in `provenance.input.paths`, including the inventory and its members. A change to any member changes this digest. |
| 2, layout | SHA-256 of the committed compressed GDS. Re-attest and re-pin when replacing the stream. |
| 5, functional verification | Copy the report's RTL input digest. The request is verified separately. See [Item 5 evidence](#item-5-evidence-corner-verification). |
| 6, statistical claims | SHA-256 of each cited file, `spec-rows.json` and `item6-na-statement.json`. |
| 9, testbenches | SHA-256 of the inventory (the envelope's `provenance.input.content_hash`). A change to a bound harness file requires a fresh envelope; the manifest pin changes when the inventory changes. |
| 10, repo hygiene | SHA-256 of the inventory at the envelope's `provenance.input.path`. A change to a listed hygiene file requires a fresh envelope. The manifest pin changes when the inventory file changes. |

## Regenerate

From the repo root, with `<sha>` the pin in the workflow file:

```
uvx --from "klayout-tools @ git+https://github.com/2AMLogic/klayout-tools@<sha>" \
  klt signoff --manifest manifests/asap7-npu.json --format json \
  > manifests/asap7-npu.signoff.json
```

Exit 3 means "not yet T1" and is expected today; exit 0 means T1 reached. Any
other exit is a failure.

For item 10, start by re-attesting the hygiene inventory with the workflow pin.

```
klt signoff --attest 10 --inventory manifests/inventories/item-10.json \
  -o manifests/attestations/item-10.json
```

**An inventoried file changed** (`README.md`, `LICENSE` or
`.github/workflows/signoff.yml` — the `hygiene` list in
`inventories/item-10.json`): re-attest, and stop. The cited `content_hash` is
the inventory's, and the inventory did not change, so the manifest needs no
edit and the graded report is byte-identical. The re-attest is still required:
CI re-runs it and `--check`s the committed envelope
([`signoff.yml`](../.github/workflows/signoff.yml)), so a stale envelope fails
the build.

**The inventory itself changed** (`inventories/item-10.json` — a file added to
`hygiene`, a check added or edited): re-attest, update item 10's
`content_hash` in `asap7-npu.json` to the new `sha256sum` **of the inventory**,
then regenerate the report last.

## CI gate

`.github/workflows/signoff.yml` re-runs the grading command above and fails if
its output differs from the committed report, or if `klt` exits with anything
but 0 or 3. A manifest edit therefore lands together with a regenerated report,
and **a `klt` pin bump lands with a regenerated report**. It then re-attests
items 10, 1 and 9 and checks each committed envelope for freshness.

## Item 1 evidence

The manifest cites `attestations/item-1.json`, which binds the design sources
and the synthesis netlist at the ratified array size of 8 × 8.

When a listed file changes (including `reuse.lock.json`, RTL, or the netlist),
or when the inventory changes, run these steps from the repository root using
the workflow's pinned `klt`.

1. Regenerate the envelope and read its new input-set digest.

   ```sh
   klt signoff --attest 1 --inventory manifests/inventories/item-1.json \
     -o manifests/attestations/item-1.json
   jq -r '.provenance.input.content_hash' manifests/attestations/item-1.json
   ```

2. Copy the entire `sha256:…` value into `evidence["1"].content_hash` in
   `manifests/asap7-npu.json`. Keeping the old value makes item 1 grade
   `unmet / stale_evidence` even when all attestation checks pass.
3. Regenerate `manifests/asap7-npu.signoff.json` with the command in
   [Regenerate](#regenerate), verify item 1 grades `met`, and commit the
   changed inputs, envelope, manifest and report together.

**The pin and the item-1 envelope must agree.** Since the pin is `klt` >=
0.9.0 the writer binds all twelve inputs (the 10 sources, the derived
netlist and the inventory itself) under `provenance.input.paths`, and the
reader grades an envelope without them `unmet` /
`provenance_narrower_than_attested`. So a pin bump from before 0.9.0 re-attests
item 1 in the same change and re-pins its `content_hash` to the new input-set
digest; that is what issue #81 did. The committed envelope is minted at
`377a3719`, and the pinned `--check` legs pass on it. Why the bump waited,
with the full version-pair trace, is kept in
[`item-1-provenance-compatibility.md`](item-1-provenance-compatibility.md).
The freshness check no longer depends on which `klt` is on `PATH`: until #54
(operator ruling of 2026-11-23; the dated note in decision 0004)
`rtl/synth/check-fresh.sh` compared it with the record's `klt-version.txt` and
a newer klt failed that check. It now compares inputs and netlist only. The
netlist attested since #214 is
`rtl/synth/records/2027-01-01-asap7-n8/npu_top_synth.v`, synthesized without
the ten library masters of decision 0008 with klt
`0.10.19.dev237+gbf6b636815bd` (the record's `klt-version.txt`). The record
before it, `2026-10-27-asap7-n8`, stays in place; its synthesis-time build
(`0.8.1.dev55+g879d39bad82b`) is provenance, reproduced by
`uvx --from "klayout-tools @
git+https://github.com/2AMLogic/klayout-tools@879d39bad82b67abbcc02e482a2c05f17140d18e"`.

## Item 9 evidence (testbenches)

`attestations/item-9.json` attests the shipped cold start,
[`verification/port/cold_start.sh`](../verification/port/COLD_START.md): the
bit-exact suite at `ARRAY_N` 8 and 4 and the one-bit negative control, under
Icarus 13.0 with the behavioral memory bank. The inventory binds the script
and its document, the runner, the tests and helpers, the golden model, the
four workloads, the requirements, `check_mutation.sh` and the simulated RTL.
It pins `pdk` as `none` (no PDK file is read; the project's ASAP7 pin is
[decision 0001](../spec/decisions/0001-asap7-pin-and-klt-bring-up.md)) and the
tool versions of the attesting run.

When a bound file changes, re-attest from the repo root with the workflow's
pinned `klt`, on a host with Icarus 13.0 on `PATH` (a few minutes):

```
klt signoff --attest 9 --inventory manifests/inventories/item-9.json \
  -o manifests/attestations/item-9.json
```

The run appends two records under `verification/records/`; commit them with the
envelope. Update `pins.tools` first if the simulator, cocotb or Python version
of the run differs: only the `klt` pin is compared with the running build. If
the inventory changed, copy its new `sha256sum` into `evidence["9"]` and
regenerate the report.

To check without running anything:

```
klt signoff --attest 9 --inventory manifests/inventories/item-9.json \
  --check manifests/attestations/item-9.json
```

The cold start is `local_only`, so `--check` (and CI) re-hashes every bound
file and carries the recorded command outcome; it does not simulate. CI runs
the cold start itself in the locally authored
[`port-cold-start.yml`](../.github/workflows/port-cold-start.yml), from a
checkout path containing a space and with an inherited test filter and a zero
random-run count set; the stamped `verification.yml` runs the suite separately.
Do not refresh this envelope with
`--skip-local-only` after a harness or RTL change: that would carry an outcome
the change may have invalidated. A new file the suite comes to depend on must
be added to the inventory by hand; `klt` does not discover dependencies.

### Commits cited by the first item 9 run records

PR #167's commits were rearranged before merge so that the signoff workflow
step and its item 10 attestation land in one commit. The run records and logs
are append-only and still name the original commits, which the tag
`evidence/pr-167-original` keeps reachable:

| Cited commit | Commit on the merged branch | Difference |
|---|---|---|
| `3badc4c` | `9606a3d` | the merged commit omits the `signoff.yml` step |
| `fe59c03` | `dae90ab` | the merged commit adds the refreshed envelope and its records |

## Item 2 evidence (layout)

`attestations/item-2.json` is the `klt signoff --attest 2 --input` envelope
for the 0.00025 µm GDS in
[`2027-01-01-cell-exclusion-asap7-n8`](../layout/records/2027-01-01-cell-exclusion-asap7-n8/),
a batch-fleet route at klt `557ca43a` of the netlist synthesized without the
ten `SDT.ACTIVE.AUX.2` library masters, with the same exclusion in
place-and-route (#214). The [layout records](../layout/README.md) retain the
streams it replaced: the January 1 route on the DRC deck's grid in
[`2027-01-01-deck-grid-asap7-n8`](../layout/records/2027-01-01-deck-grid-asap7-n8/)
(#190), the
replay of the December 28 route in
[`2027-01-01-finfet-grid-from-def-asap7-n8`](../layout/records/2027-01-01-finfet-grid-from-def-asap7-n8/),
and the 0.001 µm stream before that, with their provenance. Records keep the GDS
gzip-compressed (`npu_top.gds.gz`; the n8 stream is over GitHub's per-file
limit raw), and the envelope pins that committed file's sha256 -- KLayout
reads the compressed stream, so the input is the `.gz` path. Mint it from the
repo root with the pinned `klt`:

```
klt signoff --attest 2 --input layout/records/<record>/npu_top.gds.gz \
  [--generator "<flow script>" --regenerated-hash sha256:<hex>] \
  -o manifests/attestations/item-2.json
```

`--generator` and `--regenerated-hash` go together or not at all. They claim
that a clean-clone rerun of the flow reproduced the committed stream, and the
grader renders a `regenerated_hash` that differs from the committed stream's
own sha256 as `unmet`/`stale_artifact`; leave both out when no rerun
reproduced the stream byte for byte. The committed envelope omits both flags:
one job routed the attested stream and no second job has reproduced its
bytes. Item 2's `content_hash` in
`asap7-npu.json` is the stream's sha256, and the report is regenerated last.

A `--check` of an envelope that carries the claim must repeat the two flags:
at this pin a flag-less `--check` reads the absent claim as drift.

```
klt signoff --attest 2 --input layout/records/<record>/npu_top.gds.gz \
  [--generator "<flow script>" --regenerated-hash sha256:<hex>] \
  --check manifests/attestations/item-2.json
```

## Item 3 evidence (DRC)

The manifest cites the flat `klt drc` report
`layout/tool-scaling/2027-01-02-drc-8x8-flat-2.report.json` itself, with
`content_hash` the report's `provenance.input.content_hash` (the stream's
sha256, as item 2). It has 1,321 violations, so item 3 grades `unmet` /
`check_failed`. A new stream for item 2 needs a new DRC run and record here:
the grader compares the two hashes, and grades item 2 `unmet` /
`layout_stream_mismatch` while item 3 cites a report on another stream. The
[scaling record](../layout/tool-scaling/2027-01-02-drc-8x8-flat-2.json)
lists the deck's 67 unimplemented rule IDs and the run's zero skipped checks.
The report it replaces here, on the January 1 deck-grid route, is
`layout/tool-scaling/2027-01-01-drc-8x8-flat-2.report.json` (9,679
violations, [scaling record](../layout/tool-scaling/2027-01-01-drc-8x8-flat-2.json)).
Before that, on the replay of the December 28 route, it was
`layout/tool-scaling/2027-01-01-drc-8x8-flat-1.report.json` (429,201
violations, [scaling record](../layout/tool-scaling/2027-01-01-drc-8x8-flat-1.json)).
Before that, on the 0.001 µm stream, it was
`layout/tool-scaling/2026-12-30-drc-8x8-flat-1.report.json` (2,369,295
violations, [corrected scaling record](../layout/tool-scaling/2026-12-30-drc-8x8-flat-3.json)).
The disclosure and re-check command are in
[`layout/README.md`](../layout/README.md#drc). The flat runner fetches the adopted deck
into a temporary directory. After a run, the grader resolves its own packaged
deck and reproduces the committed `deck_drift: stale`. For a manual re-check
of either report, supply the adopted file from outside the checkout with
`--deck-file`; that applies to all three reports. The 0.001 µm report's original in-checkout path was
`.drc-deck/asap7.drc`.

## Item 4 evidence (LVS)

Item 4 has no citation. The [deck-grid run](../layout/tool-scaling/2027-01-01-lvs-8x8-flat-1.json)
timed out in netlist cleanup before comparison. The [repeat recipe](../layout/lvs/2027-01-01-deck-grid/README.md#repeat)
replays that earlier stream.

For the **cell-exclusion route** (#214), use the [new request](../layout/lvs/2027-01-01-cell-exclusion/request.json).
Only the inputs have been checked. Use the same Python environment and RVT
CDL as in the repeat recipe, staging the CDL in the new request directory.
Check the hashes and confirm that the GDS is still attested before spending
a run. On a dedicated worker with GNU time, from the repo root, use a fresh
output directory and keep the process-tree sampler running through teardown.

```sh
set -e
case_dir=layout/lvs/2027-01-01-cell-exclusion
(cd "$case_dir" && sha256sum -c inputs.sha256)
gds=layout/records/2027-01-01-cell-exclusion-asap7-n8/npu_top.gds.gz
test "$(jq -r .source manifests/attestations/item-2.json)" = "$gds"
test "$(jq -r .provenance.input.content_hash manifests/attestations/item-2.json)" = \
  "sha256:$(sha256sum "$gds" | cut -d' ' -f1)"
out=$(mktemp -d)
python3 -I layout/flow/sample-peak-rss.py "$$" "$out/peak-rss.txt" 1 &
sampler=$!
rc=0
python3 -I layout/flow/supervise.py --elapsed "$out/elapsed.txt" -- \
  env time -v -o "$out/time-v.txt" klt lvs "$case_dir/request.json" \
  --progress --format json -o "$out/report.json.gz" \
  > "$out/stdout.txt" 2> "$out/stderr.txt" || rc=$?
kill "$sampler" 2>/dev/null || true
wait "$sampler" || true
echo "$rc" > "$out/exit-code.txt"
echo "$out"
```

Record each attempt under [tool-scaling](../spec/tool-scaling-record.md)
with the host load, elapsed time, peak RSS and any limit hit. Cite a report
only after checking its layout and reference digests, `status: match` and a
`power_connectivity.status` other than `mismatch`. Item 11 requires a power
connectivity match.

## Item 6 evidence (`not_applicable`)

The ratified spec has no statistical row, so item 6 is discharged by a recorded
`not_applicable`: `spec-rows.json` (the ratified rows) and
`item6-na-statement.json` (a class and reason for each) are cited from the
manifest under `evidence."6".not_applicable` with their `content_hash`. The
`class` vocabulary is the origin's (`sky130-npu/manifests/`). Keep the two files
in step with `spec/npu.md`: when a counted row is added or removed, change both
files, recompute both hashes **after the final edit of each file**, then
regenerate the report last. Avoid ids that sound statistical (`klt` flags them
as `not_applicable_statistical_row`, which is why the Monte Carlo line's id is
`no-statistical-row`).

## Item 5 evidence (corner verification)

Item 5 is the one list-form entry in the manifest: on a digital block the
grader needs a `klt sta` report **and** a `klt functional-verification`
report, and grades `unmet` / `partial_coverage` with `detail.missing_kinds`
while one of them is missing. Today the functional half is cited and the
timing half is not: item 5 grades `unmet` / `partial_coverage`,
`missing_kinds: ["sta"]`.

**Functional half (cited).** `evidence["5"][0]` is the `klt
functional-verification` report of the merged n8 suite
(`verification/records/20261226T130901Z-0730a2a6/fv.json`, with its request
beside it). Two things pin it:

- `content_hash` is the report's own `provenance.input.content_hash`, the
  digest of the RTL sources it simulated (role `source`), never the report
  file's sha256: since klayout-tools #5550 a pin over a provenance-bearing
  report's bytes grades `stale_evidence`. The grader also re-hashes every
  `environment.sources[]` file itself, so an RTL edit is `stale_evidence`
  whatever the pin says (#10460).
- `request` names the request document, which the grader digests as compact
  JSON with sorted keys and compares with `provenance.request_sha256`. Naming
  it asks for the comparison, so the request must be committed and tracked
  (`git add` before grading: an untracked request grades
  `unverifiable_provenance`).

The graded sources are the stamped RTL and the simulation bank view, the
same eight files the `verification` workflow runs.

**Timing half (open, issue #81).** The evidence is a `klt sta` report from
`layout/flow/sta-postroute.sh`: one request, the three spec corners
(`RVT_SS`, `RVT_TT`, `RVT_FF`), a propagated clock on the routed DEF and the
SPEF that script derives from it. A passing report is cited as the second
list member, `{"file": "<record>/sta.json", "content_hash": "<the report's
provenance.input.content_hash>"}`; for a `def`-mode report that hash is the
sha256 of the DEF it analysed (role `layout`), which the grader re-hashes
from `def_path` when that path is tracked (the committed DEF is gzip-
compressed, so a decompressed copy in the scratch directory is not, and the
pin alone is compared). Add `"require_annotation_complete": true` to refuse
a corner whose SPEF did not fully annotate. The committed records so far are
under `layout/records/` and are indexed in
[`layout/README.md`](../layout/README.md): none is a passing
SPEF-annotated report yet, so none is cited.
