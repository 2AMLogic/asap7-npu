# 0010: record tool scaling on an external layout

- Status: proposed
- Date: 2026-12-31
- Issue: [#142](https://github.com/2AMLogic/asap7-npu/issues/142)

## Decision proposed

Accept an external release as input to a tool-scaling experiment. Its record
identifies the source and the digest of the downloaded bytes and leaves
`array_size` null. Only runs on this block can establish its verification
coverage or contribute to its 8 × 8 sweep. The larger design can expose limits
in input transport as well as in the DRC engine.

## Input and coverage

The 262,144-MAC `npu_chip` stream is the `chip_v1p1.gds.gz` asset of
`AnonymousR2021/chip-design-by-conversation` release `v1.1`, tagged at
`e582e5c20a82673266040a487d5c3c2a2d2d4943`. The downloaded file is
573,625,959 bytes, SHA-256
`53f1bbb4385c9197728969f490652bc0c32a24938599e36c002bf0178fece900`.
The later study revision records the Apache-2.0 licence. The tag itself
listed the licence as undecided.
[Release](https://github.com/AnonymousR2021/chip-design-by-conversation/releases/tag/v1.1)
· [Licence at the study revision](https://github.com/AnonymousR2021/chip-design-by-conversation/blob/4cfd8883ac70bc4e0271b6ce88d1e8d5b99661ef/LICENSE)

The full-stream study counted 150 defined structures and 304,778,334,989 flat
shapes, including cell interiors. Seven referenced SRAMs have empty
footprints. Both requests include the standard-cell geometry and request zero
per-instance violation entries.
[Stream counts and scope](../../layout/studies/2026-12-26-arxiv-2612.36377-comparison.md#6-the-gds-as-a-klt-drc-scale-test)

Both modes select the same partial, 272-category ASAP7 deck from klt
`f5b1a5d9465378f753efc7508c77a73b293210f2`. That deck implements both
execution modes and includes the database-grid fix. Its bytes hash to
`6368c0a04bb2632bfd3487703d9f3cfb20a21f19e56c0a8e4c3cb057156853aa`.
Decision 0003 identifies the partial deck adopted for this block. Decision
0009 documents the candidate deck used here.
[Adopted bring-up](0003-adopt-asap7-riscv-core-bring-up.md)
· [Candidate deck history](0009-decline-newer-asap7-deck-and-hierarchical-mode.md)
· [Declared missing rules](../../layout/flow/asap7-drc-deck-candidate.json)

## Batch submission results

| Requested mode | Outcome | Submit client wall (s) | Submit client peak RSS (KiB) |
|---|---|---:|---:|
| [Flat](../../layout/tool-scaling/external/2026-12-31-drc-chip-v1p1-flat-1.json) | Refused before launch | 3.429 | 146,432 |
| [Hierarchical](../../layout/tool-scaling/external/2026-12-31-drc-chip-v1p1-hierarchical-1.json) | Refused before launch | 1.560 | 147,760 |

Each `klt drc --backend batch --wait-for-capacity 600` request exited 1 with
`batch_input_too_large`. The two required files alone total 573,683,140
bytes against a 67,108,864-byte upload limit. The byte count is the size of
the files being packaged, including the still-compressed GDS. The refusal
precedes upload, capacity allocation and KLayout execution. Both records
therefore leave engine mode, worker time, worker RSS and violation count
null. The input-transport gap is [klayout-tools#12363](https://github.com/2AMLogic/klayout-tools/issues/12363).

## Worker-fetch results

A `repo-script` job sends only the source tree. Each worker downloads the
release asset, checks its size and SHA-256 and the deck's SHA-256, then runs
`klt drc` locally with a 6000 s limit
([runner](../../layout/flow/batch-external-drc.sh)). Both shards staged the
asset successfully. Both runs hit the limit, so there is no verdict and no
violation count.

| Requested mode | Mode confirmed by the engine | Outcome | Wall at limit (s) | Peak RSS (KiB) |
|---|---|---|---:|---:|
| [Flat](../../layout/tool-scaling/external/2026-12-31-drc-chip-v1p1-flat-2.json) | none | did not finish (timeout) | 6144 | 21,650,296 |
| [Hierarchical](../../layout/tool-scaling/external/2026-12-31-drc-chip-v1p1-hierarchical-2.json) | hierarchical | did not finish (timeout) | 6147 | 33,397,144 |

The workers had 16 vCPU and 61.8 GiB, and ran klt
`0.10.17.dev440+gf5b1a5d94653` with KLayout 0.30.12. The deck prints its mode
line only for a hierarchical request, so the flat record leaves
`executed_mode` null. A timed-out run reports no progress, so which rules
completed is unknown. The 128 GiB, 28800 s `heavylong` profile was not tried.
[klayout-tools#12373](https://github.com/2AMLogic/klayout-tools/issues/12373)

To rerun, use the submit command in either record's `.worker.json` sidecar,
then pass each collected shard to
`python3 -I layout/flow/write-external-drc-record.py record`.

## Reproducing the refusal

1. Install klt from the [pinned requirement](../../layout/flow/batch-drc-candidate-requirements.txt).
   In a fresh scratch directory, download the release asset and copy the
   file named by `klt deck path --deck asap7 --format json` to `asap7.drc`.
   Verify both SHA-256 values above.
2. Run `git init` in that directory and
   `git add --intent-to-add -- chip_v1p1.gds.gz asap7.drc`. This lists
   exactly the two files for the batch packager without committing the GDS.
3. Run each record's `command` there. The sidecars contain the klt stderr
   envelope with the scratch path rendered as `<batch-root>`. A fresh Python
   parent timed each client with `time.monotonic()` around `subprocess.run`
   and read `resource.getrusage(RUSAGE_CHILDREN).ru_maxrss` after exit
   (KiB on Linux). File download and verification precede this interval.
