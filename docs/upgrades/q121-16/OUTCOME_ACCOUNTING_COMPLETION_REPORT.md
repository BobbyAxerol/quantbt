# Outcome accounting and execution qualification

25 November 2026 UTC. This owner-prioritized successor to the
[OHLCV report](OHLCV_EXECUTION_CLOSURE_REPORT.md) qualifies the named contracts
below. It completes their automatic outcome/accounting implementation and local
artifact checks. It does not close every financial product, strategy, WFO
continuity or Q121-16.8 requirement. See the
[structured result](outcome_accounting_completion_result.json),
[matrix](OHLCV_EXECUTION_MATRIX.md) and [usage](../../outcome_accounting.md).
Final acceptance also requires the private lane's terminal custody receipt.

## What changed

| Need | Implemented authority | Boundary that remains explicit |
|---|---|---|
| Python event and reference/Numba outcomes | Bounded immutable audit source records the actual fill, basis, gross PnL, signed fee, funding and liquidation facts; reconciles every account mark; uses shared PositionEpisodesV1/ReportingV1 | Audit retention required. Score, missing/truncated facts or non-fill liquidation cannot invent a complete closed-trade population |
| Carry-in and scope | `closed_outcomes(start_ns=..., end_ns=...)` filters closures from a complete native lifetime and keeps entry costs before the interval. Plain static imported results can join through `with_outcome_history(...)` | Interval reporting is final-known at the original result horizon, not historical as-of strategy evaluation. General funded/order/corrected imported-owner composition and durable WFO restore are not certified |
| Corrected fills | Native commit retains its already computed restatement as a separate revised audit. Producer verifies original/replacement lineage, quantity, price, fee, position and cash; supports decrease/increase, void, reversal, repeated revision and discharged order bookkeeping | Original as-observed journal stays separate. One current accounting vintage; optional partial revised source remains unavailable. No report-time account replay or universal funded/product correction claim |
| Async action completion | Predeclared `FinancialActionPlanV1` binds one whole-request single-account campaign. Actual native liabilities, claims, future events and final order state determine completion | No inference of multiple strategy actions, algorithm/package membership or multi-currency conversion. Pending means zero closed support and null win rate |
| Cost attribution | Actual fill fees/funding once; capital excluded; principal is not profit; accrued interest and receivable settlement are not counted twice | Retained void fee without an owning episode stays a separate action/account cost; unmatched scope-end open valuation remains unavailable |

No second account engine was added. Bar observers do not alter matching, risk,
cash, sizing or prices. Numba retains its declared count/audit passes. Existing
numeric intrabar primitives moved into a focused module with AST-identical
bodies. Native correction restatement remains part of original financial
execution; reporting reads retained facts only. Existing endpoint/default
contract IDs remain stable, and the new chronological factories are available
for explicit local selection.

## Tests and independent money checks

530 distinct current Python tests PASS:529 in the full final source roster and
one additional optional-capture regression (its nine-node tail reuses eight).
Current architecture gate PASS. Rust engine899 and current native bridge340
unit tests PASS. Earlier test executions and all failed predecessors are retained
and are not added to these distinct counts.

| Public cohort | Bar calls | Financial calls | Evidence |
|---|---:|---:|---|
| Source | 40 | 24 | 40 bar cells;21 qualified financial cases require22 calls; two earlier invalid-input counterexamples retained separately |
| Installed core wheel/current native | 9 | 22 | 9 bar and21 financial cases, outside checkout |
| Installed sdist-derived wheel/current native | 9 | 22 | Same named roster, independent installed target |
| Total physical public calls | 58 | 68 | **126/128** admitted calls;124 calls belong to the positive cohorts |

There are121 positive case files, not126 independent replications. Source bar
readback independently checks90 actual fills and140 money/position marks using
literal/rational expectations. Both installed bar cohorts check every saved
fill/mark. Source and both installed financial cohorts pass literal native-count
cash, gross/net PnL, fee, completion and win-rate expectations; current cold
readback confirms equality with original public metrics. Fifteen eligible
closure-interval cases per cohort use genuine saved native lifetime and original
binding; these are cold public-method checks, not new financial executions.

Coverage includes long/short partial exits, scale-in/reversal, OHLC/OLHC both-touch
ordering, no pre-parent extrema, stop-limit trigger before fill, signed funding
at open/close with inventory changes, terminal-open versus explicit close,
post-fee margin rejection, real gap liquidation/writeoff, quantity rounding,
session forced exit, fresh/stale valuation, profitable/loss/breakeven episodes,
carry entry costs, correction quantity/void/revision, working/cancelled/matched
orders, debt/interest, receivables and external capital.

