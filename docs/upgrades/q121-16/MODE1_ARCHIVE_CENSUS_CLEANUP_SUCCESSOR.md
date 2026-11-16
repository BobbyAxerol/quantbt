# Archive/Census Cleanup Successor

16 November 2026 UTC. The first cleanup stopped on FileNotFoundError while
removing an already removed empty `scratch/import` directory: its bottom-up loop
removed both each child and the same directory again from its parent's list.
Only registered ignored synthetic scratch was targeted; no source/account/
artifact/evidence path was a deletion target. The intended inventory/protected
manifest was still in memory, so that interrupted command is NOT a certified
cleanup. Preserve its error and do not infer an exact reclaimed-byte/file count.

Book the full120s alarm bound for that interrupted read/hash/cleanup command,
not a measured duration. Prior180.070229s becomes300.070229s before recovery.
New successor must first persist the remaining exact inventory and protected
hash manifest, host-check no owners and revalidate all7,977Carry pins. Delete
files/internal links once, then remove each directory only when its own bottom-
up walk frame finishes. Verify all preserved hashes afterward. No tests/accounts
rerun, no source/economic/cap/deadline change; original600s/12:52stop remains.
The failed attempt stays FAIL_RETAINED, separate from a later successful cleanup.
