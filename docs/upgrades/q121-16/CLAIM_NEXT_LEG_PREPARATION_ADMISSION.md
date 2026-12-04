# Remaining Claim And Next-Leg Funding Compositions

Existing Q121-16.8 under the [completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[phase plan](../../../upgrade/implement.md#q121-16-8) and
[detailed guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md).
The previous goal turn made verified progress: five bounded public controls and
host custody committed as9bbbab3. Do not rerun those controls or completed studies.

First read08:17:46UTC23November2026. New lane
`.maturin/q121-16-8/attempt-002/claim-next-leg-01`; immutable stop09:47:46UTC.
Preceding lane is closed; no deadline, cost or receipt is reset/reused.

## Exact Existing Obligations

HDA-03: join actual claim accrual, partial/final payment and whole-account risk
using the same native state; locked and available receipt custody both contribute
value, but neither claims nor locked units are silently spendable cash. Use
independent rational wallet/debt/claim/position math and fixed-state risk snapshots.
No double yield/delta when accrued receivable is replaced with paid cash. Inspect
the actual transport and failure path before registering the exact short roster.

LEG-06: one disjoint sidecar prepares sequential package controls for input,
output and third-currency fees; quote-size buy, lot/minimum-notional and zero
after rounding. Actual net next-leg resource, residual custody, rejected/no-order
dispositions and fee/no-double-charge behavior must be joined, not inferred from
single fee helpers. At most7 source recipes, no synthetic venue-fidelity claim.

Initial permission is source/stdlib pure/AST preparation only: zero SDK/native
imports, accounts, optimizer/fits, builds or network. Close writers, seal exact
request/oracle/output and runtime admission before fresh target or finance.
If the source lacks a required capability, retain the gap and register a narrow
contract rather than weakening the requirement. A121-21 attribution remains
separate: no weight-based invented allocation, account rerun or zero residual.

## Resources And Custody

One test/financial worker and numeric thread1. SourceRSS<=512MiB,
RAMavailable>=512MiB. Source commands<=600s, including420s conservatively booked
(main300/review120); per-command<=180s, sidecar<=60s/64MiBread/256KiBreview.
Whole lane including future admitted runtime and host custody<=1,800s.
Retained<=32MiB, source scratch<=64MiB, disk>=5GiB+96MiBforecast and10,000inodes.
Runtime work/limits are not implicit in source preparation.

Only new lane/scratch is initially disposable. Preserve genuine preimages before
tracked edits. Inherit risk-leg-composition-01/closure/protected-delta.json,
SHA264f7e7cd0c8573151ee904257e20a067541965337e3e89737b2837f64380c33,
and its valid final-validation/terminal receipts. Close writers before seal;
host-owner checks/two full protected reads precede cleanup/local commit. All old
FAILs, evidence, artifacts, source/data/private alphas/environments and offline
dependencies remain protected. Preserve the unrelated owner plan hunk. No
production/default/version change, CI/push/release or16.6reopening is implied.
