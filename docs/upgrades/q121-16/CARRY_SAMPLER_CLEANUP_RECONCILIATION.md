# Carry Sampler - Read-Only Cleanup Reconciliation

16 November 2026 UTC; successor within the unchanged 21:26:40 hard stop and
600 s aggregate commands. Original source/runtime/account limits stay unchanged.

The registered host cleanup removed only the six reviewed empty scratch roots
(27 directories; inventory has no files or links). Its last assertion then
failed because its process lifetime RSS high-water exceeded 512 MiB. The exact
value and final result were not saved; keep this FAIL, never report its resource
gate as PASS or invent its before/after free-byte delta. The durable inventory,
delete intent, protected delta and tool traceback remain evidence.

Perform a fresh READ-ONLY custody audit, <=60 s/command within the original
aggregate budget, RSS <=512 MiB. Use streaming hashes and the existing recursive
protected manifest; check all original 7,977 Carry pins, host inactivity, exact
absence of the already-removed roots and current free bytes/inodes. Save the
failure classification and a successor poststate receipt before assertions.
Do not recreate/remove any root, rerun sampler/account work, relax a resource
gate, alter old receipts, rebuild or run CI/release. Retained addition remains
inside the original 16 MiB; scientific state remains unchanged.

The first failure's cause beyond its observed assertion is UNKNOWN. A bounded
streaming poststate audit can qualify present custody, not retrospectively
certify the failed command's peak, timing or cleanup free-space delta.
