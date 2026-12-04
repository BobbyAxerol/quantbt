# Joint Account Path Comparisons

Unreleased Q121 candidate, additive source API. Installed certification of this
new code belongs to Q121-16.8. Existing APF calls and return-screen conventions
are unchanged.

## Two Different Questions

### Fixed-Capital Risk Units

When an APF research allocator has a qualified train-only covariance, its full
JSON and Markdown include `analysis.allocator.capital_risk`. The existing
dimensionless `risk` result is unchanged. With explicitly declared fixed
opening capital C, variance and its signed components scale by C squared;
volatility and its Euler components scale by C. Currency, interval, component
order and capital basis accompany the values. For example, scaling20,000USD
to200,000USD multiplies model volatility by10, not100, while variance scales
by100. Return dependence and the fitted allocation procedure do not change.
Here C is `APFMandate.initial_capital` in the matching declared APF analysis
return/risk currency, not automatically a native wallet balance.

This is a fixed-capital, frozen-train model view per declared interval, not
current-NAV risk, realized PnL attribution, VaR/ES, annualized risk or executable
joint-account evidence. Signed hedge components are retained. Missing capital
or interval, or a mismatch between return currency and risk numeraire, yields
an explicit unavailable reason; display FX is never used as a peg or a new
risk-return panel. Zero variance and unrepresentable numeric values keep their
own statuses and null volatility/invalid values. This view does not change
weights, estimation, scores, capital, orders or default account metrics.

`apf(..., analysis_recipe=..., mandate=...)` still computes the declared
independent-sleeve return screen. Its weighted return paths are not actual
shared-account executions.

`QuantBTDiagnostics.compare_joint_replays(...)` instead reads separately
supplied full-account paths. It performs no weighting, engine call, fee
deduction, allocator fit, order submission or automatic replay. Input evidence
comes through the same frames/folder/resolver qualification and exact TWR/FX
normalizer as other APF operations.

```python
from quantbt.diagnostics.apf import APFJointReplayCase, APFJointReplayPlan

comparison = APFJointReplayPlan(
    comparison_id="registered-insertion-v1",
    cases=("P0", "Pcash5", "Pnew5", "Pcash10", "Pnew10"),
    contrasts=(("insert5", "Pnew5", "Pcash5"),
               ("insert10", "Pnew10", "Pcash10"),
               ("replace10", "Preplace10", "P0")),
    aliases=(("Preplace10", "Pnew10"),),
    initial_capital=20_000., capital_currency="USDT", risk_numeraire="USDT",
    registered_at_ns=registered_at_ns, evidence_role="retrospective",
)

# Each typed case pins an exact RunKey, manifest/table digest, unique request
# digest, common opening-state/market/coordinator identities and receipt ref.
# Construct these from the actual preserved producer receipts, never a guess.
report = diagnostics.compare_joint_replays(
    replays=sealed_cases, replay_plan=comparison,
    plan=return_plan, recipe=statistics_recipe, mandate=capital_mandate,
)
facts = report.to_dict()["joint_replay"]
text = report.markdown()
public_summary = report.to_dict(public=True)["joint_replay"]
from quantbt.viz.domain_views import build_domain_view
view = build_domain_view(report, preset="apf")
```

The snippet assumes caller-supplied, already sealed inputs; it is not a recipe
to create native evidence. [Cold synthetic tests](../../tests/apf_q12114/test_joint_replay.py)
exercise the complete call without any account or optimizer.

## Required Inputs And Rejections

- Exact named unique account/request roster; aliases resolve directly and do
  not count as additional experiments.
- `ACCOUNT`, `FULL_ACCOUNT`, `FULL_ECONOMIC_NAV`, same observed opening capital,
  native capital currency and risk numeraire. A sleeve or aggregate curve is
  not accepted as proof of a jointly funded account.
- Fixed-opening-capital policy rejects each gross external deposit/withdrawal,
  including offsetting flows with period net zero. It binds the exact raw
  source bundle to the normalized evidence ID. Reconciled internal transfers
  remain internal, and fees/funding/interest remain investment economics.
- Common declared opening-state, market-snapshot and coordinator identities;
  matching account, execution, fee, funding and flow conventions.
- Complete aligned qualified calendar for every path and the requested horizon.
  Missing marks, FX, flows or role support returns `BLOCKED`, not an intersected
  survivor panel. No stale/future price or zero-return imputation.
- Retrospective paths remain retrospective. A strict-OOS/holdout comparison
  must have been registered before its evaluation started; it also requires
  the source role and allowed-role policy to match.

Reporting currency may differ from native capital currency only through the
existing explicit source/revision/availability-qualified FX normalizer. Native
opening capital and risk identity are checked independently. Display FX does
not create spendable cash, fund native-currency fees or certify a conversion.

## Outputs And Claims

The full JSON retains every binding, alias, recipe, mandate, per-path MET
summary, paired contrast, CI/support/verdict and blocker. Three endpoints per
contrast (mean net return per period, max drawdown, loss ES) determine the
registered family size. Existing block-bootstrap and MET/ES implementations
are reused; an insufficient-tail-resolution CI stays `INCONCLUSIVE`. Sharpe
is not forced finite for a flat path. Net fees are not charged again.

The versioned CI/DD endpoint is `period_endpoints_v1`: reconstruct the unit
path only at the requested period boundaries. It is not the maximum over
intermediate flow/valuation marks. Per-path summaries separately retain those
ordered canonical unit marks and their window-reset DD, including internal
flow boundaries; do not substitute that different diagnostic into the CI.
Those retained rows keep their original full-run peak/drawdown fields; they
are not relabeled as window-reset. `path_basis` names that history explicitly,
while `window_reset_max_drawdown` is the separate window diagnostic.
Normalized-to-one equity has `unit_NAV[currency]` units. Physical reporting-
currency values remain in separately named `physical_marks`, not a monetary
equity of 1. Reducer failure/status and required-metric unavailability block
inference; they are never discarded from an otherwise successful report.

Markdown and canonical APF view-data consume the same retained values. Deltas
are decimal returns, not money or percentages. The public summary excludes
request, account, artifact and coordinator identifiers. It does not expose the
private case roster through a second reporting path.

`SUPPLIED_JOINT_PATH_COMPARISON` deliberately does **not** mean
`EXECUTION_VERIFIED`: caller provenance is not independent authentication of
matching, ownership or the coordinator. `execution_verified`,
`automatic_execution` and score/capital mutation remain false. Native replay
qualification must independently join the preserved requests and actual
postings/fills/ownership traces; a nonempty receipt string cannot do that.

## Current TA/Carry Boundary

The original N03 hold was subsequently addressed within the explicitly bounded
[five native joint accounts](../upgrades/q121-16/JOINT_FIVE_LONG_ACCOUNT_REPORT.md)
and [economic report](../upgrades/q121-16/JOINT_SHARED_ACCOUNT_ECONOMICS_REPORT.md).
TA uses the approved grid/modeled-timing USD/index-point variant, actual USD
conversion/payment and explicit FX; carry retains USDT spot/perpetual actual-fill
feedback. These are not exact legacy-TA intrabar parity or venue calibration.
The original hold/receipts remain historical; never replace them with a peg,
renaming USD, a generic two-spot callback or addition of standalone curves.

Optional [shared-account attribution](APF_ACCOUNT_ATTRIBUTION.md) joins supplied
net component amounts and native fee/resource assignments to the same account
boundaries. It keeps unallocated residual and unavailable netting/collateral
benefits explicit; it does not certify the provenance of caller-supplied facts.
