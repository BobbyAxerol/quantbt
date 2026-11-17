# Q121-16.7 Capability Metadata Cleanup

17 November 2026 UTC. [Source report](../upgrades/q121-16/ARBITRAGE_CAPABILITY_RECONCILIATION_REPORT.md),
[admission](../upgrades/q121-16/ARBITRAGE_CAPABILITY_RECONCILIATION_ADMISSION.md).

Only `.maturin/q121-16-7/attempt-001/capability-guard-reconciliation-01/scratch`
was disposable: inactive synthetic pytest/temp directories, not evidence or
environments. Host PID/FD/maps checks inspected 163 PIDs; full inherited custody
verified 61,460 protected paths including two original-preimage-authorized source
and plan transitions. All artifacts, original/failed receipts, source, data,
alphas, environments and offline dependencies remain preserved.

The first cleanup stopped before deletion because additions also shadowed
existing authorized changes. Its inventory/delta/failure remain immutable.
The documented private-only successor used nonoverlapping additions/transitions,
fresh host checks and full post-cleanup hash verification. It did not rerun any
source test or account. No old FAIL was relabeled PASS.

| Measurement | Result |
|---|---:|
| Files / links removed | 0 / 0 |
| Synthetic scratch remaining | 0 B |
| Observed filesystem free change | -172,032 B |
| Free after cleanup | 5,862,961,152 B |
| Free inodes | 5,875,214 |
| Retained before publication / cap | 6,279,168 B / 32 MiB |
| Successful cleanup duration | 13.159096 s |
| Financial/native/JIT/build calls | 0 |

Empty directories were removed; the measured negative free-space change must
not be reported as reclaimed bytes. Earlier 429-group historical dedup is a
different qualified operation. Publication adds only reports/preimage custody;
16.7/16.8 and final installed-core qualification remain open. No CI/release.
