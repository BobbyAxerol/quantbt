# Q121-16.7 - Detached Reactive Work Reconciliation

**SOURCE_AND_SAVED_EVIDENCE_SCOPED_PASS / SIX_COUNTER_AND_WHOLE_STUDY_OPEN.**
20 November 2026 UTC; baseline `1e8ba70`.
[Admission](REACTIVE_WORK_LEDGER_ADMISSION.md),
[fixture recovery](REACTIVE_WORK_LEDGER_FIXTURE_SUCCESSOR.md),
[source-local reuse review](REACTIVE_WORK_LEDGER_REUSE_SUCCESSOR.md),
[independent review](REACTIVE_WORK_LEDGER_REVIEW_SUCCESSOR.md),
[result index](reactive_work_ledger_result.json).

## Implemented Contract

`capture.reactive_work_ledger_snapshot()` performs a detached join of the
existing source plan, original reactive invocation, reducer and calendar
owners. Disabled capture returns `None` without importing a ledger. No new
account engine, request type, process message, observer execution or optimizer
is introduced. Execution/accounting/metrics/selection/RNG/defaults are unchanged.

Work units are disjoint: strategy-generation dispatch, execution crossing,
shared batch callback, and individual native account. The original task roster
is retained independently, including aliases, source-local cache hits,
NOT_STARTED, FAILED and PARTIAL/unreturned work. Request/role/task/producer and
sidecar joins must agree; a missing owner or unresolved task blocks aggregate
totals while preserving measured prefixes. A batch returning successfully does
not make a failed participant successful. An account completed before a later
adapter exception remains COMPLETE with `dispatch_outcome=FAILED`.

Source-local reactive cache reuse follows the existing `reused_tasks()`
producer: completed physical origin, matching candidate/fold/stage/role and
bound generation IDs. It does not invent legacy financial execution keys.
This is a lineage check, not independent authentication of a cache producer.

## Retained Actual Evidence

These are cold reuses of seven controls already run under the
[preceding exact-wheel qualification](REACTIVE_CALENDAR_WFO_ACTUAL_REPORT.md),
not seven new runs or a repeat of an optimizer.

| Saved Case | Dispatches | Account Slots | Logical Tasks | Cache Hits | Not Started | Callbacks | Native Scalar Visits |
|---|---:|---:|---:|---:|---:|---:|---:|
| Mode 4 scalar |16|16|16|0|0|480|360|
| Mode 1 process |12|12|12|0|0|420|300|
| Mode 5 local batch |4|7|13|6|0|186|363|
| Original metric local |2|2|2|0|0|76|76|
| Original metric process |2|2|2|0|0|76|76|
| Expected scalar error |1|1|12|0|11|3|3|
| Expected process error |1|1|12|0|11|3|3|
| Total |38|41|69|6|22|1,244|1,181|

Five completed case plans now reconcile without unresolved source relations.
The two interrupted plans retain all 22 unstarted task IDs; they are not called
complete coverage. Shared callbacks count once, not once per batch participant.
Slots are submitted native account owners, not successful trades/proposals.
Mode 5 here is the already registered legacy full-robust fixed-matrix control,
not a new 256-proposal formal calibration or causal OOS study.

## Tests And Preserved Failures

49 current new pure/negative tests PASS, including all six routes, missing and
foreign owners, source-local reuse mismatch, incomplete physical prefixes,
overflow, distinct participant/delegate outcomes, immutability/copy/pickle and
default-off ownership. 291 distinct existing regression nodes qualify through
217 unchanged PASS plus 74 successor nodes; earlier repeated new-suite nodes
are not added to this count. Architecture and final publication/cleanup checks
are recorded separately in the result index.

Independent review added three counterexamples: a missing failed/cancelled
owner, duplicate physical task ownership, and a source-span/generation swap.
The corrected reducer blocks each case while retaining observed work. Those
counterexamples are part of the current 49-node suite; the earlier 45-node
qualification is retained historically, not substituted for the corrected code.

The original regression failure remains: its historical-source fixture tried
to spawn Git under a no-subprocess guard. Recovery supplies only the exact
hash-verified historical bytes for the one declared read. The runtime-owner
lock also rejected an early cold launch while regression was still running;
its prelaunch entry/failure and cost remain. No child/account ran for that
rejected launch. Original unresolved-cache output is retained alongside the
qualified successor output, not rewritten into PASS.

## Limits And Next Work

`scored_bars` remains UNAVAILABLE/null, with a route-unit reason; native scalar
visits, accepted daily/bar return samples, and Python result-metric reductions
are not interchangeable. External metric work remains `NOT_OBSERVED_NOT_ZERO`.
Neither six-counter nor whole-study qualification follows from this ledger.
The original lost Python work/public return cannot be reconstructed from these
controls; no old study was rerun to manufacture it.

R04 still needs external-metric/complete route-work authority; R05 keeps the
locked whole-work/performance disposition; R06 retains its completed study but
needs finite final import/default/handshake/permitted-wrapper/accounting joins.
Remaining R07 owners and final16.8 are not closed here. P0--P3 is not declared
complete by telemetry. No new speedup/economic benefit, installed final pair,
remote portability, CI or release claim is made.

## Resource And Custody Exit

One source/cold worker, zero native imports/accounts/fits/optimizer/builds.
The exact scratch inventory, host ownership, two protected hash passes,
measured bytes/inodes/RSS/cost, retained failures and new evidence hashes are
required by the result index before exit. Only the admitted inactive scratch
is eligible for removal; exact artifacts, scientific inputs/outputs, private
alphas, current environment and offline dependencies remain protected.
