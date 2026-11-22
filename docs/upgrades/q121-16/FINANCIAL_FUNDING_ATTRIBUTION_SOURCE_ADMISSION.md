# Financial Funding Attribution: Source Admission

22 November 2026 UTC, baseline `bf973b0`, existing Q121-16.7 EXM-04/05 under
the [completion contract](COMPLETION_EXECUTION_CONTRACT.md). Read
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan),
[public control parent](FINANCIAL_OUTCOME_PUBLIC_CONTROLS_REPORT.md) and
[cleanup](../../BUILD_TEST_CLEANUP.md). No new phase, default or release grant.

## Exact Increment

Implement a focused immutable native-fact funding attribution module and its
independent tests. This increment does not claim current public funded-outcome
integration: that follows only after source authority and accounting joins pass.
Do not weaken the existing static/order profile guards or reinterpret an old
result as before-execution bound. Existing producer/registry/reducer outputs,
source identities, account calculations, Rust and endpoint defaults stay intact.

Native `CarryTraceV1` is already emitted as nine signed-int64 columns: event ID
(original u64 bits), economic/available clocks, account/currency or -1, eligible
lots, amount count, requested lots and disposition. A complete retained trace
must match native visited count; retain/hash the entire immutable population,
not just rows selected after outcomes. Strict shape/types/ranges/chronology,
unique IDs, two's-complement ID decoding and copy/pickle/tamper checks apply.
Missing/incomplete trace is unavailable, never a zero-funding population.

Join paid `carry.entitlements` and `carry.funding_payments` to this chronology,
actual native position fills and the existing exact-count episode projection.
Funding belongs to the position entitled at its economic boundary, not the
position present at payment or correction time. Use actual lots, never requested
lots. Funding precedes fills at an equal economic timestamp. Payment after
close must retain its original episode. Final native payment amounts/revisions
are the as-of authority, including signed credits, debits and explicit funding
corrections; never recompute rate-times-price or a price-based PnL.

Match whole Funding-channel SettledCashflow amounts and Available cash journal
deltas exactly to the complete final payment population; do not turn reserve
transfers, unrelated cash channels, fees, unpaid claims or missing membership
into funding. Zero payment is legal without a cash posting. Pending entitlement
or a non-unique historical episode mapping is unavailable. Duplicate/mismatched
IDs, known count/currency/exposure inconsistencies and tampered content are
invalid. Ambiguous late-fill restatement is not guessed. All source calculations
are attribution of committed integer facts, not another account ledger.

## Gates And Limits

Author literal credit/debit, partial/reversal/closed-before-payment and same-time
funding-before-entry/exit controls; exercise multiple instruments/payments,
correction vintages, zero events, missing/duplicate/foreign/censored clocks,
nonzero-to-zero errors, copy/pickle and immutable hashes. Independently review
membership and cash reconciliation before collection. Run source/negative tests
and affected exact-count/page regressions plus architecture. Reuse one existing
actual funding packet cold if the retained trace is complete; label it archived
fact attribution, not current public runtime or a new source binding. No native
import/account/session/replay/JIT/optimizer/fit/build/network/private alpha.

Lane `.maturin/q121-16-7/attempt-001/financial-funding-attribution-source-01`.
Parent is the five-control final delta/custody and all three post-custody
validation files. Genuine plan preimage precedes edits; preserve owner hunk and
every historical FAIL/cost. Source budget600command seconds plus reserved120
publisher/360custody within1,200total; commands<=180seconds, hard stop22Nov12:00
UTC, one worker/thread, RSS512MiB, scratch64MiB, retained64+16MiB, available
RAM512MiB, disk5GiB plus entire remaining forecast, inodes10000. No full study
or account retry. Unknown source failure is retained, diagnosed and gets a
documented narrow successor before continuation, never an automatic retry.

Exit requires exact current tests and cold disposition, failure-inclusive work
ledger, report/index, two complete inherited hash passes, two host PID/FD/maps
checks, exact ignored inactive scratch cleanup and local commit. Public funded
producer, full correction restatement/action authority, remaining16.7/16.8and
CI/release stay OPEN. Partial foundation qualification is not phase completion.
