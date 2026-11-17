# Q121-16.7 - Reactive Work Join Source Cleanup

17 November 2026 UTC. **PASS_HOST_CUSTODY_AND_REACTIVE_JOIN_SCRATCH_CLEANUP**.
[Report](../upgrades/q121-16/REACTIVE_WORK_JOIN_SOURCE_REPORT.md),
[index](../upgrades/q121-16/reactive_work_join_source_result.json).

| Measurement | Actual |
|---|---:|
| Host PIDs / protected files | 179 / 50,974 |
| Exact preimage-backed source/plan transitions | 4 |
| Inactive scratch files / links removed | 547 / 0 |
| Scratch remaining | 0 bytes |
| Observed free-space change | +246,226,944 bytes |
| Final free bytes / inodes | 5,872,336,896 / 5,887,143 |
| Retained at cleanup, before publication | 16,662,528 bytes / 64 MiB ceiling |
| Cleanup wall time | 13.055534 seconds |

Only this lane's registered compiler/test scratch was disposable. The exact
executed native test binary, all source/preimages, receipts/logs/old failures,
old wheels, real account evidence/data, environment and offline dependencies
remain. Host ownership and protected hashes were checked before and after
deletion. New source still requires current-native and actual public/runtime
qualification; deleting scratch does not certify an installed artifact.
