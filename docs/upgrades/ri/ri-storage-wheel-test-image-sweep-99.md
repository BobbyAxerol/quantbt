# RI storage sweep — Historical wheels and test images

The sweep recovered **119,889,920 available bytes (114.34 MiB)**
and 56 free inodes. Together with the preceding 12-pair cleanup,
the two measured windows recovered **150,675,456 bytes (143.70 MiB)**.

| Resource | Verified disposition |
| --- | --- |
| Build artifacts | Consolidated the allocation for 48 byte-identical direct/rebuilt core-wheel pairs. Historical artifact names and independent build receipts remain available. |
| Test images | Consolidated four rendered PNGs with the same digest in each of the three RI-11 test roles. All 12 paths and the render proofs remain available. |
| Docker images and build cache | The daemon reported 0 B of build cache. All four listed images had container references. |
| Data and older build objects | The original market, account and failure fixtures remain under custody. The historical Cargo ELF had no exact counterpart in the surveyed native wheels. The offline interpreters and regression environments remain available for replay and builds. |

The host check covered 173 process entries. All 108 artifact names
were outside the Q121 /99 custody index. A separate exit pass
rehashed the 108 artifacts and 105 additional pins, including the
wheel producers and closure receipts. The current native import and
RI Git state matched. The first preflight stopped before any mutation
when a Phase 12 producer referenced a wheel built in Phase 10. The
continuation bound all three affected exit receipts before proceeding.
Treat the retained artifact names as read-only because byte-identical
names now share an inode.

RI owns the cleanup. Q121 owns the pending /100 funding-completion
contract and terminal delivery. Phase 12 financial-evidence and
release gates continue under the unified plan.

[Machine receipt](ri-storage-wheel-test-image-sweep-99.json) ·
Exact inventory (`upgrade/local/ri-v1.2/upgrade/private/ri/RI-12/disk-retained-duplicates-99/inventory.json`) ·
[Prior cleanup window](ri-full-closure-storage-recovery-99-continuation.md) ·
[QMS fixture custody](../../maintenance/QMS_PRE_E06_05_CLEANUP.md)

## Final fixture-cache follow-up

After Q121 /100 published, a final pass recovered 53,248 available
bytes and ten inodes. It retired the QMS data-directory Python
bytecode after regenerating it byte-for-byte from the retained
source. It also retired five standard pytest cache files from the
closed Mode 5 native gate. The host scan checked 170 process entries.
The QMS source, gate logs and receipts were among 27 pins rehashed.
The three measured windows recovered 150,728,704 bytes (143.75 MiB).
[Machine receipt](ri-storage-fixture-cache-followup-100.json) ·
Exact inventory (`upgrade/local/ri-v1.2/upgrade/private/ri/RI-12/disk-fixture-cache-followup-99/inventory.json`)