Concrete independent expectations:

- A reversal has two closed episodes, one win:50%. Its single completed
  whole-request action earns1490 native money counts:100% action win rate.
- A retained void fee leaves993 counts closed-episode net and986 counts
  whole-action net;7 counts remain separately attributed, never lost.
- Debt/interest can have997 counts economic net while the action is pending.
  Repayment/payment discharges it without another interest charge.
- A50-count receivable settles once;1000 counts external capital plus10 counts
  fee gives action net-10, not990.
- Carry continuation includes the3-count entry fee before the current segment:
  lifetime net1992, not the current cash delta1995.

The21 Numba public calls entail42 internal count/audit passes. The27 native
correction restatements across the three qualified financial cohorts are
intrinsic original execution, not reporting replays. Native micro-test account
constructor counts are **NOT_INSTRUMENTED/UNKNOWN**, not zero; the initial
constructor forecast is not certified. Unit roster/time/RSS and exact public
dispatch counts are retained. No optimizer/study replay was dispatched.

## Failures found and preserved

Two regression-driven repairs are substantive: carry-history joins now compare
currency quantum/rounding, and an optional revised-audit capacity failure no
longer invalidates the original required audit. Additional repairs normalize
NumPy scalar audit facts and keep focused module architecture. The single
normalization-failed bar call completed its kernel but lacked the original
adapted public return; its result is explicitly **cold-derived from original
raw**, never represented as that missing return, and no account was rerun.

Eleven guarded FAIL receipts remain: architecture; NumPy normalization; history
test-summary key; a foreign-binding fixture with accidentally identical input;
bytes serialization; a stale-FX positive expectation; a working-order fixture
without initial risk; aggregate filename collision after three completed cells;
the currency-unit red regression; the optional-native-capture red regression;
and a nonfinancial publication helper expecting an old status string to be a
mapping. Its partial result was preserved before the narrow schema successor.
Stale valuation correctly refuses outcomes and missing risk correctly rejects
the order with zero financial postings. New positive inputs were separately
registered. A wrapper-file hash initially mislabeled ELF was corrected by
zero-account actual-loaded-extension preflight; original metadata remains.

## Exact artifacts, reuse and local adoption

Core1.2.1 wheel and sdist-derived wheel SHA256:
`4fca78ba8bcf518a424a394adddf19f00ba91908113a23bb57363e358744b4f2`.
Sdist: `829d0d94f60bd6ce274afdde771e5fe3aed11eeab9b106f8b5d4eb00914c8c70`.
Native0.4.4 wheel:
`496e22f3589a4e3d0fc9c940a10443b303b4885ee3f8d6da156295d4e9261fa9`;
actual loaded ELF:
`86ed2710ac65ccd7384db199e7c14809b839c4776d0a00c15f796c635a136a0f`.
All662 current packaged Python sources, members/RECORD/privacy and actual
outside-checkout origins are checked. Only actual Linux CPython3.12 targets are
qualified here. Cleaned targets need fresh exact installation before reuse.

Source financial originals used predecessor native7225e099. The final successor
changes only optional-capture completeness and its test; complete original and
revised source captures do not reach that failure branch. Current installed
cohorts exercise the new artifact directly. Previous26 P0–P3 saved gate joins
remain inherited with their original scope; no mature accounts/studies were
repeated. This is not blanket recertification of every historical consumer.

The existing private lane
`.maturin/q121-16-8/attempt-002/outcome-accounting-completion-01` retains all
admissions, before-images, inputs, full raw outputs, independent oracles, command
costs, artifacts and cold joins. Its `closure/final-validation.json` must bind
two complete protected reads, exact host-owner-reviewed scratch cleanup and this
public result. No global cache/environment/data/evidence deletion is authorized.

## Remaining work

The named automatic bar outcomes, complete-lifetime carry scope, native linear
corrected-fill lineage and explicit whole-request async action contracts are
qualified locally. Broader imported-owner continuity, arbitrary strategy action
membership, funded/product correction compositions, multi-currency conversion,
durable restore, observed venue/tick/queue calibration and universal causal
strategy correctness retain their explicit unsupported/unavailable boundaries.
These are not PASS by equity statistics or an approved blanket scope reduction.

Original register remains181 selected/3 accepted limits/126 OPEN across310
records/734 fields/96 work packages/five manifests.16.6 remains scoped complete;
R05 remains numerical INCONCLUSIVE. Whole16.7/16.8, broader applicability and
arb/orderbook/FFI work are not closed by this report. No CI, push, merge, tag,
release, index upload or automatic router promotion was run.
