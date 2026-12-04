# Pre-Release Execution And Trade-Metric Audit

18 November 2026 UTC. **COLD_AUDIT_COMPLETE / EXECUTION_AND_REPORT_MIGRATION_OPEN**.
[Admission](PRE_RELEASE_EXECUTION_METRICS_AUDIT_ADMISSION.md),
[machine evidence](pre_release_execution_metrics_audit.json),
[unified plan](../../../upgrade/implement.md#q121-16-7).
Source baseline `ee857de`; no production Python/Rust, account, objective,
sampler, model, fill convention or default report changed in this audit.

## Main Conclusions

1. The owner's concerns are valid acceptance questions. Source inspection
   identifies concrete activation/OCO/attribution discrepancies requiring tiny
   original-route reproducers. It does not prove every native-event fill wrong.
2. Four pure-resolver counterexamples expose named OHLC/OLHC decisions that
   disagree with opening-event precedence for a carried executable bracket.
   Two one-sided controls agree. These are actual helper calls, not native
   accounts or Python/Numba/Rust end-to-end parity certificates.
3. Reporting V1 already calculates closed-trade/action win rate correctly from
   complete accepted net outcomes. The missing integration is an authoritative
   native closed-outcome producer plus default report wiring and migration.
   An empty `result.trades` tuple is not proof of zero completed trades.
4. Generic modeled order behavior remains distinct from an effective-dated
   OKX product/account profile. No exchange-conformance claim is promoted.
5. Q121-16.7 and16.8 remain open. These new findings are explicit pre-release
   work, not a reason to discard completed optimizers or research evidence.

## What Was Actually Tested

| Scope | Current evidence | Does not certify |
| --- | --- | --- |
| Completed-observation reporting |45 tests PASS: six new counterexamples and39 focused ledger/oracle regression nodes | New native trade/campaign construction or fill correctness |
| Pure intrabar resolver | Six literal calls; four named-path counterexamples and two agreeing controls retained | Native/Numba execution, account accounting or observed market ordering |
| Architecture | Current module gate PASS | Financial semantics or performance |
| Native import | Blocked; both import censuses have zero attempted/loaded native modules | Exact-wheel/installed consumers |
| Financial work |0 accounts/native calls/proposals/fits/builds | Any new economic edge or WFO robustness claim |

No failures/errors/skips occurred in the45-node reporting qualification.
The diagnostic command's successful exit means the counterexamples were
captured completely; **it is not a PASS for the disputed execution behavior**.
Two read-only delegated reviews inspected source/tests without running them;
their named native witnesses are NOT_RUN by this audit.

### Concrete Win-Rate Counterexample

One accepted long position episode enters at100 and closes at99, with account
marks100,101,102,99 and no costs. The same completed result yields:

| Population | Result |
| --- | ---: |
| Positive account periods / all recorded periods |2/4 =50% |
| Positive nonzero periods / nonzero periods |2/3 =66.67% |
| Profitable closed episodes / completed episodes |0/1 =0% |
| Closed realized net PnL | -1 USDT |

The zero opening-baseline return is explicitly in the all-period population.
These are different valid questions, not interchangeable definitions.
The new tests also show gross profit1 minus fees2 is a net loser; funding
cost-1 is a credit, not an extra charge; an open episode with realized+5 and
unrealized-10 is not a completed winner. A later accepted net closure-5 counts
once. Missing/truncated coverage or a ledger ending before the report horizon
makes closed metrics UNAVAILABLE, not0% or100%.

The requested trade win rate should therefore be:
`profitable completed net outcomes / all completed net outcomes`, including
breakevens in the denominator and excluding still-open outcomes. One order may
have several fills or only reduce an existing episode; an order count is not
automatically this denominator. Multi-leg actions require their recorded member
roster and closure obligations, not classification of each hedge leg alone.

## Execution Findings And Evidence Levels

### EXM-01: Named Paths And Opening Gaps

Actual original `_resolve_intrabar_exit()` outputs:

| Carried position / policy | Bar O/H/L | SL / TP | Actual | Expected under opening-first named path |
| --- | --- | --- | --- | --- |
| Long / OLHC |112/113/94 |95/108 |SL95 |TP108 |
| Short / OHLC |88/106/87 |105/92 |SL105 |TP92 |
| Long / OHLC |90/110/89 |95/108 |TP108 |SL90 |
| Short / OLHC |110/111/90 |105/92 |TP92 |SL110 |

TP expectations here use the declared conservative limit-price gap policy,
not an assumed favorable open fill. Stop expectations use worse-open pricing.
The expected chronology is a stated interpretation of an executable bracket
already carried into the bar: the path starts at O before visiting H or L.
It is not evidence about which ticks an exchange observed. All four actual
decisions carry `ambiguous=True`; raw inputs/outputs are retained.

The resolver computes whole-bar touches and chooses policy before using gap
flags for the chosen price. Source locations:
[`intrabar_reference.py:795`](../../../src/quantbt/core/intrabar_reference.py#L795),
[`intrabar_kernel.py:1590`](../../../src/quantbt/core/intrabar_kernel.py#L1590),
[`intrabar.rs:1386`](../../../rust/crates/quantbt-execution/src/intrabar.rs#L1386).
The same selection structure is present in all three; only the Python helper
was executed here. Existing conservative/stop-first defaults intentionally
resolve unknown dual touches loss-first and were **not** changed or newly
declared erroneous. Named-path contract adjudication and end-to-end controls
remain OPEN; any repair must be explicit about compatibility/versioning.

### EXM-02: Parent, Protection And OCO

| Source-confirmed discrepancy/risk | Relevant source | Still required |
| --- | --- | --- |
| Python scans commands once; a child before its filling parent can miss same-bar matching. Rust appends newly activated children to the matching queue. | `core/event.py:881`, `backends/native_event.py:1365`, `quantbt-engine/src/session.rs:2326` | Child-before-parent and already-active-peer original-route controls; assert exact priority, fills and costs. Financial divergence NOT_REPRODUCED here. |
| Static Python cancels active OCO siblings only; reactive/Rust include waiting-parent siblings. | `core/event.py:1014`, `backends/native_event.py:1498`, `quantbt-engine/src/session.rs:2354` | Active sibling fills, waiting sibling's parent fills later; assert cancellation/no resurrection across routes. NOT_REPRODUCED here. |
| Late child submission starts waiting without consulting a completed parent; activation is tied to a later parent fill. | `backends/native_event.py:1337`, `quantbt-engine/src/session.rs:1971` | Register supported late-attach activation or explicit rejection; do not silently invent semantics. |
| Stop-limit no-fill ambiguity can be overwritten/lost before eventual fill reporting. | `core/event.py:901`, `quantbt-engine/src/session.rs:2990/3138` | Ambiguous-arm then fill/terminal-unfilled trace; preserve original ambiguity as promised by the execution-clock document. |
| Generic intrabar children can be evaluated against the whole bar following an intrabar parent fill. OCO priority follows matching order, not universally stop-first. | `core/event.py:536/881` | Separate next-open entry from intrabar entry, and pre-entry extrema from eligible protection. No claim of inferred tick chronology. |

Generic V2 effective-bar-close and explicit V3 next-open are deliberately
different contracts. Specialized `intrabar_bracket` is another bounded model.
See [execution clock](../../contracts/v1_1_execution_clock.md) and
[fast intrabar](../../fast_intrabar.md). The public factory audited is
`QuantBTEndpoint.event_driven()`; the user's `native_event_drivent` refers to
this native-event family, not a newly introduced endpoint.

Existing witnesses include `test_phase51a_v3_next_open.py`,
`test_phase30b_native_event_lifecycle_kernel.py`,
`test_reactive_lifecycle_parity.py`, `test_phase69_rust_intrabar_authority.py`
and `test_phase31h_intrabar_session_reference.py`. Their inspected controls do
not establish all the missing combinations above; no blanket reuse PASS.

### EXM-03: Official OKX Comparison

Official API documentation was consulted on18 November2026:
[place order](https://www.okx.com/docs-v5/en/#order-book-trading-trade-post-place-order),
[place algo order](https://www.okx.com/docs-v5/en/#order-book-trading-algo-trading-post-place-algo-order).
Attached TP/SL creation is described after complete parent fill. Standalone
`conditional` and `oco` are distinct: sending both TP and SL to a net
`conditional` request does not create a generic bracket; only SL applies.
Trigger source (`last/index/mark`) and trigger versus execution price are
separate. A triggered limit is not a guaranteed fill. Position side and
reduce-only eligibility depend on the product/account mode.

Our inference: a generic same-bar/OCO rule cannot alone certify this mapping.
Keep the [effective-dated venue profile](../q121-10/oco_bracket_profiles.md)
NOT_CLAIMED until exact product, mode, revision, accepted payload and event
evidence are qualified. OHLC-only tests certify a declared model, not historical
venue matching, passive queue or acknowledgment latency. No credentials,
trading API calls or market-data downloads occurred.

## Metric Producer And Main-Report Gaps

| Finding | Exact source / impact |
| --- | --- |
| Default report does not consume executed outcomes. | `metrics/performance.py:603` forwards equity/returns/positions/capital, not fills/trades/cost allocation. Merely populating `result.trades` would not fix default metrics. |
| State hit rate is not per-trade or per-symbol realized PnL. | `metrics/performance.py:562` masks whole-account positive returns by current symbol side. Closing-flat periods are excluded by that mask. |
| Position transitions are not closed counts. | `metrics/performance.py:578` includes an initial row per symbol; existing flat two-symbol fixture expects2. Formatter already labels these as State Hit Rate/Position State Count/Period Profit Factor. Do not claim the displayed labels still say certified closed trades. |
| Native event results generally have no completed trade population. | `core/results.py:32`, `backends/native_event.py:3674/5456`, `_native_event_rust.py:759` default or construct empty trades; retained fills/commands alone do not provide complete campaign outcomes. |
| Rust object adaptation drops attribution present in its fill table. | `_native_event_rust.py:663/678`: table has campaign/cycle/level metadata, adjacent `Fill.metadata` does not. Python reactive projection preserves these fields at `native_event.py:5623`. Source discrepancy, not a newly executed native control. |
| Legacy OOS slicing cannot be used as an outcome filter. | `core/scopes.py:56` slices account paths while retaining outcome collections. A new closed-trade report needs explicit close-in-scope versus in-scope attribution. |
| Daily sampling has two legacy conventions. | `core/results.py:65` forward-fills daily equity; array report samples observed dates. Keep this visible; it is not an automatic change to the Sharpe objective. |

Reuse `RecordedOutcome`, `LedgerObservations`, `reduce_ledger()` and the
existing report formatter. Reuse canonical accounting audit for reconciliation,
not as an invented campaign matcher. It tracks average-cost realized gross
PnL and cumulative account costs, but does not by itself allocate all costs to
completed episode/action identities. Native V2's fill-count trade convention
is also distinct and must not be silently changed.

## Next Implementation And Release Gates

1. Register the minimal activation/OCO/gap/ambiguity contract, literal expected
   fill sequences and an exact original-route matrix. Reproduce before patch;
   conserve valid old controls and never compare mismatched execution profiles.
2. Define a versioned executed-outcome producer at the shared account boundary.
   Require actual quantities, reductions/reversal splitting, recorded cost
   allocation, open residuals, terminal obligations and scope/horizon identity.
   Campaign tags alone do not certify action closure or net PnL.
3. Integrate namespaced closed-trade/action metrics into default reporting and
   `show_metrics()` with explicit migration. Preserve labeled state/period
   compatibility keys and all existing objective/scoring/Ridge contracts.
   Missing evidence stays N/A; no hidden account replay or score-path audit.
4. Run affected source/oracle/negative tests, then prospectively admitted
   Python/Numba/Rust controls and exact artifacts/installed consumers as needed.
   Fixes that alter financial source invalidate affected earlier proofs.
5. Continue original16.7actual-work/mature-meta/performance/Carry/lifetime gates;
   finish16.8source/310-record/96-WP/artifact/docs/privacy/handoff. Present the
   combined outcome and all remaining debt to the owner before CI/release.

## Resources And Custody

Cold command runtime10.554685s; maximum sampled command-tree RSS182,087,680B.
This is not a performance benchmark. New source tests and reports are retained;
only exact inactive lane scratch is eligible for cleanup. The machine index
records host ownership, full protected readback, resource deltas and receipt
hashes. One cleanup attempt stopped before deletion because the sandbox could
not expose host PIDs. Its failure is retained with unknown actual elapsed time
and a conservative90s debit; the unchanged cleanup ran with host visibility,
not a test/account retry. Host168PIDs/81,713protected paths/1,045,226,990B full
readback PASS; no scratch files were deleted, empty scratch directories were
removed, observed free-byte delta+24,576B. A publication preflight also stopped
before writing its index because it checked the index's self-link too early.
Its original source/failure are retained; the successor permits only that exact
pending index and verifies all links after exclusive publication. No test or
account was replayed. Existing exact wheels, research accounts, failed receipts, private
alphas/data, environments, caches and unrelated services are preserved.
No optimizer rerun, production patch, native rebuild, push, CI or release.
