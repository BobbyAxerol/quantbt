# RI Phase 9 — Catalog raw-buffer lifetime

The catalog releases each hash-verified JSON buffer after parsing
its source. Previously, the preceding source's raw buffer remained
live while the next source was being read. The parsed snapshot and
the detached-read contract are the same.
[Source](../../../src/quantbt/mode5/dossier/evidence.py) ·
[Machine receipt](ri-full-closure-p09-catalog-buffer-94.json)

Twelve serial cold measurements compare the exact /94 wheel source
with the RI worktree. Each sample processes two 2 MiB synthetic
sources. The two shapes verify small parsed objects with padded raw
inputs and 27,000 records per dense source.

| Median traced Python bytes | Sparse before → after | Dense before → after |
| --- | ---: | ---: |
| Live at entry to the second source read | 2,100,487 → 3,302 | 9,970,962 → 7,873,777 |
| Peak across catalog construction | 4,203,698 → 4,200,428 | 19,944,718 → 19,944,718 |

Both profiles release 2,097,185 bytes at the measured intake boundary.
The whole constructor's peak stays close to its prior value, with
the dense peak identical. Each root, matrix and detached value
matches the preimage. Cap and cutoff refusals still happen before
file reads. Eight encoding cases and three parser refusals match,
as do sorted keys, last duplicate values and existing pointer
behavior.

The first compatibility probe overlapped the initial regression
command. The accepted compatibility probe and 90-case regression
roster ran serially with the same compatibility results and named cases. The original
logs remain retained. Cleanup reverified 50 paths and observed
12,517,376 additional free bytes, with zero scratch. No optimizer,
financial or independent runs took place.

**Phase status.** Steps 41 and 45 have a source-qualified allocation
improvement. RI-11/12 owns installed reruns on the next eligible
Q121 tuple. Broader parsed-memory and detached-output limits and
the strict key and pointer policy still require their recorded
qualification or owner decision.
