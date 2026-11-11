# Q121-16.4 Carry Price/Fee Native Cleanup

11 November 2026, Asia/Saigon. **HOST_CLEANUP_PASS**.
Operational resource/custody receipt, not original-pilot or whole-phase PASS.
[Admission/inventory](../upgrades/q121-16-4/U04_CARRY_PRICE_FEE_NATIVE_ADMISSION.md),
[qualification report](../upgrades/q121-16-4/U04_CARRY_PRICE_FEE_NATIVE_REPORT.md),
[machine result](../upgrades/q121-16-4/u04_carry_price_fee_native_result.json).

## Before Qualification

The retained cap stayed128MiB. Pure context/storage tests ran before any
relinking. The approved exact-byte source-pin dedup checked151host PIDs and
117paths, relinked90paths to identical bytes/modes, retained every original
path/hash and all CAS aliases. Allocation fell130,752,512 ->112,754,688bytes;
observed free bytes rose17,997,824. Inode/mtime may change, not content or mode.
No receipt/log/JUnit/wheel/data was deleted or compressed to satisfy the cap.
Receipt: `.maturin/q121-16-4/attempt-001/carry-price-fee-native/pin-storage.json`.

## Terminal Cleanup

All12guarded commands PASS and exact candidate/source/cold gates complete
before cleanup. The shared owner lock is acquired; host PID1is systemd,148PIDs
checked with cwd/fd/maps/cmdline,0busy owners.9,044protected files match after
deletion,0missing/hash mismatches. Protected manifest SHA256:
`8f396203d246fa12f7a31bb00daa0554d99fa09b83c351ad1036564336ebd91c`.

Only registered ignored inactive roots beneath
`.maturin/q121-16-4/attempt-001/scratch/` were removed:

- `carry-price-fee-cargo`
- `carry-price-fee-import`
- `carry-price-fee-pytest`

All three are absent. Disk free11,201,204,224 ->13,151,756,288bytes gives
observed increase**1,950,552,064bytes**, not a directory-size estimate.
Retained117,161,984bytes at cleanup is below134,217,728; the terminal receipt
adds a small allocation afterward. Keep the exact wheel, source-pins,
candidate/build receipts, all command logs/JUnit and historical failures.
Preserve dependency caches, existing environments/build trees, private alphas,
data and running services.0services/environments removed; no old pilot rerun.

Receipt: `.maturin/q121-16-4/attempt-001/carry-price-fee-native/cleanup/receipt.json`.
Commands402.866123s+cleanup6.735287s+metadata30s=439.601410/1800s. This is a
guarded cost ledger, not conversation wall time or a speed benchmark.
Owned peak RSS1,234,001,920bytes/scratch1,951,571,968bytes satisfy2GiB/4GiB.

## Final Metadata Boundary

After cleanup, only the plan and cleanup runbook summaries are intentionally
updated; final native report/machine/this cleanup doc are additive. Native
runtime/harness/test/admission source remains byte-identical to executed pins.
Final metadata custody checks must classify exactly those two summary deltas,
not exempt production files. The user's unrelated plan hunk is kept unstaged.
One pure-test author agent was closed before launch/cleanup.

Actual loaded extension proof was taken before removal. Staging no longer
exists: future approved execution must reinstall the exact sealed wheel and
check loaded identity again, never fall back to installed/old held native.
Four held plus29unadmitted original cases remain separately gated. NoHTTP,
market optimizer, CI/push/release or16.5 occurred.
