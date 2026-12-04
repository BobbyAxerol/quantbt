# Q121-16.7 - Actual-Work Producer Hook Review

## Status

READ_ONLY_SOURCE_REVIEW, not producer implementation or measured-work evidence.
`optimization/work_telemetry.py` currently reduces immutable leaf receipts;
it does not observe strategy/account execution. No new study or benchmark ran.
Keep historical counters unavailable where the original record cannot prove them.

## Candidate Hooks And Remaining Definitions

| Counter | Authoritative hook | Required qualification |
|---|---|---|
| strategy_evaluations | `walkforward._call_strategy_for_indices`, immediately before actual prepared/direct strategy dispatch, including failure. | Existing profiling increments after success. Signal generation and account execution are different work. |
| callbacks | Actual user delegation in `financial_wfo_runtime._PermittedFinancialCallbacks.on_order_event`; standalone callback dispatch in `financial_order_adapter.run_native_financial_orders`. | Do not double-count framework wrappers or suppressed callbacks; include raised callbacks. |
| commands | Actual `owner.submit_orders` dispatch, including rejected/failed submissions; native actor dispatch for internally generated commands. | `context.submit` stages intent; retained unique command IDs omit duplicate physical submission attempts. |
| fills | Native `order_execution.original_fill_count` before close/reset and from a retained partial owner. | Qualify nonzero-fill/cumulative/correction semantics; report count is not fills. |
| native_boundary_calls | Actual batch/session construction, advance, submit, failure/finalization crossings. | Keep execution/control, getters and cleanup breakdown; do not infer calls from callback counts. |
| scored_bars | Execution owner with an explicit scoring-window attribution. | Financial owner currently has no equivalent native bar counter: keep UNAVAILABLE/null. Requested hours, daily observations and carry_visited are not substitutes. |

This map is not authority to call an unavailable financial bar count zero or
rename daily observations as native bars. A route-specific work contract or
an actual producer extension must be declared before its study/measurement.

## Complete Physical Invocation Join

Persist intent before dispatch: run/study/fold/trial/task, invocation ID, role,
typed request hash, callback/factory source, params or deployment schedule,
permitted clocks, facts, RNG/lifecycle, retention and exact artifacts. Request
hash alone does not bind callback behavior. Resolve it after window preparation
but before native execution.

Assign roles upstream for candidate IS, counterfactual forward, observer/history
label, deployment and selected replay. Cover scorer misses at physical_positions,
meta observer_evaluator, continuous deployment and Mode5selected-audit execution.
Do not reconstruct those roles from a generic independent_diagnostic label.

Proposal duplicates/cache hits/shard aliases retain logical dispositions and
links, not invented physical executions. One generation can serve multiple
scoring windows. Observer execution and later history publication are one
execution. Persist failed/cancelled/partial work before closing the owner; an
incomplete capture makes totals unavailable. Continuous owners require actual
same-session deltas. Carry's filtered decisions list is not a callback ledger.

## Ownership

Python owns strategy/callback dispatch and invocation provenance; native owns
its actor/fill work. The reducer joins evidence without estimating unknown
counts. Implement after the current16.6native source seal closes; do not mutate
sources underneath a running qualified producer.
