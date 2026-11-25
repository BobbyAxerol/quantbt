# Stronger resource recovery before final acceptance

25 November 2026 UTC. Owner requested more resource recovery after the
[first recovery](Q121_16_8_RESOURCE_RECOVERY.md). This is storage maintenance.
All six execution workstreams remain **OPEN**; final regression, cold accounting
and outcome readback, wheel/sdist consumers and final acceptance are pending.
No financial execution, optimizer, test, build, install, CI or release ran.

## New recovery

- Shared 40,845 exact historical duplicate paths by atomic
  hardlink, releasing 40,845 superseded inodes.
  Every pathname and SHA-256 content remains available. Live source, the adaptive
  lane, all environments and offline dependencies were excluded from mutation.
- Reviewed allocation: 941,690,880 B of archived source snapshots,
  420,798,464 B of content-addressed public blobs and 216,731,648 B of other
  already read-only sealed copies. These are disjoint categories, not extra
  recovery beyond the measured total below.
- No pathname deletion or chmod. Mode and owner stay unchanged. Original
  inode/mtime/link metadata are retained in the inventory; 40,833
  paths now have the donor mtime and share its inode. Historical copies must
  remain immutable: create an independent copy/replace before any future edit;
  never write or chmod a shared archived inode in place.
- Kept source/Git and owner edits, private alpha/market data, original research
  results, all PASS/FAIL receipts and logs, exact wheel/sdist/ELF artifacts,
  current and historical environments, and offline dependencies. No original
  path from the completed 429-group dedup was replaced or counted again.
- A separate host audit found only a small deleted editor log held open;
  no service was stopped and no external repository or global cache was changed.

## Actual filesystem measurements

| Measurement | Bytes |
|---|---:|
| Available immediately before replacement | 5323866112 |
| Available after the second full verification | 6897487872 |
| Observed available-byte increase | 1573621760 |
| Reviewed last-link inode allocation | 1579220992 |

This turn recovered **1.466 GiB** in the worker interval; available space was
**6.424 GiB** at verification. This is incremental to the previous recovery,
not a repeated claim of its 484.78125 MiB. Receipts, metadata and unrelated host
activity can make the measured change differ from inode-block estimates.
Later report/commit writes are separate. The ordinary 5 GiB test/build reserve
stays unchanged; future phases still require their own whole-remaining budget.

## Verification and custody

The read-only inventory scanned 744,027 candidate-tree files and compared
2,271,724,313 bytes by full SHA-256 before review. Host PID/FD/maps checks
covered 156 processes, then 157
immediately before mutation, with no busy owner of the 78 reviewed roots.
Every superseded inode had all of its links accounted for.

Two full SHA-256 passes each verified 330,946 protected
paths / 7,747,602,230 bytes, including original adaptive returns,
source/owner changes, old evidence and the exact target/donor contents. The entire
original working-tree patch and status matched after recovery. Current-image
peak RSS was 233816064 B; inventory took
195.050 s and execution/verification 316.015 s,
plus the prospective conservative 600 s diagnostic/review/publication allowance,
within 3,600 s / 512 MiB / 96 MiB cleanup limits. The cleanup-only emergency
floor did not authorize any test/build/account work.

Private evidence: `.maturin/q121-16-8/attempt-002/resource-recovery-02` retains
the admission, exact original metadata/hash roster, host review, both complete
reads, durable operation intents/completions, worker log and result. Protected
delta SHA-256: `184be831e55b7f7706a09591e7505f55bae65f496360e5e27e428d63ab1efb44`. A publication delta binds
the genuine prior-report image and this additive report; terminal/post-commit
receipts bind the final files. Storage PASS does not promote a financial gate.
