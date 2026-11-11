# Q121-16.4 U07 Fee-Baseline Pure Successor Cleanup

11 November 2026, UTC. **PASS_REGISTERED_INACTIVE_SCRATCH_CLEANUP**;
operational status only, not native acceptance or phase closure.
[Admission/inventory](../upgrades/q121-16-4/U07_FEE_BASELINE_SUCCESSOR_ADMISSION.md),
[results and limits](../upgrades/q121-16-4/U07_FEE_BASELINE_SUCCESSOR_REPORT.md),
[machine result](../upgrades/q121-16-4/u07_fee_baseline_successor_result.json).

## Removed Inventory

Only these two ignored, reproducible and inactive pytest scratch roots:

- `.maturin/q121-16-4/attempt-001/scratch/u07-fee-baseline-successor-01`
- `.maturin/q121-16-4/attempt-001/scratch/u07-fee-baseline-successor-02`

Single stable Q121runtime owner lock held. Host view PID1=systemd;
151PIDs checked via cmdline/cwd/fd/maps,0busy owners. Reviewed internal test
symlinks and two FIFOs were not followed. No external scratch symlink accepted.
Protected1262source pins,3283historical files and23current evidence files
match before/after;62financial intent hashes unchanged. Exact additive source
of the failed first pure entry remains archived; original FAIL not rewritten.

## Measurements

| Item | Actual |
|---|---|
| Scratch file allocation before |3174400bytes |
| Scratch after |Absent for both registered roots |
| Free bytes before |13033172992 |
| Free bytes after |13038452736 |
| Observed free delta |+5279744bytes |
| Free inodes after |6207105 |
| Combined two-lane retained at capture |1769472bytes, below2MiB |
| Whole-phase retained at capture |120311808bytes, below128MiB |
| Cleanup time |2.263030812seconds |

Free-space delta is observed filesystem change, not a promise that all
5279744bytes came solely from removed regular files. Directory entries and
concurrent filesystem activity can differ from summed file allocation.

Raw receipt:
`.maturin/q121-16-4/attempt-001/u07-fee-baseline-successor-02/cleanup.json`,
SHA256 `e20b62a3524f338a19b630a41648da5d6f49724bcb57479c81113c11a72caa2a`.
All packets, failed/successful receipts, input blobs, logs/JUnit, wheels,
source/data/private alphas, current environments and offline dependencies stay.
No wheel staging, restore, native import/account/build, network, service action,
CI/push/release or16.5. Metadata closeout verifies source/custody once more
without rerunning tests or financial accounts.
