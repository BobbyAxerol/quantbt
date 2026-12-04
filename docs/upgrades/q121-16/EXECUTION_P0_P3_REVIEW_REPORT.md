# Execution P0--P3 Review And Proposed Closure

18 November 2026 UTC. Baseline `8f2ea68`. Status:
**CONFIRMED_NEXT_OPEN_COUNTEREXAMPLES / CORRECTION_PLAN_PROPOSED_NOT_IMPLEMENTED**.
This is an amendment to existing Q121-16.7 EXM acceptance, not a new release,
new account engine or an increase to the historical 310 records/96 work packages.

## Findings

| Finding | Evidence And Scope | Disposition |
|---|---|---|
| P0 next-open risk/order priority is inconsistent | Generic static and reactive Python mark to close, inspect whole-bar adverse extrema and may liquidate before matching an otherwise executable opening exit. Eight of twenty V3 public controls disagree with independent opening arithmetic. | Confirmed economic defect for a chronological next-open claim; fix first under a versioned contract, not a performance patch. |
| Current V2 is not the same contract | Four V2 controls agree with its frozen close-first liquidation convention. The written common clock also currently applies that ordering to V3. | Preserve historical V2 and disclose V3 compatibility; do not silently change old evidence/defaults. Written convention does not make V3 chronological. |
| Genuine opening margin failure must remain | Four V3 controls have positive opening equity below maintenance; four have negative opening equity. All still liquidate in current results. | Required negative controls for the fix; agreement on terminal liquidation alone does not certify its event time. |
| Specialized intrabar is not the generic loop | Reference already marks to open and checks opening maintenance before pending exits, then processes protection/range and close valuation. Rust specialized source has corresponding phases. | No claim that every endpoint has the reproduced generic defect; specialized protection/liquidation interactions still need their own matrix. |
| Multi-TP exists in another execution family | `AlgorithmBracket`/`ProfitTarget` support up to 64 targets, source last/mark/index, activation and fill/trigger OCO. Generic `OrderCommand` already has parent/activation/OCO; specialized `IntrabarIntentTape` has a single TP channel. | Integration/extension gap, not justification to replace the financial owner or duplicate sizing. Proposed names/API remain unimplemented. |
| Protection fidelity has an explicit limitation | Existing generic virtual guards use actual eligible fills minus exited/working commitments. A TP commitment can leave zero free lots for a triggered stop; this is disclosed in Q121-10. | Do not reclassify an acknowledged profile limit as an unreported new bug. Add explicit arbitration/cancel-pending policy and evidence before stronger protection claims. |
| Venue semantics are not generically certified | Current effective-dated attached venue mapping is `NOT_CLAIMED`; public `full_or_cancel` maps to terminal-with-fill, not strict-full. Recorded report ingress cannot currently be combined with all algorithm/package combinations. | Separate profile/eligibility and ingress work; unsupported combinations must reject. No live OMS/reconnect implementation is implied. |

## Actual Public Controls

Twenty V3 plus four V2 invocations; all 24 complete public objects retained
before comparison. Native imports/JIT/optimizer/builds: zero. This is original
Python execution with JIT disabled, not compiled Numba/Rust/installed parity.

Capital 1,000; entry 19 contracts at 100; leverage 2; maintenance 0.005;
one-way fee 0.0004; multiplier 1; funding/slippage zero. Equity after entry:
999.24. Three bars: immutable snapshot, constant-price entry, then exit bar.
The last close stays 100. For long, later low is 40; for short, later high 160.

| V3 Exit-Bar Case | Opening Equity / Maintenance | Opening-First Expected Terminal Equity | Actual Static And Reactive | Count |
|---|---|---:|---|---:|
| Long/short open 100, adverse range only later | 999.24 / 9.50 | 998.48 | Liquidated, 0; exit absent | 4 |
| Long open 80, later low 40 | 619.24 / 7.60 | 618.632 | Liquidated, 0; exit absent | 2 |
| Short open 120, later high 160 | 619.24 / 11.40 | 618.328 | Liquidated, 0; exit absent | 2 |
| Long open 47.6 / short open 151.9 | 3.64 / 4.522; 13.14 / 14.4305 | Liquidation, 0 under current zero-equity convention | Liquidated, 0 | 4 |
| Long open 40 / short open 160 | -140.76 / 3.80; -140.76 / 15.20 | Liquidation, 0 under current convention | Liquidated, 0 | 4 |
| Calm open/range/close 100 | 999.24 / 9.50 | 998.48 | Two fills, flat, 998.48 | 4 |

Thus **8 V3 counterexamples, 12 V3 agreeing terminal controls, 4 V2 agreeing
legacy controls**. Agreement is not proof of all intermediate clocks. Expected
opening equity is `999.24 + signed19*(open-100)`; exit fee is
`19*open*0.0004`. Negative free initial margin alone is not insolvency: the
solvent-gap controls must still allow a valid risk-reducing exit.

Full evidence: `.maturin/q121-16-7/attempt-001/execution-p0-p3-review-01/`;
`diagnostic-result.json`, `public/*/{intent.json,public.pkl.gz,complete.json}`,
native/JIT census, source registration, command logs/receipts and preimages.
Machine handoff: [index](execution_p0_p3_review_result.json). Architecture PASS
is a source gate, not a claim that those eight defects are fixed.

