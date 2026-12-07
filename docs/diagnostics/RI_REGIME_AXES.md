# Two-axis regime coverage

`QuantBTDiagnostics.qualify_regime_axes` reads two distinct state tapes
registered for the same context scope. It binds them to one completed
account's retained opening timestamps and microsteps. Each row carries its
state references, assignment status and provider reason. Joint cells carry
the full observed period count and a support disposition. A missing
component remains `UNKNOWN`.

The scope currently uses the existing Quick account admission. The
causal tape uses `START_ASOF`, which requires delivery strictly before
the opening key. A reviewed calendar uses its approved interval
boundaries and explicit `DESCRIPTIVE_ONLY` semantics. The output cannot
be supplied as selection evidence. Use `vintage="RESTATED"` with two
independently sealed restatements for a separate historical view.

```python
joint = diagnostics.qualify_regime_axes(
    run=run_key, plan=apf_plan, access=current_grant,
    source_dependencies=account_sources,
    axes=(confirmed_tape, reviewed_calendar),
    path_kind="CONTINUOUS_ACCOUNT_ATTRIBUTION", min_periods=5,
)
```

`RegimeConfirmationSession` accepts immutable chunks of registered hard
state observations from one fixed source recipe. The rule emits the label
at the registered number of consecutive, adjacent, fresh observations.
Warmup, gaps, expired delivery and unavailable raw states have explicit
reasons. The latest eligible delivery advances the window. Expiry outside
that window leaves the current support intact. Expiry inside the window
breaks the sequence at the last expired observation and keeps the fresh
suffix. An exact replay is idempotent. A conflicting revision of a
consumed source observation requires a new vintage.

Use `session.checkpoint()` and restore with
`RegimeConfirmationSession.resume(checkpoint, expected_id=..., ...)` under
the original rule, budget, grant and cutoff. The checkpoint owns the
confirmation frontier, retained emissions and seen identities. The
reader resumes a legacy V1 confirmation checkpoint if it used one
confirmation, or if every consumed observation produced an emission and
the reason roster contains no stale reset. Rebuild other V1 sessions from
the original authorized raw observations to recover the fresh suffix.
Retained V1 axis tapes still reproduce their recorded emissions.
The immutable raw Quick efficiency calculation and the financial runtime
have their own lifetimes. A sealed tape round-trips through
`RegimeAxisTapeV1.from_record(tape.seal(), expected_id=tape.identity)`.
A report rechecks current grants for every used publication and its
dependencies, including tapes reconstructed from a sealed record.
[Quick source and opening gates](RI_QUICK_PREFLIGHT.md) ·
[Phase](../../upgrade/implement.md#ri-next-p02-clocks)

## Observable development forecasts

`quantbt.diagnostics.regime_provider_capabilities()` reports immutable
tape support, incremental confirmation checkpoint support and the disabled
HMM/filter adapter. The confirmation checkpoint applies to its declared
rule and source tuple. Immutable tapes can be read independently of
incremental provider support.

`ResearchDecisionReport.review_regime_forecast` reads three separate
content-bound references in an authorized `EvidenceCatalog`.

- `quantbt.ri.regime_forecast_plan.v1` freezes the class order, past model
  readiness, observable target authority, decision roster, common horizon,
  paired support floor and finite log-score floor.
- `quantbt.ri.forecast_rows.v1` retains each class vector, issue and input
  availability keys, and independently timed current state for persistence.
- `quantbt.ri.forecast_targets.v1` retains each observable target and its
  availability at or after the registered horizon. An absent target with
  no publication clock takes the archive seal as its missingness clock.

The review reports per-origin dispositions, paired Brier and mean clipped
log loss, log-floor hit counts and classwise reliability in four equal-width
bins for the forecast and persistence arms. The last bin includes 1. Use
`asof_ns` to project the retained archive at a historical review cutoff.
The current grant must cover the exact archive revisions. Forecast issue
and persistence state must both precede the decision microstep. A result
with too few paired origins retains the roster and leaves comparisons empty.
Scores describe the retained development cohort. The reader performs no
fit, policy selection, execution or holdout access. [Phase](../../upgrade/implement.md#ri-full-closure-p03)
