# Regime Intelligence Quick Efficiency Tape

The opt-in `build_quick_efficiency_tape` producer publishes one immutable
`trend_efficiency` axis. Its `context` is a `QuickContextV1` that can be
passed directly to [Quick preflight](RI_QUICK_PREFLIGHT.md). Its `audit`
contains the exact rule, cutoff, ratios, observation identities, publication
references and explanations for unknown states.

## Transparent Rule

For (L+1) consecutive delivered closes, use the absolute net displacement
divided by the sum of absolute close-to-close moves across those (L)
intervals. On closes `100, 103, 102` the ratio is `2 / (3 + 1) = 0.5`.
The caller declares the frequency, lookback, low and high thresholds and
maximum age. A ratio at or below the low threshold is `CHOP_LIKE`. At or
above the high threshold it is `EFFICIENT`. The middle label is
`MIXED_EFFICIENCY`. These labels describe path efficiency. They carry no
probability or forecast of future returns.

A `QuickCloseV1` uses an explicit start, end, revision-known and delivery
time and a delivery sequence. Its registered source witness must cover the
bar and be ready at delivery. The producer accepts a tuple ordered by
observation and strictly increasing delivery key on the declared grid.
An overlapping, duplicated or off-grid observation raises an error. Whole-bar
gaps reset the lookback.

| Condition | Publication behavior |
|---|---|
| Lookback has fewer than L+1 eligible closes | `UNKNOWN` with `WARMUP` |
| Gap, explicit missing close or an already expired delivery | `UNKNOWN` with `GAP_RESET`, `MISSING_CLOSE` or `EXPIRED_BEFORE_DELIVERY`. The window resets. |
| Flat window | `UNKNOWN` with `FLAT_UNDEFINED` and no ratio |
| Rule still unavailable or delivery after the requested cutoff | No publication |
| Observation reaches its recorded exclusive expiry | Quick preflight resolves `UNKNOWN` |

Expiry is the observation end plus the caller's maximum age. A late delivery
does not extend it. Authorized closes available before the rule's readiness
can warm the next eligible window. They produce no earlier state publication.
Rebuilding from a corrected close produces new references for dependent
publications. Keep the prior tape for its original vintage.

## Build And Pass To Preflight

```python
from quantbt.diagnostics import QuickEfficiencyRuleV1, build_quick_efficiency_tape

hour_ns = 3_600_000_000_000
rule = QuickEfficiencyRuleV1(
    frequency_ns=hour_ns,
    lookback=24,
    chop_at_or_below=0.3,
    efficient_at_or_above=0.6,
    max_age_ns=2 * hour_ns,
)

# The policy owner supplies the frozen rule witness and source grants.
# closes is a tuple of completed QuickCloseV1 observations.
tape = build_quick_efficiency_tape(
    scope_id="reference-market",
    bars=closes,
    rule=rule,
    rule_access=registered_rule_witness,
    access=current_producer_policy,
)
context = tape.context
audit_rows = tape.audit.data["observations"]
```

The rule witness uses `rule.identity`. Each resulting publication retains
its input witnesses. The preflight consumer must have current grants for
the selected state publications and dependencies as well as the account
witnesses. The audit provides identities for the existing registration
workflow. The provider capability in this slice is `IMMUTABLE_TAPE`. State
fitting, online updates, resume checkpoints and additional axes have later
qualification gates. [RI-03 plan](../../upgrade/implement.md#ri-03)

## Percentiles And Reviewed Vintages

`RegimePercentileRuleV1` operates on one explicitly named score basis.
`build_regime_percentile_tape` returns a sealed `RegimeAxisTapeV1` and
a numeric audit. Use the tape in `qualify_regime_axes` or its context in
the descriptive Quick preflight. The audit records each prior score
identity, support count, exact midrank and any missing or stale reason.
The lookback counts effective grid periods. A past score enters the
reference only after its original delivery microstep. Thresholds apply
to the rank of the current score among prior observations.

`RegimeCalendarPresetV1` seals named, explicit intervals on a separate
axis. Its exact revision and diagnostic-development witness identify the
publication. Use the tape through `qualify_regime_axes` with current
grants. The report exposes the `REVIEWED_INTERVAL` alignment and the
`DESCRIPTIVE_ONLY` usage. Keep calendar intervals out of policy inputs.

`RegimeNamespaceV1` binds a retained model tape and a versioned mapping
to one semantic taxonomy. `review_regime_namespaces` preserves the raw
and mapped label alongside the model, provider and mapping identities.
Only a label change within a contiguous, eligible revision counts as a
market transition. Model or mapping changes have separate dispositions.

`review_regime_funding_vintage` reviews explicitly selected native owner
estimate and final-rate events under current per-event grants and an
inclusive publication cutoff. The later of the economic, available and
received clocks governs readiness. The estimate uses its own age limit.
Values are exact decimal strings copied from the source. The report
keeps missing, stale and final states separate. Use the original funding
journal for actual cash and economics.
[Phase plan and proof](../../upgrade/implement.md#ri-follow-on-p02-provider-vintages)
