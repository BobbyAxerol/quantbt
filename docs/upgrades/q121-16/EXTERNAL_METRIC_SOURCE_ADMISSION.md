# Q121-16.7 - Original Python Metric Work And Transport Admission

20 November 2026 UTC; baseline `15609dd`. Authority:
[completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[phase 16.7](../../../upgrade/implement.md#q121-16-7),
[guide 15.I](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[execution ownership](../../architecture/execution-plan.md),
[ADR-RP-002](../../adr/ADR-RP-002-strategy-engine-boundary.md) and
[ADR-RP-005](../../adr/ADR-RP-005-wfo-optimizer-schedules.md).
Previous goal turn made progress; original failures and missing work remain.

## Missing Authority And Scope

Native physical/reducer/calendar receipts do not observe the subsequent
original-result Python report and metric-support reductions. Add a bounded,
immutable Python metric-work receipt on the existing result/WFO surfaces and
carry it through the existing process request/response channel. No new endpoint,
account engine, native bridge, optimizer, cache or metric formula is introduced.

The neutral metrics module owns actual instrumented dispatch records, parent
links, terminal/error states and explicitly observed return-sample counts.
Report requests, precomputed-report reads, observation validation and canonical
return-sample support are distinct operations. Sample counts are results of the
original canonical selection, never executed/scored bars. Internal NumPy
instructions are not counted or claimed. Arbitrary caller metric functions
without a supported boundary remain uncovered, not measured zero.

Do not edit `metrics/performance.py` or change the functions hashed by the
existing canonical metric contract. Report/observer call boundaries may be
instrumented, with an exact disabled fast path and no retained financial result,
array, exception instance, callback, RNG or strategy/model state. Native/Rust
and all accounting, Sharpe, objective, sampler and Ridge behavior stay unchanged.

## Concrete Contract

`metrics.work_capture` provides typed frozen records/snapshots, a scoped
`capture_metric_work` owner, default-disabled `metric_work_scope`, and a thin
`observe_metric_call` decorator. It uses owner PID/thread/task checks, bounded
record capacity, original-exception priority and a detached JSON parser.
Explicit nested per-request scopes suspend the outer sink, never double-count;
fork children drop inherited telemetry only. Zero is observed only by a closed
empty capture; partial/lost captures and sample units remain explicit.

The existing `capture_actual_work` gains exact boolean `metrics=False` and a
separate metric snapshot. Local report work binds the original task/source
context when available. Reactive dispatches request a separate per-invocation
metric snapshot, with exact request binding and producer revision; no source
identity is inferred from returned row count. Opt-in request identity advances
separately; disabled/V1--V3 requests and payloads remain unchanged.

For scalar and cold-OOS paths that perform no Python report/support reduction,
the real closed scope can report zero dispatches. Original-result local,
original-result batch and process paths retain original Python metric work.
Process custody must validate request/session/generation/PID and join original
physical ownership before accepting a snapshot. Harvest every requested sidecar
once before reset/discard, preserving raw rejected payloads and original errors;
post-account metric failure never reruns finance. Worker loss leaves work unknown.

The detached ledger may expose this new view but must not promote native scalar
visits, accepted return samples or metric calls into one population. Existing
V1 `scored_bars=None`, six-counter and whole-study limitations remain until
their complete mapping is independently qualified. No lost historical public
or optimizer ledger is reconstructed by replay.

## Work And Verification

1. Neutral immutable recorder/validators and default-off report/support hooks.
2. Shared source capture, original metric/scalar/batch/cold ownership and process
   request/response/cold validation, including failed/unreturned work.
3. Adversarial source tests: exact flags/bindings, calls counted once, nested
   ownership, capacity, original errors, process stale/foreign/missing receipts,
   getter failures, copy/pickle/detachment, fork-context hygiene, default-call
   equivalence and canonical metric-ID stability. Use real pure report reducers
   on tiny literal result fixtures, not a financial engine or optimizer.
4. Affected source regressions and architecture; full source/test dependency
   pins, saved failures, docs/links/whitespace and host cleanup. Actual process/
   public-native controls and final installed artifacts are separate next gates,
   not inferred from source fixtures. No source-only whole-WFO PASS.

Independent writers use disjoint files and stop before sealing/tests. This lane
permits source/cold only: zero native import, account, fork/process worker,
optimizer, fit, compiler/build, network, benchmark, CI or release. In-scope
source recovery is prospective and recorded, never a blind financial retry.

## Resources And Cleanup

At most two hours wall from opening; conservative hard stop 06:10 UTC.
Commands at most 600 seconds cumulative including failures and final custody,
120 seconds per source command. One test worker/numeric thread, RSS 512 MiB;
RAM available at least 512 MiB. Retained 64 MiB, scratch 64 MiB; free disk at
least 5 GiB plus the complete 128 MiB peak forecast and 10,000 free inodes.
Pure synthetic inputs only; no private alpha/data access.

Only disposable inventory is
`.maturin/q121-16-7/attempt-001/external-metric-source-01/scratch`.
Parent custody is `static-request-ownership-01/publication/final-protected-delta.json`.
Preserve source, exact artifacts, prior evidence/FAILs, data/alphas, environments
and offline dependencies. Two protected hash passes, host PID/FD/maps checks
and exact inactive scratch cleanup precede the local commit. Do not stage the
owner's unrelated plan hunk. No global cache or historical dedup rerun.
