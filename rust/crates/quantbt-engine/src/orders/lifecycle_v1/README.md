# Q121-08 Single-Order Algebra

Passive modeled-profile state for storage in the existing authoritative arena.
No registry, account, matching, venue binding, strategy projection, or Python
types. The parent `orders/mod.rs` is deliberately not modified by this author.

## API

- `SingleOrderV1::new(order, task, report_mode, limits)` creates an empty lifecycle.
- `request(CommandRequestV1)` stages Submit, Amend, or Cancel. Submission is not
  acceptance. One pending command is allowed; lifecycle remains independent.
- `resolve(CommandResolutionV1)` records actual effective acceptance/rejection.
  Terms contain `total: u64` and `price_count: Option<i64>`; totals are not leaves.
- `apply_report(ExecutionReportV1, ReportAdmissionV1)` reconciles actual quantity.
- `expire(EventTimesV1)` applies an explicit effective expiry boundary.
- `expire_with_ordinal(EventTimesV1, EconomicOrdinalV1)` supplies a certified
  same-timestamp source/cause position for that boundary.
- `quantities()` returns `QuantityStateV1: Copy`. Lifecycle, pending command,
  current accepted revision, and immutable history slices have separate getters.

All quantities are unsigned magnitudes in the owner's declared size quantum.
The owner binds instrument, unit, multiplier, side, price quantum and supported
constraints before acceptance; conversion to signed financial counts is checked
by that owner. This module does not round, size budgets, or calculate fees.

## Effects And Identity

Requests/expiry return `QuantityChangeV1`; resolutions add outcome and priority;
reports add current/previous report facts. Signed deltas are `i128`. Working
quantity is resource demand, not a currency balance. A pending cancel releases
nothing; its effective acceptance removes only then-unfilled working demand.
Money, reserve and order effects must commit together in the shared owner.
Stage/checkpoint this value alongside that owner's transaction if it can fail.

Exact command/report retries preserve the complete original row and return
`applied == false`; they do not replay effects, including after corrections.
An existing ID with changed content is an error. Report IDs identify immutable
envelopes: normalize transport retries to the original ID/times before calling.
Order, task, command, accepted-revision, fill and report IDs are distinct types.
The run owner assigns globally nonrecycled IDs and retains terminal routing.
Rejected amendment revision identities remain claimed in command history.

Incremental mode keys executions by FillId. Cumulative mode keys snapshots by
source sequence and uses the highest sequence, not the sum: 1/2/3/3 yields 3.
Mixing modes is rejected. A correction has a new ReportId, an increasing
ReportRevision, unchanged key/order-revision/execution time/certificate, and explicit
`AuthorizedCorrection { previous }` naming the latest report for that key.
The caller authenticates authorization. Price-only corrections still emit both
facts; monetary/basis effects belong to the financial authority. Cumulative
snapshots/corrections must preserve quantity/time ordering across source
sequences; inconsistent snapshots fail explicitly, not via guessed fills.

## Frozen Boundaries

Amendment below filled quantity is a retained business rejection; the old
accepted revision remains. Same-price non-increase retains priority; price
change or increase loses it only at acceptance. Failed amendments keep old
terms. An amendment exactly equal to filled closes without inventing a fill.

Execution time, availability and receipt use Q121-03 `EventTimesV1`. Actual facts
require economic <= available <= received; actor-frontier visibility and causal
dispatch remain owner duties. `CommandResolutionV1` and `ExecutionReportV1` add
`economic_ordinal: Option<EconomicOrdinalV1>`, retained on accepted revisions,
terminal facts and acquired priority. `None` preserves boundary-first behavior.
At equal economic timestamps, only two `Some` certificates permit ordinal
comparison. The owner certifies a comparable source/cause order across those
facts; a receipt index or unrelated per-source sequence is not a certificate.
Availability/receipt never supply or override this economic ordering.

Old-revision executions must precede the next revision's effective position.
An execution certified before a tied cancel/expiry remains eligible, including
when received after the terminal ack. Equal/later ordinals, or either missing
ordinal, do not override the strict boundary-first upper bound. An execution
certified before its own revision's acceptance is rejected. Backdating a new
boundary across already-committed executions is an error; a certificate proving
those executions precede the tied boundary allows it without deleting fills.
Certificate changes conflict with retries and are not authorized corrections.

Terminal closing facts never reopen on correction. A busted Filled close can
have positive terminal remainder: use `quantities().is_complete()`, not the
historical closing reason, for actual completion. Overfill is always explicit.

All command, accepted-revision and report/correction history is bounded. Capacity
or fallible-allocation errors do not change semantic state; nothing is evicted.
The retained bounded history is identity evidence, not a financial fill ledger.

## Qualification

At delegate handoff these tests were UNRUN; the delegate executed no build,
compiler, test, formatter, installation, financial job or commit. Main subsequently
qualified41 lifecycle cases, including12 same-time ordering controls, inside the
Q121-08 serial native foundation run (293 cases across domain/engine). This is
passive-algebra qualification, not the shared-session/public execution gate.
Main continues to own runtime integration and final certification.
