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
reasons. An exact replay is idempotent. A conflicting revision of a
consumed source observation requires a new vintage.

Use `session.checkpoint()` and restore with
`RegimeConfirmationSession.resume(checkpoint, expected_id=..., ...)` under
the original rule, budget, grant and cutoff. The checkpoint owns the
confirmation frontier, retained emissions and seen identities. The
existing immutable raw Quick efficiency calculation and the financial
runtime have their own lifetimes. A sealed tape round-trips through
`RegimeAxisTapeV1.from_record(tape.seal(), expected_id=tape.identity)`.
A report rechecks current grants for every used publication and its
dependencies, including tapes reconstructed from a sealed record.
[Quick source and opening gates](RI_QUICK_PREFLIGHT.md) ·
[Phase](../../upgrade/implement.md#ri-next-p02-clocks)
