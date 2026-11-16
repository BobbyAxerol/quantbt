# Actual Work Telemetry

The source API is opt-in. It does not change the strategy, executor, sampler,
selection policy, fills or metrics. Current installed-artifact/public-factory
qualification is separate; do not infer it from a detached ledger's schema.

```python
from quantbt.optimization.work_capture import capture_actual_work

with capture_actual_work(
    run_id=research_run_id,
    producer_revision=python_source_manifest_sha256,
    lineage=True,
    legacy=True,
) as capture:
    result = endpoint.backtest(...)

plan = capture.source_plan_snapshot()
ledger = capture.legacy_work_ledger_snapshot()
evidence = None if ledger is None else ledger.metadata()
```

Use an exact source-manifest digest, not a branch name. Bind the exact native
artifact and supported producer capability in the surrounding qualification
manifest. A caller-supplied digest or typed snapshot cannot authenticate a
producer. Legacy target counters require the compatible native actual-work
capability; missing capabilities remain unavailable, not zero or array-derived.

## Views And Scope

`source_plan_snapshot()` is a detached planner/source view. Its task roster
exists independently of returned native rows. It is not a financial-account
join: raw financial task fields must not be read as legacy account entry status.
`lineage_snapshot()` retains its financial-only contract and binding checks.

`legacy_work_ledger_snapshot()` is available only when lineage and legacy
capture were enabled. It reconciles the existing direct/prepared Rust target
bridge and native input rows. Other owner routes and mixed scopes are not
silently represented as this target contract. The six counter names are
`strategy_evaluations`, `callbacks`, `fills`, `commands`,
`native_boundary_calls`, and `scored_bars`.

- `MEASURED` requires the declared owner, including a measured zero.
- `NOT_APPLICABLE` is a route/ownership fact, not measured zero. Target execution
  has no user event callback; strategy generation belongs to separate units.
- `UNAVAILABLE` blocks the affected total while retaining known prefixes.

Generations are counted once with all consumer tasks retained. Execution
crossings are not account starts; native input slots are not executed accounts.
Native row progress separately preserves starts, entered/completed scoring
steps and the opening observation. Research candidate hashes and native batch
integer ordinals are different namespaces. Native binding rows remain the
authority for ordinal IDs, not a hash cast or output-row order.

Closure and coverage describe captured work, not successful trading. A native
failure can have known work; a completed account followed by adaptation failure
must not be replayed or lose its counters. Financial/clock/producer/full-study
qualification remains separate. These are computation observations, not trade
statistics, economic edge, leakage proofs or a speedup certificate.
