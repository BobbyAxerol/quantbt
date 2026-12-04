# Legacy Actual-Work Next Hook Review

2026-11-15 UTC. Bounded source-only sidecar to active Q121-16.7 completion.
Only this file changed; no imports, tests, native/account execution, builds,
benchmarks, network or commits. Carry pilot admission belongs to main.

## Current Source Baseline

Read against `PERFORMANCE_ACTUAL_WORK_WIRING_INVENTORY.md`, the six-counter
contract, and current `FINANCIAL_WORK_LEDGER_SOURCE_REPORT.md`/source. The
inventory's no-production-capture finding is historical: W0/W1/W2 dispatch
capture, financial bridge capture, lineage and financial reduction now exist.
That financial implementation does not certify legacy/nonfinancial accounts:
`work_lineage.py` exports `SOURCE_FINANCIAL_LINEAGE_ONLY`; its physical account
join and `financial_work_ledger.py` require financial-window/bridge evidence.

Legacy routing is plural, not one scalar execution path:
- `endpoint.py:5335` tries `NativePreparedPublicWfoScorerV1.score_batch`, then
  ordered `__call__` fallback; `:5367` selects single prepared, portfolio
  prepared or endpoint fallback, with separate Mode5 selected-audit retention.
- `endpoint.py:5508` single prepared calls `score_signals` OR `run_signals`;
  `:5681` portfolio prepared does likewise. Meta/Mode5 disable scalar scoring.
- `endpoint.py:5494` fallback uses `execute_window` for execution routes,
  otherwise a temporary endpoint; final stitched execution is outside scorer
  batches (`_run_walk_forward`). Proxy scoring is another non-account path.

## Six Counter Owners And Existing Quantities

Paths below are repository-relative; line anchors identify inspected source.

| Counter | Concrete nonfinancial owner hook | Existing quantity and limitation |
|---|---|---|
| `strategy_evaluations` | `walkforward.py:_call_strategy_for_indices` (`:3067`, direct delegates `:3180-3199`); `strategies/wfo_prepared.py:generate` (`:88`, actual W1/W2 delegates `:106/:113`). | Existing `strategy_evaluation` spans already observe user dispatch, including raises. Reuse these IDs; generation shared by full-IS/shards is one dispatch, not one per score/account. Warmup/projection is not another evaluation. Reactive event callbacks remain a different population. |
| `callbacks` | `strategies/driver.py:PreparedStrategyAdapter.call` (`:142`), immediately around `fn(view, writer)` / `fn(callback_context)` after context construction; native-driven delegates in `rust/native_event/src/reactive_numeric.rs:invoke_callback` (`:3388`) and batch/block delegates. | `callback_count` (`driver.py:168`) precedes context construction, so is not sufficient for exact actual delegation on construction failure. Native `python_callback_calls` and batch counts exist but require failure custody and physical-batch versus per-candidate attribution. Suppressed/missing callbacks are not user calls. |
| `commands` | Rust direct-target admission in `rust/crates/quantbt-execution/src/target.rs:execute_direct_target` (`:1076`), shared-portfolio owner in the same file; event command submission at `_native_event_rust.py:process_bar` immediately before `step/step_typed` (`:2724-2730`), and native reactive ingestion. | Direct-target `command_count` counts nonzero resolved target deltas before downstream rejection, not every input target (resolution failures occur earlier). Typed metadata exposes it as `native_execution_command_count` (`native_vectorized.py:292`). `commands_compiled`, writer rows and scheduled commands are not submitted-command authority. Define each route's mapping, including rejection/internal origins, before using the contract counter. |
| `fills` | Direct-target committed update `target.rs:1154`; shared-portfolio commit helper (`:1661`); event `FullSession` original step/score counters and `reactive_numeric.rs:record_step_native` (`:2870`). Numba owners: `core/vectorized.py:_engine_units_v2`, `core/engine.py:_engine_portfolio`, `_engine_portfolio_equity_sizing` and route-specific legacy engines. | Rust `score.fill_count` exists; prepared complete-row adapter exposes `fill_count` (`native_prepared_evaluation.py:189/:744`), but hot `score_columns()` omits it (`rust/native_event/src/prepared_evaluation.rs:1142`). Numba returns account arrays/liquidation flags, not original fill counters. Qualify nonzero/partial/liquidation semantics per owner; never derive fills from period positions, report trades, turnover or retained row count. |
| `native_boundary_calls` | `native_prepared_evaluation.py:evaluate_score_columns` immediately before `_native_runtime.execute_score` (`:552`), plus alternate `evaluate` crossing (`:502`); `native_vectorized.py:_rust_target_payload` before `request.core.execute_typed` (`:240`); static/reactive event execution bridges separately. | `native_wfo_public.py:score_batch` increments its boundary stat only after successful execution/adaptation (`:234-244`). Rust worker `native_entry_calls` (`prepared_evaluation.rs:533`) counts request starts, not Python/Rust crossings. `_native_event_rust.py:2748` counts successful steps only. One batch crossing can execute many fresh accounts. Explicitly classify construction/control/getter/cleanup; do not treat Numba calls as Rust FFI. |
| `scored_bars` | Actual owner scoring progress: direct-target metric observations/loop (`target.rs:834-854`); event `record_step_native` (`reactive_numeric.rs:2909`); Numba scoring loops in `core/vectorized.py:67`, `core/engine.py:740/:959`, and other routed kernels. | `native_wfo_public.py:239` sums requested binding spans, not owner progress. Reactive `bars_processed` is session-relative actual steps but still needs scoring-window attribution. Direct-target bar zero is a frozen snapshot and post-liquidation rows still feed metrics; Numba loops also pad liquidated tails. Declare inclusion rules; neither output length nor requested span proves executed scoring bars on failures/cancellation. |

