# Regime Intelligence Quick Metrics

`QuantBTDiagnostics.analyze_quick` returns an immutable
`quantbt.ri.quick_analysis.v1` record. It rechecks current permissions and
qualifies requested outputs from the same sealed account snapshot before
reading the canonical APF period panel. It uses the RI-02 single-account,
no-flow, single-currency scope and one hard regime axis.
[Quick preflight](RI_QUICK_PREFLIGHT.md) ·
[Quick tape producer](RI_QUICK_EFFICIENCY_TAPE.md) ·
[Quick dossier and CLI](RI_QUICK_DOSSIER.md)

```python
from quantbt.diagnostics import DirectoryEvidenceSource, QuantBTDiagnostics

# Use a registered APF plan, run, context and current access.
service = QuantBTDiagnostics(DirectoryEvidenceSource(archive_root))
quick = service.analyze_quick(
    run=run,
    plan=plan,
    access=current_access,
    source_dependencies=account_source_access,
    context=published_context,
    path_kind="CONTINUOUS_ACCOUNT_ATTRIBUTION",
)
result = quick.data
```

The default request includes three outputs. Pass an explicit `outputs`
tuple to select a subset.

| Output | Record field | Meaning |
|---|---|---|
| `STATE_NET_PNL` | `state_net_pnl` | Sum of canonical net monetary increments by opening state, including `UNKNOWN`. Account and grouped totals reconcile over the observed PnL rows. Counts distinguish missing amounts from actual zeros. |
| `STATE_PERIOD_RETURNS` | `state_period_returns` | Arithmetic mean and population standard deviation of valid canonical simple net returns per observed period. The count for valid log returns is separate. |
| `EPISODES` | `episodes` | Consecutive known-state periods on the actual unit-NAV path. Each episode retains its opening NAV, observed return, local max drawdown and inherited global drawdown. |
| `SELECTED_INTERVAL_GROWTH` | `selected_interval_growth` | Optional log-growth sum and compounded growth over each state's selected canonical intervals within each capital segment. |

`qualification` contains the per-output readiness checks and the original
`START_ASOF` bindings. A blocked or unrequested output stays null. The
`canonical` object identifies the source panel and retains its row validity,
closing physical equity and account max drawdown. Authorization is reapplied
even when APF has cached the numeric panel.

An unknown state or invalid unit path splits episodes. A known state
transition closes an observed episode at the shared valuation boundary. An
account start, unknown interval, invalid path, terminal loss or report end can
limit the observed duration. Boundary reasons and censoring flags stay in each
episode. Local drawdown starts at the episode's opening unit NAV. The worst
global drawdown includes the same opening mark and can carry an earlier
account peak.

For NAV `100→110→88→96.8` with opening labels `A, B, A`, the account
observed PnL is −3.2, with +18.8 in A and −22 in B. The two A observations
remain separate episodes. The second A episode opens at 20% global drawdown.
Request `outputs=("SELECTED_INTERVAL_GROWTH",)` to report +21% across the
two A intervals, −20% across B and −3.2% across the account segment.
The view sums canonical log returns and applies `expm1` to each full
selected population. Additive reconciliation includes `UNKNOWN`.
An unavailable log makes growth null for the affected population, with
the original reasons and period counts. Recapitalization boundaries
remain explicit and each segment has its own report. The result is
descriptive. Policy value needs registered execution evidence.

For `100→0→0`, the terminal period retains −100 monetary PnL and −1 simple
return. The terminal log return and the subsequent return from zero capital
stay unavailable with their canonical reasons.

All views are descriptive. The approved slice uses periodic moments, retains
original valuation clocks and keeps financial execution and policy replay
outside this interface. [RI-04 plan](../../upgrade/implement.md#ri-04)

## Conditional Risk

Request `CONDITIONAL_RISK` with an explicit `RegimeConditionalRiskV1`
plan in Quick preflight, analysis or dossier. The view uses canonical
simple net returns, monetary net PnL and opening-state labels. It
preserves the `UNKNOWN` state, records observations per metric and
keeps chronological periods separate from disconnected state samples.

| Field | Population and convention |
| --- | --- |
| Sharpe | Periodic excess mean divided by population standard deviation. |
| Sortino | Periodic excess over MAR divided by downside RMS across all eligible observations. |
| Omega and return PF | Gain/loss mass above or below the registered Omega threshold, and positive/negative returns at zero for return PF. |
| Loss ES | Empirical upper loss tail with fractional boundary probability mass. |
| Daily PnL PF | Canonical monetary gain/loss mass on an observed UTC daily grid. |
| Net concentration | Positive and negative shares of the state-level net monetary contribution, each with its own denominator. |

Minimum support and zero denominators have explicit statuses. Measures
on a disconnected period sample omit CAGR and Calmar. Use
`review_regime_campaign_concentration` with a granted closed-action
ledger and registered entry cohorts for campaign PF and gross positive
or negative campaign mass. The ledger owner supplies net completed
outcomes and unfinished action IDs. Unfinished actions remain visible
alongside the separate completed denominator.

An explicit mixture reweights supported conditional return populations.
Its variance combines within-state and between-state terms. Include an
explicit weight for `UNKNOWN` when the source contains that state.
Mixture moments carry no drawdown estimate. An optional exact period
permutation compares drawdown on two ordered growth paths with their
original path identity. This arithmetic control has descriptive
scope. Execution and policy claims require their corresponding owner
evidence.
[Phase plan and proof](../../upgrade/implement.md#ri-follow-on-p03-economic-risk)
