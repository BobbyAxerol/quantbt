# Q121-16.4 U08 Checkpoint Cleanup

Date: 10 November 2026 UTC. **PASS_HOST_CLEANUP_AND_CUSTODY**.
Scope: [admission](../upgrades/q121-16-4/U08_CHECKPOINT_ADMISSION.md) and
[report](../upgrades/q121-16-4/U08_CHECKPOINT_REPORT.md).

Only `.maturin/q121-16-4/attempt-001/u08-checkpoints-01/scratch/` was eligible:
three bounded pytest runs, including deliberate symlink-rejection fixtures and
pytest current aliases. No environment/build/native extraction or dependency
cache was created or removed.

First host cleanup stopped before deletion on the symlink inventory.
`cleanup-fail-01.json` retains failure and tool-reported0.802759398s wall, not
exact approval/orchestration overhead. All targets were then reviewed as
internal to registered scratch. Successor uses symlink-safe rmtree, never
traverses targets, and preserves the failure/protected manifests.

`cleanup-02.json` records host PID1 `systemd`,165hostPIDs, zero busy cwd/fd/map
references, no source/evidence mismatch. Sandbox PIDs are not a host proof.
Shared runtime lock is held; no PID/service is signalled.

- 2,847 historical phase files retain exact hashes/sizes.
- All2,260baseline source pins and67current proof pins match.
- 29new evidence files were separately pinned before cleanup; FAILs, final
  JUnit/receipts, bundles/panels/projections and source entries stay.
- Nine intent ledgers remain16/4/9/2/8/8/5/3/2=57; zero new finance.
- Scratch allocation368,640bytes, excluding symlink targets; scratch now absent.
- Observed host free delta+1,040,384bytes includes filesystem/directory effects,
  not an isolated reclaim benchmark. Free bytes12,745,621,504/inodes6,207,991.
- Phase path-accounted bytes before writing cleanup receipt128,077,824, below
  128MiB ceiling134,217,728. Successor cleanup1.826845671s.
- One delegated boundary task closed without a patch; completed locally.
- One execution/numeric worker;221PASS plus34subtests; maximumRSS55,396KiB.
- Five new test/cold commands5.83494345s; prior C1 commands6.42800778s count
  toward600s. Entry/custody and both cleanups are separately recorded overhead.

Root `.maturin/q121-16-4/attempt-001/u08-checkpoints-01/`: entry/delta manifests,
cleanup-protected-new manifests and failed/successor cleanup receipts remain
create-only. Final static/commit readbacks are appended, not substituted for
historical observations. Artifacts/data/private alphas/envs/services remain.
Q121-16.4 remains open; cleanup is not an economic/full-guide certificate.