## Producer Coverage Still Missing

1. A versioned nonfinancial physical-work receipt/join, rather than fabricated
   financial-window evidence: run/task/generation, actual route/runtime,
   request/template/window/retention identity, attempted crossing and terminal
   outcome. Existing logical tasks alone cannot certify legacy physical work.
2. Same-pass batch-to-task association at `native_wfo_public.py:score_batch`:
   candidate/fold/scenario IDs, aliases/cache hits and all row statuses must
   survive metric adaptation errors. Canceled queued rows are not starts;
   worker failure rows currently carry empty counters, not proven zero work.
3. Actual bridges for single prepared Rust/Numba, portfolio's two Numba kernels,
   endpoint fallback, observer/counterfactual, deployment and requested score/
   audit replays. Selected audit is a separate execution, not a scalar alias.
   Execution/event/intrabar/package routes retain their own owners; compatibility
   and proxy routes need explicit applicability, not inferred measured zeros.
4. Route-qualified submitted-command/fill/scored-bar exports, including failure
   snapshots before reset/close and same-session baselines for continuous owners.
   Hot prepared columns lack original fills/commands/progress; full rows expose
   fills but not all missing authorities. Numba kernels need owner counters.
5. A disjoint reducer join: strategy dispatch once, batch FFI once, accounts per
   actual started row, callbacks by actual delegate. Shared batch crossings must
   not be copied to every account. Missing producers remain UNAVAILABLE/null;
   NOT_APPLICABLE requires an explicit route contract. Whole-study roster,
   cancellation/reset custody and current performance/resource gates remain open.

## Smallest Follow-Up Without Optimizer Reruns

- First bounded patch: additive legacy capture helper plus `endpoint.py`,
  `backends/native_wfo_public.py`, `backends/native_prepared_evaluation.py` and
  a narrowly versioned extension/adapter beside `optimization/work_lineage.py`.
  Reuse existing generation IDs and pure six-counter reduction; do not weaken
  financial joins or change public defaults, economics, hot scalar ABI or RNG.
  Bind physical intent before dispatch; extract only available same-pass owner
  evidence before adaptation/release. Explicitly leave uncovered routes/fields
  unavailable. This is partial legacy wiring, not six-counter completion.
- Cold source/double tests in a focused new legacy-capture test file, extending
  `tests/q12116/test_wfo_lineage_wiring.py` only for shared joins: batch success,
  second-row failure, queued cancellation, adaptation-after-execution failure,
  cache/alias, shared generation/batch crossing, disabled parity and release.
  Cover scalar/non-scalar/meta/Mode5 fallback dispatch with exact method bodies;
  inspect existing phase73/74/66 and portfolio fixtures, without running studies.
- Separate owner patches then target `native_vectorized.py`/`native_portfolio.py`
  and their Numba kernels, followed by event/reactive/intrabar/package owners.
  Missing native exports require separately admitted Rust/source tests, not a
  Python estimate. Focus tests on no-op/rejected/nonzero/partial fills,
  liquidation/tail/bar-zero semantics and interruption custody per route.

Hard blocker to complete legacy totals: required per-route original counters
and exports are absent or unqualified; source-only wiring cannot supply
missing original work. No blocker to the bounded review or cold first patch.
No optimizer rerun is needed for that patch's source qualification; installed
owner/parity and later matched-work gates require separate execution admission.
