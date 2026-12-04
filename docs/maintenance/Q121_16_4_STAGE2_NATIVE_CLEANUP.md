# Q121-16.4 Stage 2 Native Cleanup

Date: 9 November 2026, Asia/Saigon. This is operational cleanup only.
The [native pilot report](../upgrades/q121-16-4/STAGE2_NATIVE_REPORT.md) retains
both original failure receipts, their approved cold reconciliation and the
completed eight-case bounded pilot/parity gate.

## Reviewed Inventory

Only the ignored inactive roots in the
[approved inventory](../upgrades/q121-16-4/STAGE2_NATIVE_INVENTORY.md) were removed:

- `.maturin/q121-16-4/attempt-001/scratch/stage2-native-pytest`
- `.maturin/q121-16-4/attempt-001/scratch/observation-v2-import`

The first cleanup preceded requalification/restoration; the second followed
the failed saved-packet audit; the third followed all eight accepted packets
and their full cold parity readback. No financial worker was left running. Each
cleanup used the host PID view (`/proc/1/comm = systemd`), including FD, mappings
and cwd checks, then protected-file hash comparison.

## Receipts

Root: `.maturin/q121-16-4/attempt-001/stage2-native/`.

| Receipt | Host PIDs | Protected files | Busy/mismatch | Observed free-byte delta | Seconds |
|---|---:|---:|---:|---:|---:|
| `cleanup-01/receipt.json` | 168 | 7,499 | 0 / 0 | +9,084,928 | 6.011565 |
| `cleanup-02/receipt.json` | 169 | 7,558 | 0 / 0 | +24,764,416 | 6.094299 |
| `cleanup-03/receipt.json` | 169 | 7,737 | 0 / 0 | +20,905,984 | 6.158615 |

These are measured host free-space changes, not directory-size or hard-link
reclaim estimates. The final receipt records:

- Registered roots absent; scratch **0 bytes**.
- Whole-phase retained **87,224,320 bytes**, below 128 MiB.
- Disk free **13,870,841,856 bytes**; free inodes **6,210,196**.
- Aggregate charged wall time **154.191790 / 1,200 seconds**, including all
  three cleanups, failed/passing commands, earlier metadata and the conservative
  diagnosis charge. Final metadata verification adds its measured cost.
- No environment removal, service stop, native execution, build or HTTP action
  during cleanup; all protected hashes match.

The exact wheel/candidate, source, market data, four original requests, old and
new session ledgers, complete financial packet, callback/public metadata,
JUnit/logs and every failure remain. Native staging was removed and requires
fresh exact-wheel restoration before another approved native consumer/run.

## Acceptance Boundary

Cleanup **PASS** does not change either financial/cold **FAIL_RETAINED** to PASS.
The separate approved `reconcile-first-02` passes the original saved packet,
with no account rerun. Seven later cases and the final fresh eight-packet
consumer pass; the four family/generic pairs have exact full numeric/policy/
reason parity. Current-source tests pass **496** cases with zero skip/error.
This closes the short Stage 2 pilot scope, not the entire Q121-16.4 family/data
program. No transition to 16.5/16.6 or CI/release is implied.
