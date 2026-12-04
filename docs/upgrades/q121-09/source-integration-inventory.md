# Q121-09 Source And Integration Inventory

Status: read-only preflight after08 local gate `7e5c38d`. These are inspected
implementation boundaries, not newly executed09 tests or model certification.
Main reviewed the critical financial/depth snippets after the read-only delegate.

## Reuse Targets

| Existing Owner | Actual Source Behavior | Q121-09 Integration Requirement |
|---|---|---|
| [ExecutionModelV1/CostModelV1/LiquidityLedgerV1](../../../rust/crates/quantbt-engine/src/execution_model.rs) | Rust bar model separates touch, cost preview and consumed capacity; per-symbol/bar shared ledger, unlimited legacy baseline | Preserve explicit legacy baseline; new finite/depth model identity cannot be inferred from OHLCV |
| [CarrySession order matching](../../../rust/crates/quantbt-engine/src/account/carry/orders/matching.rs) | Current opportunity and remaining lots shared by orders for one symbol/side | Extend the existing session owner with multi-level accessibility/overlay, not a second matching/account simulator |
| [Input identity/dedup](../../../rust/crates/quantbt-engine/src/account/carry/runtime.rs) | Exact08 opportunity facts bind ID/content/clocks; repeated facts are no-op | Preserve this invariant; a new snapshot ID is not itself evidence of replenishment |
| [Financial fill preview](../../../rust/crates/quantbt-engine/src/account/carry/orders/fills.rs) | FOK whole-demand check; risk, money, report and fee-volume preflight before financial commit/depletion | Multi-depth FOK must preview the whole declared packet and restore all resources on failure |
| [Order financial packet](../../../rust/crates/quantbt-engine/src/account/carry/orders/financial.rs) | Explicitly rejects multiple position fills for one account/instrument until per-operation basis observation is qualified | Qualify sequential basis observation, per-fill rounding/fees, risk and reserves without weakening that guard blindly |
| [Scheduling](../../../rust/crates/quantbt-engine/src/account/carry/orders/scheduling.rs) and lifecycle | Existing submit/cancel/amend/feedback latency and priority transitions | Reuse actor clock; freeze modeled queue/cancel allocation separately, do not infer actual venue queue |
| [Execution runner](../../../rust/crates/quantbt-execution/src/lib.rs) and [checkpoint](../../../rust/crates/quantbt-engine/src/session/transaction.rs) | Immutable market template plus session-local state/reset/rollback | Include book/overlay/queue/sequence/RNG cursors in declared lifetime/reset/fingerprint; no cross-candidate depletion |
| [Received financial context](../../../src/quantbt/backends/financial_order_adapter.py) and causal clock | Client order/account views use received facts | Any additive book view must obey availability/receipt, not expose final bar fields or future snapshots |
| [Legacy Python depth preflight](../../../src/quantbt/core/execution_depth.py) | Lightweight OHLCV helper; `_available_qty` computes a per-order cap; `l2_replay` explicitly raises `NotImplementedError` | Its single-order assertions are not shared-budget or observed-book evidence; preserve versioned behavior or add explicit migration, never silently call it L2 |

The public `CostModelV1::new` rejects nonfinite/out-of-range participation. Future
direct construction/internal-ledger guards should be tested too; reading a
low-level branch alone does not establish a public vulnerability or a PASS.

## Source Assertions Versus Receipts

Existing08 Rust/public tests cover exact opportunity retries, one-price FOK
noncommit, staged callbacks and received-fact mutations. The actual08 report
supplies their scoped execution evidence; the09 delegate did not run them.
They do not establish snapshot/delta reconciliation, multi-depth execution,
passive queue or observed archive completeness. New09 tests remain NOT_RUN.

## Proposed Architecture, Not Activated Semantics

Retain immutable input/spec/calibration identity and scenario-local mutable
liquidity state under the existing execution owner. Focused new modules can own
book reconstruction, shared consumed overlay, modeled priority, model provenance
and cost attribution, but cannot own an alternative financial ledger. Existing
native preview/journal remains authoritative for actual money and native fees.

Typed requests must declare fidelity, quantity/price units, event/known/received
clocks, reset/gap rules, eligibility, data/spec/calibration revisions and actor
view. Unknown or unsupported combinations fail closed. Do not repack/download a
book per trial or share mutable queue/account state across scenarios.

Exact replenishment equations, queue cancellation allocation, path/participation
and additional-impact assumptions remain owner-pending. No future book/bar data
may select those rules retrospectively. A received generic callback stays Python;
static native execution remains batchable. No new Python/Rust bridge is justified
solely by introducing another model.

## Required Next Steps

1. Freeze owner modeling choices before dependent expected-value traces.
2. Pin the actual observed mini-pack if supplied; otherwise keep observed and
   calibrated evidence axes visibly unqualified, not synthetic PASS.
3. Register tiny independent quantity/cost/FOK/gap/duplicate/causal oracles, then
   implement on the shared owners with exact same-account reconciliation.
4. Only then run bounded public size/fidelity controls, affected regression and
   terminal host cleanup under the existing one-owner/resource contract.

No09 implementation/financial tests, native build, acquisition, private alpha,
service stop or remote action occurred in this inventory lane.
