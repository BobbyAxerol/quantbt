# RI disk maintenance — 29 November 2026 UTC

The maintenance pass reclaimed **24,928,256 bytes (23.77 MiB)** on the
QuantBT filesystem. Available space rose from 5,372,907,520 to
5,397,835,776 bytes and free inodes from 5,635,201 to 5,635,826.
The exit observation leaves 27.78 MiB above the 5 GiB reserve and
meets the existing 24 MiB forecast for the serial core checks.
Confirm free space again at build admission.

| Removed files | Count | Allocated bytes |
| --- | ---: | ---: |
| Python bytecode with tracked source in the two worktrees | 336 | 6,967,296 |
| Sidecars in 11 historical Mode 5 Numba cache directories | 287 | 11,919,360 |
| Carry native files extracted from a retained wheel | 2 | 6,041,600 |

The Carry lane's sealed cleanup inventory identifies the extraction.
Both extracted files matched the retained wheel and recorded member
hashes. The original study receipt retains `FAIL_RETAINED`.
Re-extract from the pinned wheel before any separately admitted use of
that historical consumer. The host check covered 73 readable process
contexts. Both Git worktree fingerprints, the current native import,
and 356 protected hashes matched after deletion. Current environments
and offline dependency caches were retained.

This closes the disk maintenance phase. APF installed regression and
Parquet verification still need their runs. Q121 /95 still needs
its producer handoff. No build or scientific workload ran in this pass.
[Cleanup runbook](../../BUILD_TEST_CLEANUP.md) ·
Exact file inventory (`upgrade/local/ri-v1.2/upgrade/private/ri/RI-12/disk-maintenance-2026-11-29/inventory.json`) ·
Machine receipt (`upgrade/local/ri-v1.2/upgrade/private/ri/RI-12/disk-maintenance-2026-11-29/receipt.json`)

Machine receipt SHA-256
`46b487968848af35a44f51977fe5828bbe18f380242a32ee75d264a31c2889df`.
