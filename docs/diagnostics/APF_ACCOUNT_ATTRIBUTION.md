# Shared-Account Attribution

Unreleased Q121 candidate. `APFAccountAttribution` adds optional read-only
attribution to [joint-account comparisons](APF_JOINT_REPLAY.md), not an account
engine, allocator or independent-sleeve return mixture. Existing calls retain
their outputs when `attributions` is omitted.

## Inputs And Use

Supply one immutable attribution record per ordered replay. Construct amounts
from canonical execution/valuation facts and an explicit ownership/capital rule,
not weights or requested quantities. Record `run`, manifest/request digests,
evaluation window, reporting currency and honest availability. A retrospective
reconstruction must use a current analysis as-of, not be backdated into a past
policy decision. `source_refs` bind retained artifacts but are not independent
authentication of those artifacts.

```python
from quantbt.diagnostics.apf import APFAccountAttribution

# Each mapping uses the exact versioned fields described below. These are
# retained facts and explicit assignments, not an instruction to run a backtest.
attributions = tuple(
    APFAccountAttribution.from_dict(mapping)
    for mapping in source_bound_attribution_records
)
report = diagnostics.compare_joint_replays(
    replays=sealed_cases, replay_plan=comparison,
    plan=return_plan, recipe=statistics_recipe, mandate=capital_mandate,
    attributions=attributions,
)
facts = report.to_dict()["joint_replay"]["attribution"]
readable = report.markdown()
public_summary = report.to_dict(public=True)
```

The [complete synthetic tests](../../tests/apf_q12114/test_attribution.py)
exercise this call without financial execution. The
[field contract](../upgrades/q121-16/SLEEVE_ATTRIBUTION_CONTRACT.md) gives exact
schema, units, clock and budget boundaries. Scalars use bounded finite decimal
strings; fee amounts use exact native quantum and signed integer counts, with
expense positive/rebate negative. No implicit currency conversion occurs.

## What Reconciliation Means

Each component has a unique `sleeve_id`, explicit `capital_source`, supplied
`net_pnl` and source references. Its amount already includes economic costs.
The reducer checks full-account monetary boundaries in the same reporting
currency and interval, then calculates:

```text
account investment PnL = closing equity - opening equity - external flow
unallocated residual  = account investment PnL - sum(component net PnL)
```

The existing joint replay policy requires external flow zero. Missing mapping
is useful partial evidence: an empty component list leaves the full account PnL
unallocated, even when that value happens to be zero. A nonzero residual is never
clipped or proportionally distributed. `RECONCILED_WITHIN_TOLERANCE` means only
that supplied nonempty component amounts reconcile numerically; it does not
authenticate an execution, prove causal contribution or approve deployment.
Ambiguous/missing boundaries and blocked paths are not invented as zeros.

Fee rows retain canonical identity/currency/quantum/count and explicit sleeve
allocations. Duplicate identities, wrong signs and over-allocation reject;
unassigned native fee counts remain visible. Fees are **not deducted again**
from net PnL. Native fee totals are not translated using terminal FX and called
historical fee costs. Terminal mark-valued PnL decomposition, where supplied,
is a separate named valuation convention.

Optional resource rows bind an actual account total to its clock, unit and
source, with explicit allocations and unallocated remainder. They are not
standalone margin curves or a collateral benefit. Offset positions, empty
terminal reservations or actual charged fees do not establish netting/fee
savings; V1 keeps those effects unavailable without a matched counterfactual.

## Reporting And Boundaries

Private JSON and Markdown retain component/capital identities, fee/resource
support and signed residuals. Public output exposes case/sleeve/currency/resource
ordinals and numeric aggregates, omitting raw IDs, capital labels, rule strings
and source references. It is intentionally not a reloadable private receipt.
Copy/pickle/from-dict preserve immutable records. The option changes report
identity, not source normalization/cache entries or scientific statistics.

No source archive, account, score, policy, order, capital or RNG is mutated.
The analyzer never replays an account, infers a hidden sleeve ledger, sums
standalone equity curves or turns explanatory reconstruction into OOS evidence.