## Source Locations And Reuse

- Generic reactive: `src/quantbt/backends/native_event.py::_process_single_bar`
  (1202), `_margin_required` (1744), `_liquidated_intrabar` (1755).
- Generic static: `src/quantbt/core/event.py::_engine_event_v2` loop (736).
- Rust generic: `rust/crates/quantbt-engine/src/session.rs::step_inner` (2642),
  pre-execution account projection (1590 vicinity). Both actual execution and
  projection/risk cache invalidation must share the corrected phases.
- Specialized: `src/quantbt/core/intrabar_reference.py` (304--428),
  `intrabar_kernel.py` and `rust/crates/quantbt-execution/src/intrabar.rs`.
  Source similarity is not executed cross-backend parity.
- Existing primitives: `core/orders.py`, `core/order_algorithms.py` (131),
  `core/order_execution.py`, `core/package_execution_v2.py`,
  `contracts/numeric.py`, `contracts/profiles.py` and Rust
  `orders/algorithms_v1/protection.rs` (287). Reuse exact units/lot grids,
  quantity budgets, parent facts, canonical accounting and trace ownership.
- Current `full_or_cancel` translation:
  `rust/native_event/src/order_request/algorithms.rs` (60). Preserve its terminal
  partial-fill meaning; add strict-full explicitly if a new profile requires it.
- Current profile limits: [Q121-10](../q121-10/oco_bracket_profiles.md).
  Existing frontier/OCO/late-parent fixes and 622 compiled library units remain
  scoped evidence; they do not fix the newly reproduced clock defect.

## Venue Verification

Official documentation read on 18 November 2026; these are current rules, not
automatic proof of historical profiles. No authenticated calls or trading.

- [Binance user-data streams](https://developers.binance.com/en/docs/products/derivatives-trading-usds-futures/user-data-streams):
  conditional activation, placement into matching and terminal execution are
  distinct. Even a terminal conditional event can represent cancellation,
  not necessarily a fill. Actual executions/cumulative quantities remain the
  accounting authority.
- [Binance USD-M trade API](https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/rest-api/trade):
  conditional orders use the algo-order route; quantity, Close-All, position
  side, reduce-only and trigger-source combinations have explicit restrictions.
  A common generic stop command does not establish compliance with them.
- [OKX place-order contract](https://www.okx.com/docs-v5/en/#order-book-trading-trade-post-place-order):
  net versus long/short eligibility, contract units and attached/split exits
  have distinct validation. Split attached targets must obey venue allocation
  restrictions, so a generic residual runner is not automatically a valid
  attached-order payload. Current API field descriptions and effective-dated
  announcements must be reconciled before any attached-activation certificate.

No inference of observed queue, partial-liquidity fidelity, exchange liquidation
tiers, isolated/hedge inventory or production reconnect from these pages. Replay
reconciliation and live authenticated reconnect are different scopes.

## Recommended Correction Order

1. **P0:** freeze a corrected versioned open/path/settlement/close clock and
   complete execution-policy worksheet; reproduce admission-at-open and child
   chronology edges before fixing shared Python/Numba/Rust predicates.
2. **P1:** reuse/extend typed levels, quantities, triggers and bracket task state;
   add a bounded compiled OHLC multi-TP route only where its intent contract is
   sufficient. No forced Python callback, no second account ledger.
3. **P2:** implement explicit backtest/recorded-event Binance and OKX profiles,
   preserving actual partial/cancel/reject semantics and unsupported guards.
4. **P3:** qualify causal mutation, fills/accounting, retention, backend and WFO
   policy continuity; then affected artifacts/installed consumers in 16.8.

Funding is **interleaved at settlement**, not universally after all intrabar
orders. Same-timestamp priority, entitlement quantity, source/availability,
price reference and rate must be declared. Preserve the previously approved
funding-before-fill tie convention where applicable; open versus close bar
labels must not silently move settlement. Do not use future close to admit an
opening order, or pre-parent extrema to fill newly activated children.

Full proposed work, contract decisions, tests, resources and release gates are
in [the unified plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3).
Implementation, new endpoint/default and venue claims await approval. Old
economics remain historical; no optimizer is rerun merely to refresh a receipt.

## Verification And Cleanup

All 24 full objects cold-read successfully, with 28 actual fill records; no
account replay. Guarded diagnostic plus architecture cost 7.046062320 seconds,
maximum sampled tree RSS 175,165,440 bytes. These are not whole-task timing or
performance claims. Host cleanup checked 191 PIDs and 87,347 protected files
(1,094,803,085 bytes read); only empty owned scratch directories were removed,
zero files/links. Scratch is zero; observed free delta +8,192 bytes is not net
task saving. No source, environment, cache, artifact or evidence was deleted.

Two publication prelaunch attempts were made before host cleanup finished;
the exclusive-owner guard rejected both before any work. Their exceptions,
0.159189591 seconds combined cost and the cold-only continuation are retained
in `publication/prelaunch-custody-failures.json`. Neither financial accounts nor
production were retried. Scoped Markdown links/anchors and JSON validation PASS.
Final protected delta/custody receipts include all retained lane files; the
known eight financial counterexamples remain unresolved pending P0 approval.
