# Q121-16.7 Legacy Target Public Cleanup

15 November 2026 UTC. **PASS_HOST_VERIFIED_CLEANUP** for
`.maturin/q121-16-7/attempt-001/legacy-target-public-01`.
Authority/inventory: [prospective admission](../upgrades/q121-16/LEGACY_TARGET_PUBLIC_ADMISSION.md).
Detailed results: [report](../upgrades/q121-16/LEGACY_TARGET_PUBLIC_REPORT.md),
[receipt index](../upgrades/q121-16/legacy_target_public_result.json).

The host-visible cleanup checked 169 PIDs and 10,087 protected files and
confirmed the registered cargo/import/pytest roots inactive. It removed 335
cargo files, two staged native files, 350 synthetic pytest files and one
internal synthetic pytest symlink, never following the symlink. Source,
current environment/offline dependencies, exact native wheel, all actual
requests/outputs, work/error packets, logs/JUnit and historical FAILs remain.
Source/artifact/evidence hashes were checked before and after cleanup.

Observed free bytes: 9,085,861,888 before / 9,226,969,088 after; delta
**+141,107,200 bytes**, not a sum of directory sizes. Final free inodes
6,118,525; scratch parent 4,096 bytes remains. Retained at receipt 14,221,312
bytes / 64 MiB. Whole-three-phase retained 937,041,920 bytes / prospective
1.25 GiB; the historical aggregate-allowance gap remains an exception, not PASS.
Cleanup took 21.104853196 seconds, with zero account calls. Qualification
commands consumed 643.288865057 seconds separately; peak RSS 1,132,589,056 bytes
and scratch 145,178,624 bytes. No other cache/data/environment tree was removed.

The runbook itself is pinned by this lane and was not edited. Removed staging
cannot be described as currently installed. Future consumers require fresh
exact-artifact staging. No optimizer/account rerun, CI, release or whole-phase
closure is implied by this receipt.
