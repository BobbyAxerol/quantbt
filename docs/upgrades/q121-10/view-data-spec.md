# Parent Policy View Data

Q121-10 defines chart-ready facts, not a new renderer or account reducer.
Rendering and installed consumer certification remain Q121-15/16. Public input
and result examples are in [policy examples](policy_examples.md).

## Identity And Clocks

Join the native `order_execution.algorithms` task, trace and child buffers to
`order_execution` reports using policy/profile/task/order/command/report IDs.
`array_schema` supplies dtype, width and column names; validity masks distinguish
missing from zero. Times are integer nanoseconds. Task target revision is1 and
immutable in this profile; command revisions are separate.

Task times include start, planned submit, deadline, actor-known frontier and
physical as-of. Actor traces retain reference resolution, observed-at, trigger,
decision and command revisions. Order reports retain economic/available/received
times and actual fill deltas. Command tables retain request/arrival/effective
times. Never draw a future received quote/fill as client-known earlier.

## Quantities And Completion

`original_target_count` is denominated by `quantity_unit`: lots, quote-notional
or quote-fee-inclusive counts. Actual/known entry demand, gross entry/exit lots,
working, submit/cancel-pending, unreleased and terminal quantities remain separate.
Never add a quote count to a lot count. Actual completion divides **actual entry
demand filled** by **original target**, not sum of child acceptances. Replacing a
child cannot restart the denominator. `actual_entry_task_status` does not imply
protection-flat, package-complete, settled or account-closed.

Canonical child ownership plus signed actual financial postings determine
inventory. Quote and third-currency fees stay in their native currencies. Base-
fee protective contracts and short spot protection are explicitly unsupported;
do not derive spendable holdings from gross fills for those combinations.

## Panels

| Panel | Canonical Fields | Required Qualification |
| --- | --- | --- |
| BBO/chase | Reference side/k/age, resolved/submitted/accepted price, actual fill/reject/cancel, attempts/deadline | Price levels are not queue ranks; role/fees come from actual matching |
| Bracket/trailing | Eligible entry lots, observed-at and trigger-at, activation/extreme/stop, split exits and cancel-effective times | Trigger is not fill; pending TP budget can delay fill-OCO stop protection |
| Slicing/TWAP | Original target, release schedule, filled/working/cancel-pending/unreleased/terminal counts | Submit/cancel-pending still consume budget; no burst or automatic market remainder |
| Financial context | Account-native postings, report fees/roles, valuation vintages and native NAV | Display FX/mark is separate from execution quotes; no synthetic trade metrics |

Keep quantity and financial panels separate. Gaps, stale references and omitted
details carry explicit status; never interpolate or substitute zero. Native
locus means generic modeled local execution, not a verified venue-native API.

## Retention And Evidence

Score/compact retain task summaries but intentionally omit child/trace audit
details. Audit is bounded: `trace_dropped > 0` gives `PARTIAL_TRACE`, not complete
audit certification. Canonical summary is JSON-safe and cold-path only; it does
not replay execution. Public tiny traces and their financial fingerprints are
retained with hashes in the phase report. Reused observed facts are one prior
public slice, not independent samples or empirical queue/latency calibration.
