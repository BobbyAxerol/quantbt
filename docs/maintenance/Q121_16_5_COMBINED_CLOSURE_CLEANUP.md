# Q121-16.5 - Combined Closure Cleanup

## Scope And Custody

The owner-approved [registration](../upgrades/q121-16-5/COMBINED_CLOSURE_REGISTRATION.md)
and narrow metadata-pin recovery keep all failures and costs. Fresh seal and
collection PASS; pure stops at 225 PASS / one FAIL / 35 NOT_RUN. Architecture
is NOT_RUN. Operational cleanup PASS is not source/financial qualification.
See [report](../upgrades/q121-16-5/COMBINED_CLOSURE_REPORT.md) and
[facts](../upgrades/q121-16-5/combined_closure_result.json).

Host cleanup checked 161 PIDs with cwd/FD/maps review and found zero scratch
owners. All 1,262 sealed source/metadata pins, predecessor evidence, historical
payload stat identities and 11 current evidence files reconciled. Historical
payload verification is stat-only, not a new byte/hash/decode claim. All source,
data, private alphas, PASS/FAIL logs, exact wheels and environments were kept.

## Removed Inventory

Only ignored, inactive, reproducible synthetic scratch was removed:
`.maturin/q121-16-5/attempt-001/scratch/g-combined-closure-01`.

- Removed logical bytes: 2,273,280.
- Observed free-space change: +2,891,776 bytes; not a second saving.
- Scratch after cleanup: zero.
- Combined old+new retained: 1,482,752 bytes / 2 MiB.
- Phase nonraw: 63,889,408 bytes / 96 MiB.
- Free disk: 12,019,310,592 bytes; free inodes: 6,201,945.
- Available RAM: 6,589,702,144 bytes.

Source upper **667.769101 / 900 seconds** includes the retained failed seal,
approved recovery and bounded final diagnostic/metadata/cleanup allowance.
Native debit stays 577.6772434144054 seconds. No native/account/build/network,
payload decode, new environment or background worker was used. Two authoring
sidecars were closed before seal. No broad cache deletion or reclaimed-byte
claim for retained evidence. Q121-16.5 remains OPEN; no 16.6/CI/push/release.
