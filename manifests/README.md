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
| `inventories/item-1.json` | Hand-edited attestation inventory for T1 item 1 (design sources); see "Item 1 evidence". Its hash is the one the manifest cites for item 1. |
| `attestations/item-1.json` | The `klt signoff --attest 1` envelope. **Generated; do not hand-edit.** Cited for item 1 under the inventory's hash, not its own. |
| `item-1-provenance-compatibility.md` | Minimal reader/writer compatibility reproducer for item 1 between the pinned `0.8.1.dev70` tool and `klt 0.10.0`. |
| `attestations/item-2.json` | The `klt signoff --attest 2 --input` envelope for T1 item 2 (layout), bound to the committed routed GDS. **Generated; do not hand-edit.** |

The `klt` pin is a full commit SHA recorded in one place:
[`.github/workflows/signoff.yml`](../.github/workflows/signoff.yml). It is
`90e4f507` (v0.10.12), the pin since issue #81: its grader verifies a pinned
`functional-verification` citation (klayout-tools #4898, #5550) and re-hashes
the DEF a `klt sta` report ran on (#10460), which the previous pin
`ce6583fe` (0.8.1.dev70) did not. That bump re-attested item 1 in the same
change, as "Item 1 evidence" records.

## What `content_hash` cites

An `evidence` entry that cites a **`klt signoff --attest` envelope** (items 1
and 10) carries the `sha256` of that envelope's **input inventory** — the file
named at `provenance.input.path` inside the envelope — **not** of
`evidence.<N>.file` itself. `--attest --inventory` pins the inventory's hash
into the envelope it writes; the grader re-reads the inventory, compares, and
records the match as `citation.input_verified` in the report. An entry that
cites a plain hand-edited file (item 6's `spec-rows.json` and
`item6-na-statement.json`) carries the hash of that file. Item 2 binds one
artifact, the routed GDS, so its `content_hash` is the stream's own sha256
(see "Item 2 evidence" below).

The consequence for maintenance: **re-attesting never changes the value the
manifest cites — only editing an inventory does.** Replacing a cited inventory
hash with the envelope's own `sha256` grades the item `unmet` with
`reason: "stale_evidence"`, which drops `t1_met_count` and fails the CI diff
gate. That holds for items 1 and 10; for item 2, whose pin *is* the artifact's
hash, replacing the stream means re-attesting and re-pinning together.

## Regenerate

From the repo root, with `<sha>` the pin in the workflow file:

```
uvx --from "klayout-tools @ git+https://github.com/2AMLogic/klayout-tools@<sha>" \
  klt signoff --manifest manifests/asap7-npu.json --format json \
  > manifests/asap7-npu.signoff.json
```

Exit 3 means "not yet T1" and is expected today; exit 0 means T1 reached. Any
other exit is a failure.

Whether the report needs regenerating at all depends on what changed. Both
cases start by re-attesting item 10:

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
items 10 and 1 and `--check`s each committed envelope, so an envelope left
stale by a change to an inventoried file fails the build even though no report
changed.

## Item 1 evidence

`inventories/item-1.json` is the `klt signoff --attest 1` inventory;
`attestations/item-1.json` is its envelope, cited from `asap7-npu.json`. The attested
netlist is **`ARRAY_N = 8`** (interim; decision 0004). The same two cases apply,
both starting from a re-attest:

```
klt signoff --attest 1 --inventory manifests/inventories/item-1.json \
  -o manifests/attestations/item-1.json
```

**A file the inventory lists changed** (an RTL source, the synthesized
netlist): re-attest, and stop — the cited `content_hash` is
`inventories/item-1.json`'s and does not move, so neither the manifest nor the
report changes. The re-attest is still required: the grader re-hashes the
inventory, not each listed source, so a stale envelope keeps grading `met` on
an unchanged report. CI re-attests item 1 and `--check`s the committed
envelope ([`signoff.yml`](../.github/workflows/signoff.yml)), so the stale
envelope fails the build.

**`inventories/item-1.json` itself changed** (a source added or removed, the
`derived` entry repointed): re-attest, put the envelope's new
`provenance.input.content_hash` in the manifest (the digest of the whole
input set, not the inventory file's own sha256), then regenerate the report
last.

**The pin and the item-1 envelope must agree.** Since the pin is `klt` >=
0.9.0 the writer binds all twelve inputs (the 10 sources, the derived
netlist and the inventory itself) under `provenance.input.paths`, and the
reader grades an envelope without them `unmet` /
`provenance_narrower_than_attested`. So a pin bump from before 0.9.0 re-attests
item 1 in the same change and re-pins its `content_hash` to the new input-set
digest; that is what issue #81 did. The committed envelope is minted at
`90e4f507`, and both pinned `--check` legs pass on it. Why the bump waited,
with the full version-pair trace, is kept in
[`item-1-provenance-compatibility.md`](item-1-provenance-compatibility.md).
The freshness check no longer depends on which `klt` is on `PATH`: until #54
(operator ruling of 2026-11-23; the dated note in decision 0004)
`rtl/synth/check-fresh.sh` compared it with the record's `klt-version.txt` and
a newer klt failed that check. It now compares inputs and netlist only. The
synthesis-time build (`0.8.1.dev55+g879d39bad82b`) is provenance, reproduced by
`uvx --from "klayout-tools @
git+https://github.com/2AMLogic/klayout-tools@879d39bad82b67abbcc02e482a2c05f17140d18e"`.

## Item 2 evidence (layout)

`attestations/item-2.json` is the `klt signoff --attest 2 --input` envelope
for the routed GDS of the newest `layout/records/<date>-asap7-n8/` record,
`2026-12-08-asap7-n8` as of 2026-12-08; the flow and its records are
described in [`layout/README.md`](../layout/README.md). Records keep the GDS
gzip-compressed (`npu_top.gds.gz`; the n8 stream is over GitHub's per-file
limit raw), and the envelope pins that committed file's sha256 -- KLayout
reads the compressed stream, so the input is the `.gz` path. Mint it from the
repo root with the pinned `klt`:

```
klt signoff --attest 2 --input layout/records/<date>-asap7-n8/npu_top.gds.gz \
  [--generator "layout/flow/run.sh" --regenerated-hash sha256:<hex>] \
  -o manifests/attestations/item-2.json
```

`--generator` and `--regenerated-hash` go together or not at all. They claim
that a clean-clone rerun of the flow reproduced the committed stream, and the
grader renders a `regenerated_hash` that differs from the committed stream's
own sha256 as `unmet`/`stale_artifact`; leave both out when no rerun
reproduced the stream byte for byte. The committed envelope carries the claim:
`layout/records/2026-12-08-rerun-asap7-n8` is a second run of the same flow
on its own instance whose GDS, DEF and post-route netlist are byte for byte
the first record's (`klt diff`: `equivalent`, `stream_identical`). Either
way, item 2's `content_hash` in `asap7-npu.json` is the stream's sha256, and
the report is regenerated last.

A `--check` of an envelope that carries the claim must repeat the two flags:
at this pin a flag-less `--check` reads the absent claim as drift.

```
klt signoff --attest 2 --input layout/records/<date>-asap7-n8/npu_top.gds.gz \
  --generator "layout/flow/run.sh" --regenerated-hash sha256:<hex> \
  --check manifests/attestations/item-2.json
```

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
