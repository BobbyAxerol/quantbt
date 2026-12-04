# Package Execution Contract

Package execution coordinates related legs under an explicit policy:

| Policy | Meaning |
|---|---|
| `all_or_none` | Reject the package if its declared acceptance requirement fails |
| `best_effort` | Allow independently accepted legs |
| `sequential` | Evaluate legs in declared order |
| `hedge_after_primary` | Size/submit a hedge only after the primary outcome |

This is deterministic simulated package semantics. It is not a claim of
exchange-native atomic matching, cross-venue atomicity, or live order routing.
For an audit, retain the package plan, order events, accepted/rejected legs, and
the account trace with the result.

Arbitrage, basket, and options workflows may compile package plans, but each
strategy remains responsible for its market-data quality and any venue-specific
contract details.

## Original-Entity Completion

For native-currency results, `result.summary(include_completion=True)` adds
`completion_v1` (`quantbt.execution_completion.v1`). The default summary is
unchanged. The report has separate original entry-task, package and
package-parent populations. Do not add their denominators: they can overlap.

Canceled, rejected, unfilled and partial original tasks stay in the population;
child orders/retries do not become new tasks. A task that fills1of5 has original
completion0.2 and remains quantity-incomplete, even if its account run completed
successfully. The macro ratio weights each original entity equally, never sums
unlike quantities, and does not clip overfills. Zero/unknown targets remain null
with support counts; they are not silently dropped or assigned zero. A missing
roster is UNAVAILABLE; an empty known roster is EMPTY. Failed execution retains
observed rows but has no certified full-population denominator or rate.

Entry quantity completion is not protection flatness, campaign closure or PnL.
Package quantity/lifecycle flags retain their native meanings, not settlement
finality. Parent original targets remain distinct from accepted amended targets;
a canceled reduction must not retrospectively improve original completion.
UNPRICEABLE can have a complete execution population, but still cannot certify
NAV or investment performance. This cold view never replays execution or alters
accounting. Generic orders without canonical task identity are not inferred into
a task population. Malformed/duplicate original identities fail closed.
