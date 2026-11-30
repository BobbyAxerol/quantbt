# Q121-14 APF Research Contract

Status: implemented; terminal qualification is recorded separately in the
[phase report](phase-report.md), not certified by this specification alone.
Scope follows [the unified plan](../../../upgrade/implement.md#q121-14)
and [the authoritative guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-14).

## Public Service And Ownership

`QuantBTDiagnostics.apf(..., analysis_recipe=APFRecipe(...))` enriches the same
Q121-13 canonical result. Without `analysis_recipe`, existing return-only calls
are unchanged. `APFMandate` is explicit research configuration, not an order or
live allocation. Callers may use folder, frames or a trusted resolver through
the same service. JSON/Markdown/chart data share the immutable result identity.

No alpha, score, capital, account, approval or source archive is mutated. New
types are exported from `quantbt.diagnostics.apf`; there is no portal service,
database, mandatory sklearn/solver or new Rust bridge.

## Source Reconciliation

| Responsibility | Reused Owner / Actual Extension |
| --- | --- |
| Evidence, TWR, FX, clock, vintage | Q121-13 `EvidenceBundle`, `APFPlan`, `prepare_returns` |
| Immutable models/results | Existing Mode5 `Record`, not notebook mutable state |
| Return/DD/Sharpe/Sortino/PF | MET `AccountObservations`, `ReturnObservations`, `reduce_account` |
| Fractional empirical ES | Existing `mode5.statistics.tails.expected_shortfall` |
| Common sample and research covariance | Explicit complete-joint APF extension; parameter-cloud geometry covariance is not reused as return covariance |
| Allocator | Frozen equal-weight/inverse-vol comparator with lineage/exact-clone budget groups, long-only cap and excess to cash; no constrained optimal solver found or claimed |
| Factor/statistical span | Train-only OLS, signed span versus a separately labeled feasible projection; no alpha certificate from intercept |
| Financial execution | Existing `FinancialReplayRequest`, native account/order/package runtime and public `QuantBTEndpoint` routes |
| Fixed intents versus policy | Existing scheduled commands versus fresh `strategy.on_order_event` with received state |
| Recorded facts | Existing `fill_replay(accounting_backend="native_currency_v1")`; accounting cannot certify matcher fills |

The public financial replay input currently lacks a full venue-recorded-report
transport with received clocks. APF does not create one or mislabel recorded
financial operations as full policy replay. Native terminal NAV is not fabricated
into historical equity/TWR. Existing Q121-11/12 replay receipts retain their own
scope and do not become fresh Q121-14 execution evidence.

## Registered Research Law

The owner approved the [synthetic recipe and budgets](test_execution_plan.json)
before controls. The 0/5/10% grid is attempted and reported in full, not searched
for a retrospective winning weight. Primary is mean net return per daily period;
materiality0.5bps/day and DD/ES non-inferiority0.02/0.002 are this fixture's
research margins, not product defaults or general acceptance thresholds.

P0 is the declared portfolio. Pcash is the funding-matched cash comparator.
Pnew inserts the candidate using proportional/cash/specific replacement or an
explicit new-capital experiment. Capital source, residual cash, reserve, cost
and candidate caps are retained. Weights apply before each period. Already-net
sleeve fees are not subtracted twice; extra allocator cost and cash yield are
explicit assumptions. Larger funds in new-capital experiments are disclosed.

Return mixtures are approximate independent-sleeve screens, never shared-account
or venue execution. Unknown collateral, borrowing, margin, capacity and fee
sharing are not filled with zeros. Missing complete calendars block inference;
pairwise overlap matrices are not optimizer covariance. No weighted-log capital
aggregation, averaging of equity curves or alias-based diversification gain.

## Estimators And Rights

- Unconditional Pearson-log/simple, Spearman and explicit lag/rolling ladders
  are separate from active-only and baseline-loss/own-tail diagnostics.
- Constant correlation is undefined. MI is a discrete plug-in or fixed-bin
  diagnostic in nats, not covariance, direction or automatic clone rejection.
  No jitter, fitted evaluation bins or universal nonlinear estimator is claimed.
- ES uses exact fractional empirical loss mass. Finite-quantile co-exceedance
  is not asymptotic tail dependence. Tail observations and time blocks are
  counted separately from alpha families/lineages.
- Model inputs use a separately available prefix snapshot, with same alpha,
  parameter and economics bindings. A full-run artifact cannot be sliced into
  a historically available fit. No evaluation rows train covariance/factors/
  allocation; every fitted artifact retains its source and fit cutoff.
- The registered diagonal shrinkage is not Ledoit-Wolf and not a PSD repair of
  an arbitrary pairwise matrix. Signed covariance Euler components reconcile;
  negative hedge components are retained. MaxDD is not Euler-attributed.
- Paired moving blocks resample the same complete interval vector across all
  comparisons. Bonferroni intervals cover all attempted sizes/contrasts/three
  endpoints; invalid draws are retained, not discarded. Frozen-outcome CI is
  conditional-on-fit, not allocator-learning uncertainty. Low Monte Carlo tail
  resolution is disclosed instead of manufacturing precise confirmation.

## Execution And Output

`ExecutionEvidence` binds alpha/params, opening state, capital, market snapshot,
scope/units, source revisions and observation vintage. Accounting-from-fills,
observed-intent execution and policy rerun are different questions. The bridge
reports first divergence and unexplained quantities/costs; it never removes
observed facts or forces an explanatory residual into a causal allocation.
For a paired event with incompatible instrument or quantity units the bridge
leaves quantity and price deltas unavailable. Incompatible reporting currency
or risk numeraire leaves price and monetary deltas unavailable. The output
retains the original facts, affected field names and identity or unit blocker.

Native projection requires `FinancialExecutionWitness` from the explicitly
requested `capture_financial_execution(endpoint, request, strategy=...)` call.
An old result cannot be supplied with a different/earlier request. Currency
indices map to evidence currency names explicitly. Both bridge identity maps
and positive-claim consistency are checked before dossier attachment. Initial
definition-only projection rejects dynamic definition events rather than using
the wrong per-report quantity/price units. Explicit producer-supplied revised
event evidence remains available through the general bridge contract.

Replay requests are immutable, explicitly unexecuted manifests. Actual runs use
QuantBT outside the analyzer. Changed account/fill state requires a fresh
reactive policy instance; static tapes cannot substitute for it. Synthetic
conformance, observed data and empirical calibration remain separate axes.

RI can pass an `ExecutionStageReview` as `stage_review` to
`reconcile_execution`. The review authorizes two sealed
`quantbt.apf_execution_stages.v1` catalog sources and anchors each to its
exact `ExecutionEvidence`. Matching requires deployment, account, sizing,
cost, cohort, currency and observation window. Each stage fact keeps the
origin, knowledge clock, decision context, source and superseded revision.

The attached comparison carries an as-known view and a restated diagnostic
view. First attribution requires matching predecessor stages in economic
order through the earlier clock of the divergent pair. An unavailable or
out-of-order predecessor remains listed in the earlier-stage gaps. The
visible difference retains its source and first attribution stays
unavailable. The scope is the origin of that visible difference. Existing
accounting, fixed-intent and policy claims retain their own evidentiary
requirements. [RI retained comparison](../ri/ri-next-local-p04-first-divergence.md)

Representative light/dark views consume canonical paths and deltas, including
all attempts and unavailable statuses. Final shared rendering/public WFO and
installed release certification belong to Q121-15/16, not this notebook view.
