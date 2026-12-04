# Q121-16.4 Traded-Financing Cleanup

Status: **PASS terminal cleanup**, local operational scope only. See the
[four-control report](../upgrades/q121-16-4/TRADED_FINANCING_CONTROL_REPORT.md).

All four financial owners, cold checks and the read-only delegate are terminal;
the delegate is closed. Host inspection checks **176 PIDs** (PID1 `systemd`),
including command lines, FD/maps/cwd, and **6,687 protected files**. Zero busy
owners and zero protected hash mismatches occur.

Only the two approved ignored inactive roots are removed:

- `.maturin/q121-16-4/attempt-001/scratch/observation-v2-import`
- `.maturin/q121-16-4/attempt-001/scratch/traded-financing-pytest`

Available bytes increase from 14,113,681,408 to 14,119,772,160:
**6,090,752 bytes / 5.809 MiB observed recovery**. Available inodes after cleanup
are 6,212,324. Retained evidence at that check is 30,003,200 bytes / 28.613 MiB,
below the approved entire-phase 64 MiB. Final command receipts add a small amount,
which is checked again at terminal handoff; this is not summed apparent cache
size or a guarantee about unrelated host writes.

Exact old/new native wheels, source/raw packs, original pilot16/18ledger and
all passing/failed evidence remain. No environment/dependency cache/service/
notebook is removed or stopped. Staging is absent and requires exact verified
restoration before another native execution; no wheel rebuild occurred.

## Retained Wrapper Failure

`commands/cleanup-01/entry.json` was created before the cleanup tool's terminal-
owner census. The tool correctly refused that nonterminal entry **before host
inspection or deletion**. Its `FAIL_RETAINED` receipt is preserved, not changed
to PASS; no financial session or scratch deletion occurred. The manual successor
records its wrapper entry only after the cleanup owner returns, passes the full
host/protected check, and keeps `cleanup-02/receipt.json` separately.

The failed wrapper lacks a complete measured timer; its full 120-second admitted
command ceiling is charged to the 900-second aggregate budget, as for the two
earlier preparation-only child timers. No resource ceiling is increased or
financial retry authorized by this correction. There is no remaining cleanup
ordering blocker in this tranche.

Receipts under `.maturin/q121-16-4/attempt-001/traded-financing/`:
`cleanup.json`, `cleanup-protected.json`, and both `commands/cleanup-01` and
`commands/cleanup-02`. Post-cleanup documentation updates are reviewed separately;
they do not rewrite financial inputs, source manifests or historical receipts.

Operational PASS does not admit the nine long campaigns, clear other family/
data blockers, close all16.4, activate16.5 or grant CI/publication.
