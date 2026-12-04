# Current Reactive Native Producer - Cleanup

17 November 2026 UTC; [report](../upgrades/q121-16/REACTIVE_CURRENT_NATIVE_PRODUCER_REPORT.md).

| Measurement | Actual |
|---|---:|
| Host PIDs / protected files |178 /51,170 |
| Authorized preimage-backed source/plan transitions |3 |
| Inactive compiler/staging files / links removed |341 /0 |
| Observed filesystem free change |+139,550,720B |
| Free after cleanup / inodes |5,801,672,704B /5,886,779 |
| Scratch remaining |0B |
| Retained before publication / allowance |7,757,824B /64MiB |
| Cleanup |19.688128681s |

Host PID/FD/maps, exact scratch inventory and protected hashes verified before/
after deletion. Exact wheels/source/preimages/originalFAIL/logs/data/env/offline
cache kept. No account, blanket deletion, rebuild or site-packages mutation.
Native staging is no longer installed; fresh RECORD/source/hash proof required
later. Publication/postcommit custody is recorded separately.
