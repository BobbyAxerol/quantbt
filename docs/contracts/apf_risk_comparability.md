# APF Declared Risk-Sizing Qualification

`APFRiskComparisonV1` is an opt-in, core-only read-side contract. It uses archived
facts and never reruns a strategy, changes accounting, scales returns, or certifies
equivalent market risk. Omitting the option retains prior output/cache identities.

```python
from quantbt.diagnostics.apf import APFRiskComparisonV1

result = diagnostics.prepare_returns(
    runs=runs, plan=plan,
    risk_comparison=APFRiskComparisonV1(maximum_age_ns=one_day_ns),
)
```

The same keyword is accepted by `diagnostics.apf(...)`, including research
dossiers. It is not an option to the separate actual joint replay comparator.
No native capability or legacy default is promoted by enabling this qualifier.

## Inputs And Rights

The existing capital/exposure tables accept exact versioned row shapes:

| Table | Schema | Additional Fields |
| --- | --- | --- |
| `capital` | `quantbt.apf.capital_risk_observation.v1` | `capital` |
| `exposure` | `quantbt.apf.gross_exposure_observation.v1` | `gross_notional`, `measure_id`, `sizing_policy_digest` |

Both require `schema`, `time_ns`, `available_at_ns`, `scope_id`, `currency`,
`source_id` and `revision`. Times are exact integers; availability cannot precede
observation. Amounts are finite nonboolean numbers; gross notional is nonnegative.
Sizing-policy digest is lowercase SHA-256. Both sources must be declared in the
manifest's `source_revisions` with kind `capital` and the exact revision. These
are caller-declared capital/risk snapshots, not authenticated venue history.
Scope must match the exact account/aggregate/sleeve scope.

For return interval `(start, end]`, only rows observed by `start` and available
by `min(start, plan.asof_ns)` qualify. Select the greatest observation time, then
availability time. Duplicate clock pairs reject; no source-name/filesystem-order
tie-break. A later correction cannot rewrite earlier selection. Availability
attestations do not establish that a retrospective archive was a causal live feed.

Selected rows must satisfy `maximum_age_ns`. Missing/stale rows, nonpositive
capital, currency different from `plan.risk_numeraire`, unequal measure ID, or
unrepresentable ratios yield explicit unavailable support. No inferred FX/peg,
fallback past an invalid selected observation, or zero-leverage substitution.
Actual zero gross notional with positive capital can yield a legitimate zero.

## Interpretation

Ratio is `gross_notional / declared_pre_period_capital`, not configured exchange
leverage or maintenance margin. Pair equality uses exact decimal cross-products,
not epsilon. Different capital levels remain visible even with matching ratios.

| Qualification | Meaning |
| --- | --- |
| `MATCHED_DECLARED_GROSS_BASIS` | All eligible paired intervals have equal supported ratios and policy digests; not equivalent market/margin/liquidity/option risk. |
| `DIFFERENT_AS_RUN_RISK_SIZING` | A supported ratio/policy differs; any unavailable support is also retained. |
| `UNAVAILABLE` | Incomplete/no support without a demonstrated difference; never silently a match. |

Positioning keeps as-run returns/descriptive diagnostics with concrete warnings.
Contribution adds `RISK_STANDARDIZATION_OR_ACTUAL_JOINT_REPLAY_REQUIRED` for
different/unknown sizing and blocks standalone capital-mixture inference through
the existing gate. No standardized counterfactual or actual account is invented.

Full JSON retains selected rows, clocks, revisions, ranges and pair difference
counts. Public JSON contains aggregate counts/reasons, not source/policy digests.
Markdown reads canonical fields; charts perform no risk recomputation.

## Budget And Compatibility

`maximum_rows` defaults to 32,768, capped at 200,000. Pre-cache admission counts
risk rows, run/pair containers, possible run intervals and possible pair overlaps
conservatively. Insufficient budget rejects without truncation. Policy/schema and
all rows are revalidated before a research cache hit. `risk_comparison=None` equals
omitting the keyword. Historical cores without the class/keyword are not certified
implementations of this new option.
