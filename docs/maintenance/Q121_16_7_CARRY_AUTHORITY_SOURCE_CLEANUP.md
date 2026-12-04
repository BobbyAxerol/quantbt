# Carry Authority Source Cleanup

16November2026UTC. Five exact ignored source lanes have host-verified cleanup
PASS. The [result index](../upgrades/q121-16/carry_runtime_authority_source_result.json)
contains full before/after states and sealed receipt hashes; the
[source report](../upgrades/q121-16/CARRY_RUNTIME_AUTHORITY_SOURCE_REPORT.md)
retains all four failures and every command/cleanup debit.

Only registered inactive scratch/pytest roots were deleted. Host PID counts
169/168/166/172/172; protected-file counts7140/7308/7330/8036/8622. Removed
47/356/3258/5815/11288synthetic files, no links. Observed free deltas were
-9027584/+4608000/+20553728/+34803712/+64790528B, not directory-size claims.
Final combined retained20828160B/32MiB, free12360028160B/6108253inodes; empty
scratch parent4096B remains. No source/data/real evidence/FAIL/artifact/current
environment/offline dependency was removed, and no account was rerun.
