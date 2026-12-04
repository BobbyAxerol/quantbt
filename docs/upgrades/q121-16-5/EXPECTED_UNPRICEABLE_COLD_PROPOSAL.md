# Expected-Unpriceable Cold Oracle Successor

Approval requested; not activated by this document. Follow
[current report](ACTUAL_INPUT_RECOVERY_REPORT.md),
[phase](../../../upgrade/implement.md#q121-16-5) and guide9/14/35/40/42.

## First Divergence

W0-BASE returned full output, no exception/capture errors,3fills/6reports/
21postings. Native statusUNPRICEABLE/navnull, MissingFx(CurrencyId(1)),
carry_pending_events0/outstandingempty. Native financial_replay.rs uses this
status for a successful return with unavailable NAV; INCOMPLETE is a different
failed-replay path. The current cold accounting/source guards reject any status
other than COMPLETE before verifying money/source. Preserve that FAIL.

## Narrow Contract

Keep COMPLETE-only as the existing default. Add explicit opt-in for expected
UNPRICEABLE only in these admitted source pilots. Before accepting that status,
derive terminal FX availability/staleness from the declared committed input
facts and actual held balances, require NAVnull and invalid account-NAV masks,
no exception/capture errors, complete output custody and no pending/censored
financial work. Zero base must not become unpriceable merely because FX is absent.

All existing per-operation money/fee/quantity/clock/accounting and source/depth/
shared-depletion checks remain required. No fake refresh, zero fill, alternative
mark, synthetic NAV, increased tolerance, price/fee/margin/recipe/core/Rust change.
INCOMPLETE and unexpected UNPRICEABLE remain failures. Valuation status and
account completion must be reported separately.

## Work And Tests

1. Independent cold valuation witness and opt-in guards, default unchanged.
2. Pure controls for missing/stale/future FX, positive/zero base, invalid masks,
   incorrectly numeric NAV, real INCOMPLETE/exception and mismatched status.
3. Cold-audit the existing W0-BASE packet without rerunning that account.
4. Only if every gate PASS: fresh-stage the same wheel/identity and execute the
   five unused source slots, one complete packet/cold audit before the next.
   Reuse exact K01/K02 witnesses and W0financial packet; maximum8accounts total.

## Budgets And Custody

No cap reset. Source upper453.95143706897466/600seconds and execution
upper326.235311770346/2400seconds carry all prior failures. Keep native120seconds,
RSS2GiB (pure512MiB), packet4MiB/header256KiB/256arrays and9175040byte reserve.
Sourceproof6MiB and combined execution40MiB/phase96MiB stay; reuse predecessor
pin/stat manifests to avoid duplicating their tables. If headroom is insufficient,
stop and report rather than deleting evidence or silently moving it elsewhere.

Preserve all receipts, data, input blobs and wheel. No checkpoint decode or
HTTP/build is needed. Only a newly registered ignored inactive staging root may
be cleaned after host PID/cwd/FD/maps/lock and custody checks. First new failure
stops, no automatic retry. No16.6/CI/push/release or wider observed/calibration PASS.
