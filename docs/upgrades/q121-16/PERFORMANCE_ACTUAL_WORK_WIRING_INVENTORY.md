# Actual Work Producer Wiring Inventory

## Current Reactive Follow-Up

17November2026: [actual controls](REACTIVE_ACTUAL_CONTROL_REPORT.md) now prove
R1audit/scalar,R2/R3/R3B, original-result witness and actual fork worker work
capture on the fixed32barfixture, with full raw off/on/accounting and partial
failure custody. Shared callbacks have one owner; off-work stays unavailable.
Source/native/IPC plumbing is no longer source-only for these finite controls.
This does not close automatic full-WFO source/generation/role lineage, other
owners, scoring-calendar authority, cancellation/plateau soak or performance.
The original15November inventory below remains a dated read-only baseline,
not an assertion that later producer patches have not happened.

## Scope And Disposition

Read-only source inventory for Q121-16.7, 2026-11-15. Only this document was
written. No imports, tests, accounts, native execution, builds, benchmarks,
network requests or commits were performed. This is not implementation or
execution admission. The current 16.6 rendering work is outside this inventory.

Keep the six PASS / 28 INCONCLUSIVE N04 comparisons and historical 27
INCONCLUSIVE records unchanged. Keep the measured Mode1 latency regression;
neither this inventory nor the Carry profile identifies its cause. In particular,
higher latency is not evidence of encoder cost without a matched profile.
Existing p50/p95/RSS limits and full-study methodology remain unchanged.

