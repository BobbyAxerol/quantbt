# Q121-13 Cleanup

Status: **PASS for the registered local scratch cleanup**, not release or
financial certification. Follow the [cleanup runbook](../BUILD_TEST_CLEANUP.md).
The [phase report](../upgrades/q121-13/phase-report.md) and
[qualification](../upgrades/q121-13/local_qualification.json) preserve source,
artifact, test and scope identities separately.

## Admission And Ownership

The owner approved an offline core wheel/sdist plus clean wheel-target consumer
under one numeric thread,2GiB RSS,4GiB scratch,64MiB retained and5GiB disk
reserve. No native rebuild, new environment, network or financial replay was
authorized or performed. Final commands ran sequentially under the shared
Q121 runtime lock; all three phase delegates were closed before cleanup.

At `2026-11-06T22:49:52.425194+00:00`, cleanup used the host process view:
PID1=`systemd`,176PIDs checked through command/cwd/FD/maps, no busy owner.
Before deletion1,370 source/artifact/receipt/offline-library hashes were pinned;
all matched afterward. No source, primary environment or unrelated service was
removed or stopped.

## Exact Inventory

Only these existing registered ignored roots were removed under
`.maturin/q121-13/attempt-001/scratch/`:

- `pytest/`
- `numba/`
- `core-build/`
- `core-consumer/`

The other six registered roots were absent, not broadly searched for deletion.
Exact artifacts from every producer round, native candidate/public wheels,
original failed and passing receipts/logs, private data and borrowed offline
test dependencies remain. Consumer targets require fresh installation to rerun.

## Measured Result

| Field | Actual |
| --- | ---: |
| Available bytes before |15,450,804,224 |
| Available bytes after |15,520,870,400 |
| Observed available-byte increase |70,066,176 (66.82MiB) |
| Free inodes after |6,220,847 |
| Protected hash mismatches |0 |

The source receipt is
`.maturin/q121-13/attempt-001/cleanup.json`; its full content is also retained in
the qualification. Available-space change is measured, not inferred from `du`
or hard-linked path sizes. The5GiB reserve remains satisfied. Earlier build
frontend/output-path failures stay failed historical evidence, not cleanup PASS.
