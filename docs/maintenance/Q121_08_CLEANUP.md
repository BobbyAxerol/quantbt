# Q121-08 Terminal Cleanup

Executed2026-11-06 07:35UTC after all build/test/capture owners exited and all15
delegates were closed. One shared OS flock remained in place; its inode was not
unlinked. Host PID1 was `systemd`;147 process command/maps/FD/cwd views were checked.
No busy owner or protected hash mismatch was found among1,239 files.

Receipt: `.maturin/q121-08/attempt-001/cleanup.json`; protected manifest:
`cleanup-protected-pins.json` beside it. Only reviewed ignored inactive roots in
the [execution plan](../upgrades/q121-08/test_execution_plan.json) were removed:
Cargo, pytest, Numba and seven unpacked candidate imports. The listed Hypothesis
root did not exist. No whole cache, environment, source, private alpha/data,
wheel, receipt, failure log or unrelated service was deleted.

| Observation | Bytes |
|---|---:|
| Available before | 14,804,746,240 |
| Available after | 15,897,530,368 |
| Actual filesystem increase | 1,092,784,128 |

Free inodes after cleanup:6,223,500. This is actual filesystem recovery, not a
sum of overlapping directory sizes. Retained evidence is about19MiB against64MiB.
The exact v7 wheel and extension identities remain in the
[phase report](../upgrades/q121-08/phase-report.md). Its import scratch must be
restored from that exact wheel before rerun; the primary environment and offline
test libraries remain available. No installed/public certificate is inferred.

After cleanup, the cold report classifier was corrected to distinguish an empty
target from a wholly zero-selected command. The initial report is preserved;
`reporting-reconciliation-001.json` verifies the one reviewed tool-only change
against cleanup pins and all remaining protected hashes unchanged. This is not
an accounting change or a retroactive rewrite of cleanup evidence.
