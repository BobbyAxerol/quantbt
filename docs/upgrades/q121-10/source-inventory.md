# Q121-10 Source Inventory

**Historical admission snapshot:** the status and missing-policy descriptions
below describe source inspection before owner contract approval. They are not
the current implementation/support status. The terminal disposition lives in
the [phase report](phase-report.md); historical findings/receipts are retained.

2026-11-06 Asia/Saigon. Branch: `feat/v1.2.1-economics-apf`.
**AUTHOR-ONLY / SOURCE_INSPECTION_ONLY / TESTS_NOT_RUN / NO_CAPABILITY_PROMOTED.**
MAIN's [contract freeze](contract-freeze.md) remains pending owner answers.
This inventory neither approves its recommendations nor defines scientific
semantics. Runtime work is blocked on that freeze. Existing below means visible
in inspected source, not installed-artifact, venue, or public-policy certification.

Read: repository [AGENTS.md](../../../AGENTS.md),
[plan Q121-10, line 41697 onward](../../../upgrade/implement.md#q121-10),
[guide Chapter 13](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-13)
and [Q121-10.A-I](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-10).
Only this sidecar was authored; the dirty plan hunk, freeze and registry were
left untouched. No imports, builds, tests, network calls or commits were run.
Source links below are relative to this file.

## Exact Public Financial-Order Route

1. [QuantBTEndpoint.event_driven](../../../src/quantbt/endpoint.py) selects the
   opt-in financial branch only with `accounting_backend="native_currency_v1"`
   and `backend="rust"`. `input_mode` is `orders` or `strategy`; profiles map
   `research -> compact`, `optimize -> score`, `audit -> audit`. Factory account
   or bar overrides are rejected on this branch.
2. The same file's `simulate(financial_request=..., strategy=...)` dispatches to
   [run_native_financial_orders](../../../src/quantbt/backends/financial_order_adapter.py).
   Mixed bar/order-tape inputs are rejected. The request must be a
   [FinancialReplayRequest](../../../src/quantbt/core/financial_replay.py) with
   an [OrderExecutionBundle](../../../src/quantbt/core/order_execution.py), and
   request retention must match the endpoint profile.
3. Static `orders` mode calls `run_financial_replay(request)`, then
   `_quantbt_native.run_financial_account_v1(request)`. Its
   [Rust binding](../../../rust/native_event/src/financial_replay.rs) calls
   `lower_request`; [order_request::merge](../../../rust/native_event/src/order_request/mod.rs)
   lowers typed inputs into `CarryActionV1::Order(OrderActionV1)` in the existing
   carry bundle. The batch then uses `run_financial_carry_v1`.
4. Strategy mode requires `strategy.on_order_event(context)`. The adapter creates
   `NativeFeedbackSessionCore.from_financial_request`, loops through
   `advance_orders -> callback -> submit_orders`, obtains `financial_result`
   and closes the owner. These methods are in
   [feedback_session.rs](../../../rust/native_event/src/feedback_session.rs);
   [FinancialFeedbackOwner](../../../rust/native_event/src/feedback_financial.rs)
   delegates to the same `CarrySessionV1`.
5. [CarrySessionV1](../../../rust/crates/quantbt-engine/src/account/carry/runtime.rs)
   owns the causal clock and financial account.
   [Order dispatch](../../../rust/crates/quantbt-engine/src/account/carry/orders/dispatch.rs)
   routes admission, matching and feedback;
   [financial staging](../../../rust/crates/quantbt-engine/src/account/carry/orders/financial.rs)
   uses `FinancialAccountV1` previews/commit, not policy-owned cash or fills.
6. Both public modes return through
   [adapt_native_financial_result](../../../src/quantbt/backends/financial_replay_adapter.py).
   The order adapter explicitly emits `matching_certified=False`, a modeled
   candidate matching status and `empirical_model_calibration="NOT_CERTIFIED"`.
   `fill_replay(accounting_backend="native_currency_v1")` explicitly rejects an
   `order_bundle`; it is not this order-matching route.

## Existing Reusable Pieces

These are integration surfaces, not approved Q121-10 policies. Rust visibility
matters: session internals marked `pub(super)` are not standalone public APIs.

| Source | Verified APIs And Ownership |
|---|---|
| [lifecycle_v1](../../../rust/crates/quantbt-engine/src/orders/lifecycle_v1/README.md), [state](../../../rust/crates/quantbt-engine/src/orders/lifecycle_v1/state.rs), [types](../../../rust/crates/quantbt-engine/src/orders/lifecycle_v1/types.rs) | Passive `SingleOrderV1`: `new`, `request`, `resolve`, `apply_report`, `expire`, `expire_with_ordinal`, `quantities`, pending/revision/history getters. Separate identities, incremental/cumulative reports, authorized corrections and priority effects. No account or parent-task budget. |
| [execution_v1 types](../../../rust/crates/quantbt-engine/src/orders/execution_v1/types.rs) | `OrderPlaceV1`, `OrderCommandV1`, `OrderDemandV1`, `OrderActionV1`; place/cancel/amend, market/limit, GTC/IOC/FOK/GTD, post-only/reduce-only. `task_id` is carried as identity; these descriptors contain no parent-policy graph. |
| [callback control](../../../rust/crates/quantbt-engine/src/account/carry/orders/control.rs), [scheduling](../../../rust/crates/quantbt-engine/src/account/carry/orders/scheduling.rs) | Public `enable_order_callbacks`, `advance_to_order_decision`, `submit_order_commands`, `fail_order_callback`, `order_decision_view`. Internal command staging applies declared latencies through the existing causal clock. |
| [financial callback context](../../../src/quantbt/backends/financial_order_adapter.py), [decision binding](../../../rust/native_event/src/order_output/decision.rs) | `FinancialOrderContext.submit`, `known_balance_count`, `known_position_count`; immutable observation arrays include received reports, account-operation references and received liquidity. Commands are staged until successful callback return. No account mutation API. |
| [received projection](../../../rust/crates/quantbt-engine/src/orders/received_v1.rs) | `ReceivedProjectionV1::new/deliver` folds committed financial effects with receipt cutoffs and retry identity. It does not recompute financial economics. |
| [liquidity book](../../../rust/crates/quantbt-engine/src/orders/liquidity_v1/book.rs), [types](../../../rust/crates/quantbt-engine/src/orders/liquidity_v1/types.rs) | `LiquidityStateV1::snapshots_at`, `symbol_view`, `levels_for`; depth ranking, validity, age and configured depth limits. `levels_for` selects executable opposite-side depth using order side, not a generic same/opposite-side BBO policy. |
| [queue](../../../rust/crates/quantbt-engine/src/orders/liquidity_v1/queue.rs), [transaction](../../../rust/crates/quantbt-engine/src/orders/liquidity_v1/transaction.rs) | `QueueStateV1::rest/cancel/amend/invalidate/reset_symbol/orders`; `preview_consumption`, `commit_consumption`, `commit_liquidity_and_queue_v1`. Queue and consumption plans are model state, not a cash book or client observation surface. |
| [exact quantities](../../../rust/crates/quantbt-domain/src/quantity_contract.rs), [order budgets](../../../rust/crates/quantbt-engine/src/orders/budget_v1.rs) | `ExactDecimalV1`, `DecimalQuantumV1`; `OrderFillMathV1::amounts/affordable_lots/exact_lot_multiple/split_fee_debit_bounds/split_quote_principal_debit_bound`; `OrderQuoteBudgetV1::remaining/consumed_by/commit`. Exact per-order money and reservation arithmetic, not a cross-child target allocator. |
| [effective rules](../../../rust/crates/quantbt-engine/src/orders/execution_v1/effective_rules.rs), [admission](../../../rust/crates/quantbt-engine/src/account/carry/orders/admission.rs) | Effective fee/definition selection and committed fee volume; native admission checks grid/bands, size, funds/risk, post-only and reduce-only. Internal `order_command_arrival` preserves the old accepted order on rejected amendment. |
| [financial owner](../../../rust/crates/quantbt-engine/src/account/native_currency/transaction.rs), [order financial staging](../../../rust/crates/quantbt-engine/src/account/carry/orders/financial.rs), [depth fills](../../../rust/crates/quantbt-engine/src/account/carry/orders/depth_fills.rs) | Financial preview/commit, reservations, real per-level fills/fees and carry-basis updates remain with existing authorities. Internal `fill_depth_order` stages multiple actual prices in one journal, not an average-price substitute. |
| [order output](../../../rust/crates/quantbt-engine/src/orders/execution_v1/output.rs) | `OrderExecutionStateV1::output`, `OrderFinalObservationV1`, `OrderExecutionOutputV1`: final quantities, pending actions, reservations, commands and optional detailed reports/liquidity. No Q121-10 parent completion or algorithm actor-view schema is present here. |

## Policy Map: Existing Versus Not Yet Implemented

| Policy | Existing Source Pieces | Not Yet Implemented On The Financial-Order Route |
|---|---|---|
| BBO | Ranked/masked received depth; exact price grids; limit commands and arrival admission. | General level-k reference descriptor/resolver; decision-fixed versus arrival-resolved versus refresh policy; policy-specific missing/stale-reference outcomes. A resolved limit is not chasing. |
| Bracket/OCO | Legacy [BracketOrderSpec/build_bracket_order_plan](../../../src/quantbt/core/structured_orders.py), [intent-to-command conversion](../../../src/quantbt/core/orders.py), Rust [FullSession activation/OCO handling](../../../rust/crates/quantbt-engine/src/session.rs), [LifecycleIndexes](../../../rust/crates/quantbt-engine/src/orders/indexes.rs). Financial route has actual reports and reduce-only orders. | Financial parent/protection graph, eligible-fill resizing, split-TP allocation, sibling cancellation orchestration and native attached-profile mapping. No stop/trigger style or parent/OCO fields in `OrderPlaceV1`. |
| Trailing | Separate Rust [intrabar kernel](../../../rust/crates/quantbt-execution/src/intrabar.rs) has `initial_bracket`, `update_trailing`, stop/TP resolution and level modes. Legacy `FullSession` handles fixed stop-market/stop-limit orders. | Financial-route activation/extreme/distance/trigger-source state machine and triggered-child execution. Existing intrabar trailing is a specialized OHLC contract, not an event-causal parent algorithm. |
| Chase | Place/amend/cancel, accepted revisions, pending-action checks, latency, effective grid rules and queue priority changes. | Native chase loop, reference/offset/cadence, attempt/distance/deadline controls and explicit remainder policy. No algorithm timer/wake command is exposed by `FinancialOrderContext`. |
| Iceberg/Slicing/TWAP | Scheduled commands, explicit decision times, shared liquidity, individual reservations, exact per-order budgets and received execution deltas. | Parent demand conservation across children, visible-child limits, refill/restoration, cancel-pending/late-fill reconciliation, seeded child sizing and horizon policy. No hidden-reserve implementation was found in the inspected execution sources. |

Legacy route boundary: `QuantBTEndpoint.native_event_bracket_orders` reaches
`_run_structured_orders` in [endpoint.py](../../../src/quantbt/endpoint.py), which
builds legacy lifecycle commands and `BacktestEngineV2(event_engine_version="v2")`.
Rust [StrategyKind::FixedBracket](../../../rust/crates/quantbt-strategy-ir/src/lib.rs)
also emits legacy parent/TP/stop commands. Neither path is the opt-in financial
route above; neither establishes Q121-10 native-venue behavior.

## Concrete Integration Hazards

- **Two execution contracts:** legacy `FullSession` uses its own floating-point
  position/equity path and immediate sibling cancellation on a fill. Its parent
  activation toggles child eligibility, not filled-quantity resizing. Copying that
  behavior into `CarrySessionV1` would silently select unapproved semantics.
- **Missing policy ingress:** financial Python/Rust command schemas expose only
  place/amend/cancel and market/limit. A legacy stop, OCO tag or intrabar trailing
  value cannot currently be passed as a financial parent-policy descriptor.
- **Wake coverage:** order/account feedback schedules client decisions in
  `dispatch.rs`; liquidity feedback only applies received depth in `liquidity.rs`.
  Market receipt alone does not schedule a policy callback. Existing explicit
  `decision_times` are input-time events, not a callback timer API.
- **Actor leakage:** `levels_for` reads exchange matching state with consumption
  overlay. Client depth comes from the separate received projection and
  `known_liquidity_*` arrays. Masks and source age must survive selection;
  unavailable retained levels cannot become eligible by indexing the raw rows.
- **Task identity is not conservation:** each placed order creates its own
  lifecycle and optional quote budget in `execution_v1/submission.rs`. Giving
  children the same `task_id` does not share their targets or prevent reuse.
  Quote lifecycle counts are not necessarily lots; `actual_fill_lots` is separate.
- **Cancel/amend races:** a pending cancel releases no working demand. Amend
  quantities are new totals, not leaves; one action can already be pending.
  Rejected amendments retain prior terms/reserves. Repricing must follow actual
  acceptance and queue reset behavior, not optimistic local updates.
- **Feedback identity:** callbacks see received deltas and masked quantities,
  not necessarily a complete execution prefix. Late/duplicate/corrected reports
  cannot be accumulated as fresh child fills or reconstructed from audit state.
- **Financial atomicity:** lifecycle, queue, fee volume, reservations, basis and
  report/clock capacity are staged by the current owner. Policy-local account
  updates or blanket rollback after a committed fill would bypass that protocol.
- **Bounds and termination:** profiles cap orders, histories, callback commands
  and generated clock events; depth fills also enforce a bounded financial
  operation packet. Reprice/child churn consumes those bounds. Callback failure
  poisons the financial session; legacy tentative-bar retry is not available.
- **Horizon/result mismatch:** the financial owner stops at the request horizon;
  that is not an automatic parent cancel or completion rule. Final observations
  retain working quantities and pending actions. Detailed reports are retention-
  dependent, and the result adapter marks performance unavailable without a
  canonical account-return panel. Neither financial `COMPLETE` nor terminal
  children establish parent completion or supply missing algorithm view data.

All policy semantics, implementation choices, executable examples and numerical
expectations remain for MAIN after explicit owner freeze. This sidecar is not a
test receipt, support declaration, venue mapping or phase-exit certificate.