References: [producer review](PERFORMANCE_PRODUCER_REVIEW.md),
[counter contract](ACTUAL_WORK_TELEMETRY_CONTRACT.md),
[Carry identity audit](CARRY_REUSE_AUDIT.md), and
[16.7 plan](../../../upgrade/implement.md#q121-16-7).

`src/quantbt/optimization/work_telemetry.py` is the immutable reducer/reference,
not a producer. Inspection found no production use of its `WorkLedger`,
`InvocationWork` or `CounterEvidence` in the traced paths. Its six definitions
and leaf-only aggregation should not be replaced by existing profile counters.
The map below concentrates on eight production surfaces; neighboring dispatch
and native export files are identity dependencies, not an unrestricted edit list.

## Concrete Hook Map

| Priority / Surface | Current path and missing hook | Counter owner / custody requirement |
|---|---|---|
| P0 / `walkforward.py` | `WalkForwardEngine.optimize_params.objective` (~1921) rejects duplicate parameters before `evaluate_params_is`; `evaluate_params_is` (~2127) generates once, then builds full-IS/shard tasks. `_score_strategy_outputs_with_scope` (~2723) carries study/trial/candidate/stage/seed. `_score_strategy_outputs_batch` (~2761) dispatches only `physical_positions`, excluding exact aliases/cache hits. | Keep sampler attempts/COMPLETE/PRUNED/FAIL in their own ledger. Register intended physical work before dispatch; retain logical-task-to-physical-ID aliases. Do not issue execution leaves for duplicate proposals or copied shard metrics, and do not infer zero native work from a PRUNED state. Register each batch element when it actually starts; preserve already completed elements if a later element fails. |
| P0 / `walkforward.py` | `_call_strategy_for_indices` (~3041): prepared `generate`, `build_signal`, `generate_signal`, and callable strategy branches. Current `strategy_calls` / `python_strategy_entries` update after successful generation/validation. | Evaluation dispatcher increments immediately before the selected delegation, including raises. Warmup, preparation, validation and output slicing are separately classified, not extra evaluations. A single generated IS output feeding several score tasks is one strategy dispatch, not one per score leaf. Its observation needs a unique physical owner/link; never copy the same count onto every shard. |
| P0 / `backends/financial_wfo_scorer.py` | `FinancialWfoEndpointScorerV1.__call__` (108), `score_batch` (154), `prepared_cache_metadata` (165), `release_prepared_state` (168). `financial_delegate_calls` increments only after `execute_window` returns. Measurement-status errors can follow successful execution. | Bind candidate context to a physical invocation before execution; freeze the account leaf even when a subsequent score is undefined or raises `FinancialWfoMeasurementError`. Preserve batch prefixes, constructor/preparation failures and score failures independently. Existing delegate-call stats are neither complete attempted accounts nor native FFI totals. |
| P0 / `optimization/meta_selection/domains/execution.py` | `ExecutionDomainAdapter.observer_evaluator` (74), inherited by `FinancialDomainAdapter`: creates an auxiliary engine, calls `auxiliary._call_strategy`, then `self.evaluate(... execute_window(...))` directly. This does not call the financial scorer's `__call__`. | Pass the same run-local capture owner into the auxiliary dispatcher and execution thunk. Bind task/candidate/POST_SEAL_FORWARD identity and one physical observer-forward leaf. The later history publication is a consumer of that result, not another account or another set of counters. Classify actual independently executed history/counterfactual work explicitly; do not relabel every history record as executed work. |
| P0 / `backends/financial_wfo_runtime.py` | `execute_financial_window` (52): `window.prepare`, fresh strategy factory, `_PermittedFinancialCallbacks`, account execution, then `score_financial_wfo`. `_PermittedFinancialCallbacks.on_order_event` (17) suppresses closing-boundary decisions. `attach_financial_wfo_result` (77) finalizes/attaches results and releases scorer state. | Common financial execution/capture choke point for scorer, observer and final stitched account. Resolve prepared request identity after preparation, retain an attempted-dispatch identity if preparation fails, and finalize before release. Count actual user callbacks immediately before `self.strategy.on_order_event`, not every wrapper call. A stitched window is one continuous account, not one account per part. Attach the complete ledger only after final deployment and required witnesses are included. |
| P0 / `backends/financial_order_adapter.py` | `run_native_financial_orders` (65): static `run_financial_replay`; feedback constructor (89), `advance_orders` (91), callback (94), staging/validator (95-97), failure finalization (100-102), `submit_orders` (107), result (108), close (110). Existing `calls += 1` follows successful callback/validation. | Execution bridge owns actual crossing events; user dispatcher owns callbacks; command dispatcher owns submitted command elements. Increment submission attempts immediately before owner submission, including native rejection/raise. `FinancialOrderContext.submit` only stages: a callback that stages then raises submits no commands. Capture terminal/partial counters before `close`, including advance/submit/finalization failures, without calling execution twice for telemetry. |
| P0 / `core/financial_replay.py` | `run_financial_replay` (204) makes the static `run_financial_account_v1(request)` call; `native_financial_module` (110) performs metadata/capability checks. | Instrument the static execution crossing once here, not both here and at its adapter caller. Metadata/handshake/getters are not execution FFI. Feedback construction/advance/submit/failure/finalization must use the same declared bridge classification, with a separate session-construction count. One financial invocation, one session and many FFI calls are different populations. |
| P1 / `endpoint.py` | `_run_walk_forward` final execution near 4054-4059 calls `execute_window` directly and then `attach_financial_wfo_result`. `_WalkForwardEndpointScorer` selected-audit path near 5377-5378 calls `_score_fallback(... report_level="audit")`. | Final stitched execution bypasses candidate scoring and needs a deployment identity. Requested selected audit/replay execution needs its own ID and retention-bound request digest, never an alias to a score account. Use the common financial runtime hook where possible; do not widen the legacy scorer patch merely to claim coverage for unregistered modes. |
| P1 / `rust/crates/quantbt-engine/src/orders/execution_v1/output.rs` | `OrderExecutionStateV1::output` currently publishes `original_fill_count` as the count of `OrderReportKindV1::Filled` (~127); exported through `rust/native_event/src/order_output/execution.rs`. | Native execution owner must qualify the mapping to committed nonzero fill events, including partial/cumulative/correction/duplicate semantics. Python retained fill rows are not a substitute. Internal actor submissions also need owner-side attempt counts; Python callback submissions cannot cover algorithm/package-generated commands. No authoritative financial scored-bar producer was identified in these paths. |

Routing references, not extra proposed instrumentation: `wfo_execution.execute_window`
(360) routes typed financial windows to `execute_financial_window`;
`backends/financial_wfo_adapter.execute_financial_wfo_account` (16) authenticates
the original request/result around `endpoint.simulate` and supplies the existing
`financial_wfo_request_identity`. `PublicMetaRuntime.observe` (395) subsequently
publishes the observer result. These consumers must preserve, not recreate, IDs.

## Ownership Rules Before Wiring

- Define the run-local intent/physical-ID allocator independently of successful
  score rows. Bind run, study, trial, fold, candidate, role, clock/cutoff, account
  opening/lifecycle, retention, request identity and exact producer revision.
  Keep pre-preparation attempts visible without inventing a valid prepared
  financial-request hash. Reconcile expected and terminal leaves on both success
  and failure. `WorkLedger` cannot itself prove the expected roster is complete.
- Six-counter leaves must be disjoint. Strategy generation may be shared across
  full-IS and shard accounts: explicitly assign that dispatch once or retain a
  separately owned dispatch observation linked to the account leaves. Freeze
  this mapping before implementation; duplicating parent counts is not valid.
- For continuous sessions, use same-session opening/closing deltas captured
  before reset/release, never subtract counters from different accounts. A
  failed/canceled account can have complete telemetry; an unavailable snapshot
  must remain PARTIAL/UNAVAILABLE, retaining known prefixes without summing them
  as complete study totals. A failed cleanup must not erase the execution error.
- `callbacks` must exclude suppressed WFO-boundary wrapper calls. Observe zero
  only through an active qualified producer; use null/reason for missing owners.
  `commands` counts submitted elements, not callbacks, strategy intentions,
  accepted-only orders or unique retained commands. Internal and external command
  origins require a disjoint owner breakdown before combining them.
- `native_boundary_calls` needs an enumerated execution-call classification.
  Record constructor, advance, submit, callback-failure and result-finalization
  crossings separately; classify getters/cleanup explicitly rather than treating
  all extension access or a hard-coded per-account value as execution work.
- `scored_bars` remains UNAVAILABLE until the financial owner has an explicit
  executed scoring-calendar unit/counter. Requested hourly bars, daily score
  samples, observation-grid size, carry events and advance calls are different
  quantities. Do not rename any of them to satisfy the six-counter contract.

## Minimum Focused Tests And Cost

Costs below are prospective engineering/qualification scope, not elapsed-time
estimates or execution permission. S means one local seam; M means cross-layer
failure/identity integration; L requires native definition/export qualification.

| Order / Cost | Smallest useful test set | Required invariant |
|---|---|---|
| 1 / M | Fake dispatcher/scorer: successful/raising strategy; prepared generation; full-IS plus exact shard alias; duplicate proposal; cache miss/hit; second batch element raises. | One count per actual delegation, independent expected IDs, completed prefixes retained, no leaf for an unstarted element, no alias double count, sampler states not financial counts. |
| 2 / M | Fake feedback owner: constructor, advance, callback, validator, submit, failure-finalization and result-finalization each raise in isolation; staged-then-raise; returned-vs-staged commands; rejected native submission. | Increment at actual dispatch/submission, no staged-command count, partial custody before close, original exception preserved, no automatic replay or extra finalization for instrumentation. |
| 3 / S | Boundary wrapper: interior callback, first-action boundary and closing/passive-only boundary; actual user callback raises. | Wrapper events differ from user callbacks; exact original economic advancement and suppression policy unchanged. |
| 4 / M | Tiny fake account routing: candidate scorer, inherited financial observer/auxiliary engine, published history, final stitched deployment, explicit selected score and audit witnesses. | All bypasses joined to one collector; publication does not execute or count again; separate physical accounts/retentions get distinct IDs. |
| 5 / M | Telemetry disabled/enabled parity through the same deterministic test doubles; fresh run, reset, cancellation and failed-output release. | Identical params, ask/tell order, RNG/lifecycle records, objectives, decisions, account outputs and retention; detached metadata survives release; no mutable collector leaks between runs. Reuse existing reducer negatives rather than duplicating them. |
| 6 / L | Separately admitted native owner witnesses: nonzero/zero/partial fills, cumulative duplicate/correction reports, rejected submissions, internally generated commands, scored-calendar progress and interruption. | Owner counts match the declared physical units across score/audit retention; honest UNAVAILABLE until each mapping/export is qualified. Python fake-owner tests cannot close this gate. |

Suggested first bounded patch: shared run-local capture support plus dispatcher,
scorer, financial runtime, financial order bridge and observer-context propagation
(roughly 6-8 Python modules, depending on existing helper placement). Leave the
immutable reducer definitions unchanged. Static bridge and final-deployment
coverage cannot be omitted merely to meet a file budget. Native owner/export
changes are a separately bounded follow-up if required; do not claim all six
authorities complete from a Python-only patch. Do source/fake-owner qualification
first, then separately admit original-account parity and a current pilot.

## One Fresh Current Carry Study

This dependency inventory is not a new recipe or a launch command. Preserve
ETHUSDT 1h, rolling 730D, the exact 28 monthly origins January 2022-April 2024,
128 attempts/fold, legacy TPE/seed731, causal Mode4, the original parameter
space, one IS shard with declared deterministic reuse, full candidate/label
union, and active `ridge_origin_sum_v1` (lambda10, minimum12matured origins,
predicted-Q floor -0.10). Preserve the explicit undefined-IS/OOS policies and
support masks; never replace undefined pairs with zeros. No Mode5 substitution,
shortened study, winner-only replay, warm start or new economic policy.

Before prospective admission, freeze and authenticate:

1. Current `examples/q121_public_carry.py` provider/strategy/endpoint factories,
   `_q121_carry_inputs.py` exact decimal prices/funding/request builder and
   `_q121_carry_policy.py` actual SELL-limit/fee policy. Bind `CarryFacts` source
   identity, market/custody identities, spot/perpetual/funding pack and boundary
   inputs from `tools/q121_runtime/wfo163_public_market.prepare`, exact calendars
   and availability cutoffs, not just DataFrame shape.
2. Current WFO/meta/financial source plus collector producer revisions, numerical
   daily-NAV scorer/metric and request identities, compatibility/schema/handshake,
   dependency locks, interpreter and actually loaded core/native origins. Relevant
   risk admission/completion-price/fee changes invalidate historical native
   equivalence despite both wheels reporting 0.4.4. The historical wheel
   `762c4078471c8280981f5918d3706057199bb5710108b8e48b8576f2d2b4a8f1`
   and N04 comparison wheel `e54cdfb1a48be6706f91890d3afc1c1eea70111a2a15faeacbe3ac596a0c16fa`
   are references, not authority to select today's artifact by version alone.
3. Fresh run-local history/model/policy/account/RNG ownership, exact sampler
   configuration and trial identities, source/input/config/native hashes and
   opt-in telemetry contract in the study manifest before search. Collector
   identity must propagate into the auxiliary observer engine as well as the
   primary engine; no reuse of historical mutable history/session state.
4. Explicit original-account witness roster. `tools/q121_runtime/wfo163_study.py`
   `replay` (97) executes a score account AND an audit account for each requested
   applied/native-policy witness. Its `run` also obtains the public final account.
   Count each physical execution separately; `full_report`/archive readback and
   account-parity checking are not new accounts. Bind score/audit retention and
   applied versus same-pool-native policies to separate IDs; register these
   witnesses before launch rather than discovering them from returned results.
5. Qualified owner counters/failure custody and a complete expected lineage
   across attempted candidates, observers/counterfactuals, deployment and explicit
   witnesses. Reconcile sampler attempts separately from accounts/sessions/FFI.
   One fixed-account parity result cannot certify every study candidate.
6. A separately admitted current fixed-parameter pilot forecast, prospective
   wall/RSS/disk/retention limits and cleanup inventory. Historical 10,887.96s or
   37,313.79s is not today's ETA. Instrumented diagnostic profiles stay outside
   uninstrumented timing samples. Do not rerun unaffected P-TA/P-EXEC or repeat
   historical benchmarks as a substitute for wiring/identity qualification.

Historical Carry attempts, undefined folds and negative/inconclusive results
remain evidence in their original contracts. Completion of wiring, this document
or one fresh study alone does not close 16.7 sustained-resource/performance gates
or 16.8 final artifact/installed acceptance.
