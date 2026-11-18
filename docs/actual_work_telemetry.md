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

## Reusable Execution Runner

The source contract adds keyword-only `work_capture=None` to the existing
runner's `execute()` and `execute_typed()` methods. It reuses the FullSession
producer, with `full_session_metric_calendar_steps_including_opening_v1`.
Native build and actual runner qualification are pending for this addition;
the previously qualified `6af46c82` wheel lacks its capability marker.

The low-level explicit flow is:

```python
from quantbt.optimization.legacy_native_bridge import prepare_native_work

runner = cache.new_runner(request)
work_plan = prepare_native_work(runner)
output = runner.execute_typed(work_capture=work_plan.capsule)
observed = work_plan.read().metadata()
```

Require `EXECUTION_RUNNER_ACTUAL_WORK_SCHEMA_VERSION == 1` as well as the shared
capture/route-unit handshake. Use a fresh capsule for every invocation. Missing
capability is unavailable only with explicit consent; a malformed advertised
capability rejects before dispatch. Default calls retain their original path.

The fingerprint describes the immutable request, not a mutable runner generation
or a research task. Starts/steps/commands/fills come from the original executor;
diagnostic run counts are not substitutes. Bind generations and logical tasks in
the surrounding plan before making WFO claims. This is not automatic whole-WFO
capture, a new cancellation API or permission to reset carried accounts.

## Reactive Source Capture

Experimental source-only numeric adapter integration is explicit, separate from
the target ledger above. It requires the matching native
`REACTIVE_PHYSICAL_WORK_SCHEMA_V1` marker/classes; an old wheel rejects an
explicit capture before execution. Actual wheel/process/public-WFO qualification
is still required; do not infer it from the cold tests.

The current candidate has exact native metadata/class-surface qualification,
not financial/process/WFO execution qualification. Output checks use PyO3 exports
`ReactiveNumericRunOutputV1` / `ReactiveCandidateBatchRunOutputV1`, never their
Rust struct names. See the
[producer limits](upgrades/q121-16/REACTIVE_CURRENT_NATIVE_PRODUCER_REPORT.md).

```python
from quantbt.optimization.reactive_native_work import ReactiveWorkBindingV1
from quantbt.backends.reactive_work import ReactiveWorkCaptureV1

binding = ReactiveWorkBindingV1((exact_request_sha256,))
work = ReactiveWorkCaptureV1(binding)
payload = runner.run_scalar_window(
    strategy, start_bar=start_bar, end_bar=end_bar, work_capture=work,
)
snapshot = work.snapshot()
facts = None if snapshot is None else snapshot.as_dict()
```

Use a fresh capture per invocation. Binding hashes are caller-declared, not an
automatic proof of source/market/window identity. Snapshot data are detached;
capture lifecycle is bound to its creating process/thread. Failure retains the
original exception and available work/output owner; do not replay an account
because consume or report adaptation failed.

The existing scalar worker accepts `physical_work=binding` and exposes detached
`physical_work_snapshot()`/`physical_work_transport_snapshot()` views. It sends
bindings, never a parent-owned live capture. Validate child session, generation,
request and PID. Worker loss before a response means unavailable work, not zero.
The original-result metric-witness executor also accepts the option through its
existing control hook; arbitrary metric executors without the explicit matching
work schema reject it before worker creation. Work is retained before metric
reduction; metric failure does not cause a completed account to run again.

Batch bindings declare participant identities and a distinct shared callback
identity. One batch Python call belongs to that shared owner; participant
callback counts remain null. Native reducer observations use
`reactive_online_reducer_observations_v1`, not target/Numba metric-calendar bars.
Scoring-off observations remain unavailable. `six_counter_complete` is false;
none of these source views by itself qualifies a complete WFO ledger or speedup.
