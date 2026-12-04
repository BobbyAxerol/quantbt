# Financial WFO Contract Freeze

Status: **OWNER_APPROVED_SEMANTICS / IMPLEMENTATION_NOT_YET_QUALIFIED**.
Approval date2026-11-08UTC. Applies only to opt-in Q121-16.3financial WFO;
existing route/default/scientific contracts are not redefined.

## Independent Diagnostics And Continuous Deployment

Each candidate IS and post-seal counterfactual forward has its own native
account initialized from its declared opening state. That state is not
necessarily flat: opening inventory, debt, reservations and claims are explicit.
No mutable strategy/account/order/RNG state leaks between independent accounts.
Fresh counterfactual accounts do not provide a deployment equity curve.

Deployment uses one original native account across OOS folds. At the declared
effective boundary, switch only the strategy policy/parameters, not positions,
working/cancel-pending orders, reservations, loans/interest, claims or accrued
economic obligations. Order ownership/IDs and boundary treatment must be
explicit. Preserve the existing causal event clock, including funding-before-fill
at equal timestamps. Future rates/fixings cannot become earlier strategy inputs.

At the horizon value the remaining account and report outstanding obligations;
do not force-flat, cancel, repay or discard debt implicitly. Any explicit
terminal action belongs to the strategy/request identity. W3 remains its
existing reset-flat-per-segment contract; no shared continuous carry claim.
Unsupported account/route/schedule tuples reject before search/mutation.

## Versioned Financial Measurement

The financial scorer has a separate version/metric identity. It reads actual
native NAV on an explicit complete UTC daily grid and an authoritative opening
valuation preceding the first scored period. Reuse existing return/reporting
reducers. Annualization365, risk-free per day0, variance ddof1. Retain flat days;
missing/stale mark/FX/flow evidence is invalid, never forward-filled or zeroed.
Do not relabel requested quantities as accepted fills, position regimes as
closed trades, or penalized objectives as raw Sharpe.

No-external-flow returns use consecutive NAVs including the opening baseline.
Flows require exact pre/post valuation, source/identity/ordering, scope and cost
reconciliation, then reuse `net_mtm_twr_v1` unitization. Internal transfers are
not external capital only when their full within-scope linkage is established.
Investment fees/funding/interest remain returns, not capital injections. Missing
flow information blocks exact measurement; Modified Dietz is not introduced.

For attached capital fees/rebates, the existing native authority stages capital
before `stage_fees` in the same atomic operation. At unchanged boundary prices,
reconcile `post_NAV = pre_NAV + external_flow - scoped_net_fee`. Issue/redeem
units at pre-flow NAV using the known capital leg; then retain the native net
post-operation NAV as investment economics. Reuse the existing exact-boundary
unitizer for these ordered components. This does not create an execution mark
or subtract fees a second time. Unknown fee currency/FX, unmatched costs,
source corrections or invalid capital continuation block exact measurement.
The initial fee-blocking proof remains a historical receipt, not a new PASS
for fee-bearing flows until the added independent controls are run.

Bankruptcy/nonpositive NAV is retained as an adverse financial fact. No
continuation through an invalid capital denominator, artificial zero label,
log/CAGR on nonpositive capital, or removal of the bad outcome. Insufficient
sample/zero variance/censored/invalid outcomes have explicit typed statuses.

Legacy WFO metric values/IDs, existing Sharpe, Ridge origin-sum V1/lambda10,
descriptors, target Y/Q, native anchor, selector, guard, RNG and sampler defaults
are unchanged. A new financial history family includes its actual economics,
sampling, initial-state and boundary contract; do not import legacy labels as
compatible just because parameter dictionaries or clock dates match.

## Mode And Causality Rights

### Explicit Financial Window Clocks

The owner separately approved these clocks on2026-11-08UTC. Each diagnostic
and deployment period declares its opening, closing and first permitted action.
The closing native valuation includes committed passive economics, pending fills
and reports under the existing event clock. It cannot generate a new strategy
decision or order. Callback delivery at closing does not bypass that rule.
Selected policy inputs must be available at the cutoff; completion/seal precedes
the first permitted action. Late computation must fail/wait under the declared
contract, never backdate a decision or silently move the evaluation horizon.

An hourly close-boundary calendar may begin at01:00and end at00:00so the opening
is explicitly the preceding midnight, the final daily NAV closes the full day,
and the scheduler retains its existing strict cutoff/seal-before-first-test-row
rights. Source bar-open/close/publication mappings remain separate facts to bind
in each recipe. This does not change legacy WFO clocks or authorize filling data
gaps. An incomplete daily interval/shard is rejected, not rounded or truncated.

Nominal financial compatibility binds actual account definitions, opening state
and execution rules before native mutation. Exact dated facts/request identity
remain a separate witness. Product/risk-dependent nominal profile projections
are not certified by the initial financial-window adapter; unsupported tuples
must reject rather than hash a future dated frame into an earlier family.

- Modes1/3/4/5 may use a financial adapter only where their existing schedule
  and metric requirements are supported. Mode1outer-decay/global semantics are
  not renamed causal; genuine nested validation stays inside current outer IS.
- Mode2execution scoring is currently unsupported. Preserve its established
  proxy/bootstrap path and explicit rejection for financial requests unless a
  separate compatible proxy contract is approved; no fake five-mode PASS.
- Meta Mode4/per-fold-causal is the intended financial qualification. Existing
  nested Mode1meta remains limited to its admitted scalar targets; this phase
  does not silently activate non-scalar Mode1meta or meta in Modes2/3/5/global.
- Mode5full-development calibration is retrospective. No independent-OOS or
  historical deployment claim from the same full-development account.
- At each causal cutoff, freeze inputs/history revisions; seal pool, native
  anchor, model and label panel before revealing current forward. Mature
  labels arriving during search cannot enter the already frozen snapshot.
- Actual model fit/rank needs>=12distinct eligible matured origins; calendar
  origins alone do not count. Claimed empirical evaluation needs>=12paired
  valid origins spanning>=365days, with actual activity/support disclosed.

## Still To Freeze Before Studies

Exact public P-TA/P-CARRY code/ranges, data sources and clocks, train/OOS windows,
funding predictor and credit/capacity assumptions, account sizing/fees/slippage,
exposed samplers/objectives/selector settings, label quotas and inference family.
First qualify literal controls and fixed candidates, then admit runtime/resources.
No optimizer or financial outcomes were run to create this contract.
