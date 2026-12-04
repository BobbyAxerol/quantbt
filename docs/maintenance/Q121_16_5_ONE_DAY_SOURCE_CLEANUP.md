# Q121-16.5 One-Day Source Cleanup

## Scope And Result

**PASS_REGISTERED_SCRATCH_ONLY**, 11 November 2026, UTC.
This is a cleanup/custody result, not native replay admission or phase PASS.
[Source report](../upgrades/q121-16-5/ONE_DAY_SOURCE_REPORT.md) and
[machine facts](../upgrades/q121-16-5/one_day_source_result.json) retain source,
clock, framing and continuity limitations.

Exactly one registered scratch root was removed:
`.maturin/q121-16-5/attempt-001/scratch/one-day-source-01`.
It contained no remaining allocated file bytes; workers had already closed
temporary directories. The observed free-space increase was 4,096 bytes,
not a claim of substantial cache reclamation or exclusive host attribution.
No unrelated cache, environment, service, mount or data directory was deleted.

## Ownership And Custody

- Host PID1 was `systemd`; 160 host processes checked, zero scratch owners.
- Stable `.maturin/q121-runtime-owner.lock` held through verification/deletion;
  the lock inode was not unlinked. No new account/native process was started.
- Scratch root was ignored, canonical and free of symlink traversal.
- All 4,877 active execution pins verified; 4,942 protected files hashed before
  and after removal, zero missing files or hash mismatches. Protected files
  include old receipts/failures, current tools/tests, raw sources, artifacts
  and the owner's unrelated plan change.
- The read-only review delegate was closed. No build, native staging, optimizer,
  HTTP retry, CI/push/release or Q121-16.6 work was launched during cleanup.

Evidence is in the ignored lane
`.maturin/q121-16-5/attempt-001/one-day-source-01/cleanup.json` and its
`cleanup-protected-pins.json` manifest. Terminal custody binds their hashes;
historical receipts were not edited.

## Retention And Resources

| Item | Actual At Cleanup | Limit / Disposition |
|---|---:|---|
| Protected raw payloads | 192,098,712 bytes | Retained; disposal not authorized |
| Raw allocated space | 192,110,592 bytes | Raw + scratch <=512 MiB |
| Remaining scratch file bytes | 0 | Scratch root removed |
| Preparation/evidence allocated bytes | 5,742,592 | <=32 MiB; final metadata checked separately |
| Free disk after cleanup | 12,609,015,808 bytes | >=5 GiB +512 MiB |
| Free inodes after cleanup | 6,204,743 | >=10,000 |
| Available RAM after cleanup | 6,842,884,096 bytes | >=512 MiB |

The 183.20 MiB of raw captures are source evidence, not unused scratch. They
remain protected alongside the failed decode, original empty trade slices,
successful recovery, original header omissions and pre-worker wrapper failures.
No raw deletion is implied by the scratch-cleanup approval.

This document and the terminal receipt were written after the host check;
final metadata/resource checks are recorded in
[terminal custody](../upgrades/q121-16-5/one_day_source_terminal.json).
No engine/accounting/API/native wheel or previous scientific result changed.
