# Actual Work Telemetry

The source API is opt-in. It does not change the strategy, executor, sampler,
selection policy, fills or metrics. Current installed-artifact/public-factory
qualification is separate; do not infer it from a detached ledger's schema.

## Public Intrabar

The [current installed public boundary](upgrades/q121-16/PUBLIC_INTRABAR_WORK_RUNTIME_REPORT.md)
qualifies `QuantBTEndpoint.intrabar_bracket_rust` with the existing
`capture_actual_work(..., lineage=True, legacy=True, metrics=True)` scope.
Capture disabled keeps the original dictionary execution; enabled capture
retains the original INTRABAR native unit and adaptation-error prefix, without
another account. Configure account fields through `AccountConfig` and use the
endpoint's existing `slippage_bps` input; no new endpoint keyword is introduced.

The seven short terminal/protection/liquidation controls have full raw/public/
returned-report off/on parity. Four captured native starts are observed; three
off calls are unmeasured. This does not qualify all WFO routes or long-study
performance. A supplied typed intent has no strategy-generation dispatch:
the original general source helper can retain `source_spans_missing`,
`generation_binding_missing` and UNAVAILABLE aggregate totals while its
native unit has valid counters. Do not fabricate a generation span or infer
source completeness from a successful account. Full WFO needs its genuine
scheduler/generation/attempt/observer/deployment population separately.

Original report-request records preserve operation/outcome/task attribution;
their sample support can remain null. A closed empty metric owner after a
pre-report adapter failure is distinct from a missing capture. Exact returned
report parity is not independent revalidation of every metric definition.

The [current R1/default-process bridge](upgrades/q121-16/REACTIVE_CURRENT_BOUNDARY_REPORT.md)
retains27known captured starts/2,831committed steps/607commands-fills across
three owners. Three off calls are unmeasured and one actively killed child's
terminal work is UNKNOWN; a predispatch cancellation has no financial dispatch.
Committed steps/reducer observations are not silently promoted to whole-WFO
scored bars. Current default process capture isolation is distinct from the
separate metric-executor process capability and from historical resource soaks.

The [current static dependency controls](upgrades/q121-16/STATIC_CURRENT_BOUNDARY_REPORT.md)
qualify existing wrapper/request recovery, resets and audit caps on the current
wheel. Twelve captured calls report twelve starts/689commands/sevenfills and
1,536 FullSession calendar steps including opening; four off calls stay
unmeasured. Audit terminal rejection remains available with detail caps0/1;
score/compact do not invent it. This is not a new resource soak, constructor
count, throughput claim or whole-WFO/performance qualification.

## Independent Expected Tasks

The cold [expected-population consumer](upgrades/q121-16/EXPECTED_WORK_POPULATION_REPORT.md)
compares a caller-declared workflow with the existing source plan. Declare its
tasks before reading observed outcomes; do not build it from captured successes:

```python
from quantbt.optimization.work_population import (
    ExpectedWorkTaskV1, WorkPopulationManifestV1, reconcile_work_population,
)

expected = WorkPopulationManifestV1(
    run_id=research_run_id,
    producer_revision=python_source_manifest_sha256,
    registration_sha256=workflow_registration_sha256,
    tasks=(ExpectedWorkTaskV1(
        key="fold-0/is", role="candidate_is",
        labels=(("fold_id", 0), ("stage", "IS")),
    ),),
)
# After the declared caller finishes, read its original capture; never replay it.
census = reconcile_work_population(expected, capture.source_plan_snapshot()).metadata()
```

Supply the complete independently declared task roster, not just the example
row. Matching uses one fixed label projection per role/disposition; omitted
actual label fields do not match an explicitly declared null. Reused tasks name
an earlier physical expectation through `source_key`; a cache read is not a new
execution. Supplied request/execution identities must agree with the origin.
Missing/extra/failed/canceled/unstarted/partial work remains in the result.

`population_complete` describes the declared logical census only, not successful
finance. `all_physical_tasks_terminal` also allows FAILED/CANCELLED. Neither
authenticates the caller's registration or producer, establishes counters or
proves independent OOS. Join original route-ledger/scoring/report evidence and
its exact source/artifact qualification separately. Three saved Mode 4 scalar,
Mode 1 process and Mode 5 fixed-batch fixtures currently qualify this composition;
arbitrary workflow and final installed-pair qualification remain separate.

The [observer/error extension](upgrades/q121-16/EXPECTED_WORK_FAILURES_REPORT.md)
also qualifies original local/process metric, private batch and sentinel-error
plans. A completely identified census can still contain NOT_STARTED tasks:
publish those tasks with unavailable execution counters, not executed zeros.
Two qualified failed prefixes retain three local native visits each while their
full-plan totals remain null. Local/worker Python metric records and canonical
sample support remain separate from native visits and unique observations.

## Financial Controller Raw Work

### Original Financial Result Reports

When financial/native lineage and metric capture are both enabled, reports on
the original `FinancialWfoResultV1` retain their financial window/task/request
context even after that task closes. The source implementation uses the existing
capture-local weak registry, not the latest account or a new financial execution.
The runtime's metadata-only WFO wrapper moves that association only when native,
observation-history and score objects are unchanged. Copies, restored objects
and a different capture do not inherit original-result reporting rights.

Reports inside the same original task can run after its financial window closes;
the still-active outer task need not be prematurely finalized. Failed/incomplete
or conflicting original custody rejects attribution. Metric-only/unregistered
results remain unattributed. This changes provenance only, not report values,
account clocks or whole-study qualification. Source and actual/installed proof
are distinct; see the [source admission](upgrades/q121-16/FINANCIAL_ORIGINAL_REPORT_SOURCE_ADMISSION.md).

The current [public controller qualification](upgrades/q121-16/FINANCIAL_CONTROLLER_PUBLIC_REPORT.md)
uses eight original SDK static/feedback accounts on the exact current wheel.
Capture off/on preserves all non-work native fields; cross-route financial
facts and five requested boundaries match while callback event histories,
scheduler ordinals and unavailable duplicate counts are reported separately.
Audit/compact/score keep the same account and controller counts. An expected
failed callback retains its complete committed raw prefix, residual inventory,
failed event and null terminal NAV; capture completeness is not account success.
No scoring-bar, whole-WFO, inherited-prefix-delta or speedup claim follows.

The additive [controller producer source](upgrades/q121-16/FINANCIAL_CONTROLLER_WORK_SOURCE_REPORT.md)
has a separate frozen `bar_controller_work` sidecar and explicit
`financial_bar_controller_actual_work_v1` capability. Its unit is
`native_bar_controller_completed_ohlc_range_phases_v1`, with dispatch attempts,
unique installations, actual range completions and retries kept separate.
`NativeControllerWorkSnapshotV1` validates detached scalars only; it does not
authenticate a producer. Failure/uncertainty, account/config identity and
checkpoint inheritance remain explicit, and null is never measured zero.

Current [native qualification](upgrades/q121-16/FINANCIAL_CONTROLLER_WORK_NATIVE_REPORT.md)
executes all 15 new Rust witnesses and verifies the exact `cd5274b8...` wheel surface.
That is not Python static/feedback account, installed-core or whole-WFO proof;
the old wheel does not implement this source capability. The V1 scoring layout/
defaults remain unchanged: controller `scored_bars` is still unavailable. Do not
substitute daily NAV observations or last bar IDs, or activate a scoring-unit
join without the separately qualified request/window/source/account/capture
contract.

An optional [shared capture/source view](upgrades/q121-16/FINANCIAL_CONTROLLER_CAPTURE_SOURCE_REPORT.md)
retains those prefixes without changing legacy metadata:

```python
with capture_actual_work(
    run_id=research_run_id,
    producer_revision=python_source_manifest_sha256,
    native_work_binding=qualified_native_binding,
    lineage=True,
    financial_controller=True,
    metrics=True,
) as capture:
    result = endpoint.backtest(...)

controller = capture.financial_controller_snapshot()
ledger = capture.financial_work_ledger_snapshot()
```

As with the measurement example below, this assumes an already configured
financial WFO caller supplying its genuine generation/task/window lineage;
the flag does not create that scheduler or a financial route. V3 adds
`native_controller_work` while preserving original V1/V2 fields and reasons.
The normalized view reconstructs all original capture fields, stores each raw
prefix once and never sums inherited prefixes as newly executed work. Getter/
metadata decoding is extra opt-in work, not an additional execute/advance/
submit and not a free operation. Current source qualification does not replace
the separately required actual static/feedback or installed-core proof.

### Explicit Controller Execution Unit

The opt-in [V4 unit contract](upgrades/q121-16/FINANCIAL_CONTROLLER_UNIT_CONTRACT.md)
maps actual completed native OHLC ranges, not daily NAV samples, to the ledger's
`scored_bars` coordinate. Its `definition` and `scoring_unit` are both
`native_bar_controller_completed_ohlc_range_phases_v1`; compare only this named
unit, never mix it with legacy scalar scoring bars or infer it from bar IDs.

Supply `scoring_unit` and a tuple of frozen
`FinancialControllerExecutionOriginV1` objects to
`build_financial_work_ledger(...)` or
`capture.financial_work_ledger_snapshot(...)`. Each origin binds the original
run, request, invocation, native binding, owner, commit cursor and source hashes.
A source-qualified fresh public factory has zero initial work by construction;
generation zero is not required or evidence of freshness. An observed-prefix
origin instead requires actual opening observations and subtracts every known
monotone counter. Unknown/incomplete observations remain `UNAVAILABLE`; known
contradictions reject. Source hashes supplied by a caller are not authentication.

Omitting the option preserves V1/V2/V3 output. A failed account may retain
complete committed work without a successful financial horizon; its failure,
residuals and null NAV remain unchanged. Event-only ranges are
`NOT_APPLICABLE`, whereas an observed zero command count is measured zero.
The option does not enable resume, authenticate an artifact or qualify the full
study/required population. Those qualifications remain separate.

## Terminal Scalar Calendar

Terminal scalar calendar [source correction](upgrades/q121-16/TERMINAL_SCORE_CALENDAR_SOURCE_REPORT.md)
distinguishes actual account steps from actual metric observations after
liquidation. A successful sparse/block scalar account can stop execution early
while the scorer visits the remaining submitted timestamps with the retained
terminal state, matching the established public padded-result contract. These
are real reducer calls, not additional fills/flows/callbacks or inferred counters.
Bankruptcy remains censored for meta eligibility. The
[current native](upgrades/q121-16/TERMINAL_SCORE_CALENDAR_NATIVE_REPORT.md) and
[actual direct controls](upgrades/q121-16/TERMINAL_SCORE_CALENDAR_ACTUAL_REPORT.md)
subsequently qualify the exact `c02dc97b...` wheel within their bounded scopes.
Process/public-WFO calendar integration now has separate
[actual scoped qualification](upgrades/q121-16/REACTIVE_CALENDAR_WFO_ACTUAL_REPORT.md)
below; it is not inferred from those direct controls.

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

## Numba Portfolio Source Join

The [portfolio ledger](upgrades/q121-16/NUMBA_PORTFOLIO_LEDGER_REPORT.md) reuses
the original portfolio-loop producer. Supply genuine scheduler/generation
lineage; the ledger does not derive it from successful account rows:

```python
from quantbt.optimization.portfolio_scoring_unit import UNIT
from quantbt.optimization.work_capture import work_span
from quantbt.optimization.work_lineage import task_scope

with capture_actual_work(
    run_id=research_run_id,
    producer_revision=python_source_manifest_sha256,
    lineage=True,
    numba_portfolio=True,
) as capture:
    with work_span("strategy_evaluation", "research.generate_targets") as generation:
        targets = generate_targets()
        generation_id = generation.id
    with task_scope("candidate_is", generation_ids=(generation_id,)):
        result = original_portfolio_call(targets)

ledger = capture.numba_portfolio_ledger_snapshot(scoring_unit=UNIT)
evidence = None if ledger is None else ledger.metadata()
```

Without the explicit unit, new ledger V1 keeps `scored_bars` unavailable; with
it, V2 maps completed opening-exclusive execution-calendar steps, not external
Python sample counts. Submitted/committed leg changes are not closed trades;
liquidation zeroing is not another fill. Disabled capture stays lazy. Missing
or conflicting source relations stay unqualified; optional alias identity
fields, when supplied, must agree with the origin. Producer authentication,
accounting and whole-WFO coverage require separate evidence.

## Explicit Reactive Scoring Unit

The [reactive scored-bar mapping](upgrades/q121-16/REACTIVE_SCORING_MAP_REPORT.md)
adds a keyword-only read option; it does not execute another account or metric.
Capture the existing native calendar/reducer beside physical work:

```python
from quantbt.optimization.reactive_scoring_calendar import UNIT

with capture_actual_work(
    run_id=research_run_id,
    producer_revision=python_source_manifest_sha256,
    lineage=True,
    reactive=True,
    reactive_scoring=True,
    reactive_calendar=True,
    metrics=True,
) as capture:
    result = prepared_reactive_wfo.backtest(...)

mapped = capture.reactive_work_ledger_snapshot(scoring_unit=UNIT)
evidence = None if mapped is None else mapped.metadata()
```

This explicit option produces ledger V3; omitting it preserves V1/V2. The unit
is completed native scalar calendar visits, not account steps or return samples.
Disabled native scalar metrics are NOT_APPLICABLE, not zero Python work. Invalid
or incomplete local custody stays unavailable, and unresolved expected tasks
still block totals even when other account-prefix counters are known.
`execution_counter_values_available` is scoped numerical availability, not a
whole-study/financial certificate. Read external metric views separately.

## Python Metric Dispatch Capture

The additive source option `metrics=True` observes supported Python measurement
boundaries. It defaults to `False`; it does not enable a native scorer or ask a
result to compute another report. See the
[source qualification](upgrades/q121-16/EXTERNAL_METRIC_SOURCE_REPORT.md).
Actual process/public/installed qualification remains separate from these cold
source controls.

The later [actual reactive controls](upgrades/q121-16/EXTERNAL_METRIC_ACTUAL_REPORT.md)
qualify the current bounded IPC/public path: 40 execution dispatches/45 slots,
distinct local/worker/outer records and original financial/RNG checks. They do
not qualify installed core artifacts, financial daily-NAV transport, arbitrary
reducers or whole-WFO/six-counter mapping. In particular, original cold-segment
reporting and an explicit later `fold_metrics()` request are separate work.

```python
with capture_actual_work(
    run_id=research_run_id,
    producer_revision=python_source_manifest_sha256,
    lineage=True,
    reactive=True,
    metrics=True,
) as capture:
    result = prepared_reactive_wfo.backtest(...)

outside_invocations = capture.metric_snapshot()
per_invocation = capture.reactive_metric_snapshot()
ledger = capture.reactive_work_ledger_snapshot()
```

The outer view contains instrumented calls outside reactive invocations; nested
invocations temporarily suspend that sink and have separate local/worker views.
Read both views, not their sum with a second copy from the joined ledger. A
report outside a financial task is explicitly retained without inventing a task.

Records distinguish `report_request`, `report_read`, `observation` and
`return_sample_support`. Sample support is the count returned by the original
canonical selection, in `canonical_returns_v1`, not executed bars or days. The
financial daily-NAV scorer invocation and its precomputed-score observation are
separate dispatches, not two financial reductions. Arbitrary uninstrumented
caller reducers remain uncovered, not measured zero.

Snapshot records retain only immutable identity/context, outcome, qualified
error type and optional support count, never result arrays, financial objects,
RNG, callbacks or exceptions. Explicit record limits fail without replaying the
account. Process acceptance joins request/session/generation/PID, root binding
and every record binding before parsing; raw bounded rejection custody is kept.
A closed partial prefix or non-null `capture_error_type` is not complete
coverage, including a capacity error caught by caller code. Worker loss is unavailable,
not zero. The metric-enabled joined ledger uses schema V2; disabled V1 output is
unchanged. `scored_bars=None`, `six_counter_complete=False` and whole-study
limitations still apply: report calls, native visits and return samples are
different populations.

## Views And Scope

`reactive_work_ledger_snapshot()` reconciles the existing reactive source,
physical, reducer and calendar snapshots when `lineage=True, reactive=True`
were enabled. Enable `reactive_scoring=True, reactive_calendar=True` to supply
both sidecars; otherwise their absence is explicit, not a measured zero.
The [scoped source and retained-evidence proof](upgrades/q121-16/REACTIVE_WORK_LEDGER_REPORT.md)
counts generation/crossing/shared-callback/account owners separately, retains
every planned/cache-hit/unstarted/failed/unreturned task, and blocks unresolved
population totals. Five completed retained case plans reconcile; two interrupted
plans keep their unstarted tasks. Participant outcome and enclosing dispatch
outcome remain separate. Its `scored_bars` is still unavailable: native scalar
visits are not accepted return samples or external Python metric work. This is
not a six-counter, producer-authentication or whole-study certificate.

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
The [native producer qualification](upgrades/q121-16/EXECUTION_RUNNER_NATIVE_QUALIFICATION_REPORT.md)
now records the compatible `12f85765...` wheel. The older `6af46c82` wheel lacks
this marker. Producer qualification does not automatically certify all public
runner lifetimes or whole-WFO usage.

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

The [scoring-calendar source increment](upgrades/q121-16/SCORING_CALENDAR_SOURCE_REPORT.md)
adds an explicit low-level opt-in:

```python
work = ReactiveWorkCaptureV1(binding, scoring=True, calendar=True)
# Pass this fresh capture to the existing reactive run, then harvest:
calendar = work.calendar_snapshot()
calendar_facts = None if calendar is None else calendar.as_dict()
```

This requires the separate native marker
`REACTIVE_SCORING_CALENDAR_SCHEMA_V1 == "quantbt.reactive.scoring_calendar.v1"`.
It counts actual completed scalar-reducer bar visits in a validated absolute
window, not requested bars or daily-return samples. Early termination retains
the visited prefix; failures/overflow remain explicit. Shared batch callback
owners have no candidate bar receipt. `calendar=False` remains the default;
old wheels reject the opt-in before execution. The
[native qualification](upgrades/q121-16/SCORING_CALENDAR_NATIVE_REPORT.md) now
executes the full domain/engine/FFI library rosters and verifies the exact
`03fbdb24...` wheel surface. The [actual direct controls](upgrades/q121-16/SCORING_CALENDAR_ACTUAL_REPORT.md)
now measure270visits across12applicable owners with bounded accounting/reset/
off-on checks; one baseline has a retained wrapper failure and cold projection.
Those earlier controls exposed a terminal calendar difference between every-bar
and sparse execution; their original receipt is not a metric-parity PASS. The
later terminal correction/direct controls above close the registered scalar
metric parity gap without adding account work. Scoped actual process/public-WFO
calendar controls are now qualified below; whole-leaf/whole-study completeness
remains open. V1 `scored_bars=None` and all
six-counter/whole-study limitations below are unchanged. Use only with an
appropriately qualified wheel.

### Calendar Source Opt-In

The [process/WFO source increment](upgrades/q121-16/REACTIVE_CALENDAR_WFO_SOURCE_REPORT.md)
adds a separate opt-in to the existing capture API:

```python
with capture_actual_work(
    run_id=research_run_id,
    producer_revision=python_source_manifest_sha256,
    lineage=True,
    reactive=True,
    reactive_scoring=True,
    reactive_calendar=True,
) as capture:
    result = endpoint.backtest(...)

calendar = capture.reactive_calendar_snapshot()
calendar_evidence = None if calendar is None else calendar.metadata()
```

The default is `False`; booleans are exact and calendar capture requires reducer
capture. Read calendar facts separately from physical/reducer V1. Request V1/V2
identity is unchanged; calendar opts into request identity V3. Process transport
binds request/session/generation/PID and validates all three owner receipts before
acceptance, retaining raw rejection/error custody without a financial retry.
Source tests cover scalar/original-metric/process/batch/cold-OOS wiring. The
later actual controls additionally qualify seven fixed cases with original
task/window/child identity,1,181native scalar visits and distinct account/callback
units. They do not qualify all studies or external Python metric reductions.
A disabled scalar scorer
stays NOT_APPLICABLE, not zero; external Python metrics need their own authority.
Only `native_work.receipt.scored_bars` in the validated calendar view represents
actual native visits. Its summary V1-style `scored_bars` remains unavailable;
the view does not silently become a complete six-counter/whole-study ledger.

The [reducer transport source qualification](upgrades/q121-16/REACTIVE_REDUCER_TRANSPORT_SOURCE_REPORT.md)
adds separate opt-in `ReactiveWorkCaptureV1(binding, scoring=True)` and
`capture_actual_work(..., lineage=True, reactive=True, reactive_scoring=True)`.
Read `capture.reactive_scoring_snapshot()` separately from the unchanged
physical V1 view. The required native marker is
`REACTIVE_REDUCER_WORK_SCHEMA_V1 == "quantbt.reactive.reducer_work.v1"`.
Missing capability rejects before capture mutation. Source/cold tests pass;
the [native unit report](upgrades/q121-16/REACTIVE_REDUCER_NATIVE_UNIT_REPORT.md)
now qualifies 136 library nodes, including all 19 required getter/work witnesses.
Exact-wheel/process/public-WFO and installed qualification remain required
before treating this as certified
end-to-end telemetry. Invalid prefixes and disabled cold metrics stay explicit;
`scored_bars` remains null and `six_counter_complete` remains false.

The [internal reducer receipt increment](upgrades/q121-16/REACTIVE_REDUCER_RECEIPT_SOURCE_REPORT.md)
now counts actual mark reductions and accepted bar/daily samples at the native
scorer. Twelve standalone compiled units and native test type-check qualify
that source increment, not an installed consumer. Versioned external getter/
schema/process transport now have source implementation above; their native/
public qualification and scoring-calendar mapping are still required;
V1 payloads and `scored_bars=None` remain unchanged. In particular, native
objective reduction does not measure subsequent Python original-result metrics.

Experimental opt-in numeric adapter integration is explicit, separate from
the target ledger above. It requires the matching native
`REACTIVE_PHYSICAL_WORK_SCHEMA_V1` marker/classes; an old wheel rejects an
explicit capture before execution. Earlier pinned-source scalar/process public-WFO
controls have a [bounded exact-wheel witness](upgrades/q121-16/REACTIVE_WFO_PUBLIC_CONTROLS_REPORT.md).
It does not qualify installed core artifacts, all routes or whole-WFO counters;
do not infer those claims from cold tests.

Earlier metadata/class-surface qualification and later
[actual controls](upgrades/q121-16/REACTIVE_ACTUAL_CONTROL_REPORT.md) /
[process lifetime](upgrades/q121-16/PROCESS_PUBLIC_LIFETIME_REPORT.md) apply only
to their pinned sources and bounded scopes, not automatic whole-WFO proof for
later source changes. Output checks use PyO3 exports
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

### Shared WFO Capture

The additive source option requires explicit lineage:

```python
with capture_actual_work(
    run_id=research_run_id,
    producer_revision=python_source_manifest_sha256,
    lineage=True,
    reactive=True,
) as capture:
    result = prepared_reactive_wfo.backtest(...)

plan = capture.source_plan_snapshot()
snapshot = capture.reactive_snapshot()
evidence = None if snapshot is None else snapshot.metadata()
```

The collector reserves source invocation/task identities before the original
scalar/process/metric dispatch and reads its work before reset/next dispatch.
The marker-evaluation source span counts dispatcher attempts, not constructed
strategy objects, successful accounts or native starts. Process work has a
separate child session/generation/request/PID identity; parent and child are
not two account runs. A fork child drops inherited QuantBT telemetry context,
not user ContextVars, account/RNG state or parent records.

Bindings are derived from the original prepared task/params, market identity,
economics and measurement/retention/cutoff metadata. They are not features or
a standalone no-leakage proof. Native observations remain in their existing
unit; this option does not convert them into scored bars. Batch participants,
precomputed origin reuse and selected cold-OOS now have
[source wiring](upgrades/q121-16/REACTIVE_REMAINING_JOIN_SOURCE_REPORT.md).
R3B uses one shared callback owner; participants retain separate native account
facts, not allocated callback counts. Reused score tasks reference their original
capture-local physical task/generation without new execution. Missing/foreign
provenance is rejected explicitly. Cold-OOS uses the existing control hook and
does not enable a new reducer or alter the requested profile. Actual current
native/public qualification for these additions is still required.
Source/cold tests do not replace installed/native public-WFO qualification.

Earlier pinned-source fixed-param Mode1/4 controls cover scalar/process capture off/on and
callback-error prefixes:112 complete native returns/four registered error
intents,42 observed enabled score records. Original outputs and financial paths
agree within the declared timing/sidecar exclusions;32 cold-OOS windows remain
explicitly unjoined. Reducer observations retain their own unit even when equal
to this fixture's execution steps. No optimizer/mature-meta/speedup/whole-study
or installed-core claim follows.

## Financial Python Measurement Join

The [financial metric view](upgrades/q121-16/FINANCIAL_METRIC_JOIN_REPORT.md)
composes the unchanged financial ledger V1 when source metric capture is enabled:

```python
with capture_actual_work(
    run_id=research_run_id,
    producer_revision=python_source_manifest_sha256,
    native_work_binding=qualified_native_binding,
    lineage=True,
    metrics=True,
) as capture:
    result = endpoint.backtest(...)

ledger = capture.financial_work_ledger_snapshot()
evidence = None if ledger is None else ledger.metadata()
```

This example assumes an already configured financial WFO caller; it does not
enable a financial route or manufacture its scheduler/source lineage. V2 retains
original metric dispatches, source/task/request joins, unattributed reports and
failed prefixes. Its canonical return support is the input count of actual
Python MET reductions, including repeated inputs; it is not unique days, native
bar visits or closed trades. Native counters/default V1 layout and flags stay
unchanged. A closed instrumented scope does not certify the complete required
whole-WFO metric population. Source/MET tests do not replace actual native/public
and final installed-artifact qualification.

The [reuse reader validation](upgrades/q121-16/FINANCIAL_REUSE_VALIDATION_REPORT.md)
requires every supplied generation binding and reuse identity to be consistent.
ALIAS may omit optional request/key/attempt claims; supplied claims must match
the original physical task. CACHE_HIT requires the exact key/original-attempt
reference. Duplicate present physical attempt IDs reject. Reused tasks must
not claim a fresh account/window/bridge, and MET cannot certify contradictory
reuse rows. Different genuine generations may reuse the same exact request;
they do not multiply account work. The existing prebuilt selected-replay
no-generation convention remains supported. Missing relations retain observed
unit evidence but block aggregate coverage, not produce a measured zero.

### Original Cold-OOS Report Attribution

With existing `capture_actual_work(..., lineage=True, reactive=True,
metrics=True)`, original cold-OOS results are weakly bound to their original
task/generation/request. Existing score-row and `fold_metrics()` report calls
restore only measurement context, not an account/task. New outer metadata
`external_metric_outer_attribution` uses separate schema
`quantbt.actual_work.reactive_report_join.v1`: exact source, parent, candidate
slot and reuse identity must match. Copied/pickled/new-capture results do not
inherit authority; unregistered reports remain unbound. Registry references do
not keep results alive. Canonical sample support is still not native scored
bars or unique days. Old saved reports are not retroactively attributed.

The earlier [source qualification](upgrades/q121-16/OUTER_REPORT_ATTRIBUTION_REPORT.md)
is source-scoped, not by itself public/native, installed or whole-WFO PASS.
The subsequent [current public/native qualification](upgrades/q121-16/OUTER_REPORT_PUBLIC_REPORT.md)
now covers three fixed Mode 4 scalar, Mode 1 process and Mode 5 batch calls:
32 execution dispatches, 35 account starts and all 18 original cold reports
attributed to their actual source. The explicit native calendar mapping and
independent retained financial checks pass in that registered scope. Broader
workload/whole-study coverage and final installed artifacts remain separate;
old unbound reports do not acquire retrospective authority.
No caller option, report formula, execution or default changes.

### Frozen Snapshot Ownership

Five native work snapshots explicitly preserve their existing Rust owned
extraction compatibility under locked PyO3. Signal/target/batch snapshots clone
immutable Arc owners; financial/controller snapshots copy scalar values.
Existing explicit extraction opt-outs and mutable owners do not change.
Borrowed wrappers, retained owned payloads and detached report dictionaries
have distinct lifetimes. This is not Python copy/deepcopy/pickle support or a
new account-sharing feature. See the [ownership policy](native/snapshot_extraction_policy.md)
and [five-test/full-FFI qualification](upgrades/q121-16/SNAPSHOT_CLONE_POLICY_REPORT.md).
Final installed artifacts and whole-work authority remain separately qualified.

### Native Campaign Action Population

The [campaign-action contract](contracts/intrabar_action_outcomes.md) adds
separate passive membership for `intrabar_multi_tp_v1` audit results. It is
report authority, not another account execution or physical-work counter.
Native IDs join existing validated fill/funding facts and episode ledgers;
closed actions use net fees/funding once, while open runners remain open.
Do not substitute campaign count for native starts, fills, steps or scored bars.
Generic/financial owners without typed action membership stay unavailable.
The [source increment](upgrades/q121-16/INTRABAR_ACTION_SOURCE_REPORT.md) has
272distinct source tests, but its changed Rust producer is not yet a qualified
artifact; no current native runtime or installed claim follows from that result.
The later [native artifact increment](upgrades/q121-16/INTRABAR_ACTION_NATIVE_REPORT.md)
qualifies166execution/252FFI units and one exact supporting wheel. Its Python
consumer is metadata-only; actual endpoint financial parity and final installed
consumers remain separate, and test counts are not physical account starts.
The [six subsequent public controls](upgrades/q121-16/INTRABAR_ACTION_PUBLIC_REPORT.md)
now qualify actual supported MTP action/net-cost/open-runner reporting and two
short carried-gap policies. Their six durable native debits count six accounts;
cold recovery/report reduction adds zero accounts. This does not automatically
establish whole-WFO actual-work lineage, async package completion or a new soak.

Historical work/resource receipts also require separate native-producer and
actual Python-owner source bindings. A wheel hash, version number or shared
account engine is not that dependency proof. The [current source census](upgrades/q121-16/OWNER_DEPENDENCY_JOIN_REPORT.md)
retains full original/current hashes and additions for both axes; it does not
renew historical runtime/whole-work/performance qualification. Unchanged named
owners and changed transitive consumers must be interpreted separately before
deciding which finite current boundary controls are still required.

The [current prepared boundary bridge](upgrades/q121-16/PREPARED_CURRENT_BOUNDARY_REPORT.md)
now executes twelve request implementations through both projections on the
current artifact, including account-frontier cancellation/reset/stale binding,
post-native adaptation errors and escaped outputs. Its14captured batches have
122actual starts and46attested queued rows;24capture-off input slots remain
unmeasured. FullSession,target and intrabar calendars stay separate. This is
not automatic whole-WFO lineage,universal scored-bar equality or a renewed
historical resource-soak certificate.

The [current signal/target WFO boundary bridge](upgrades/q121-16/WFO_CURRENT_BOUNDARY_REPORT.md)
adds40finite batch calls, preserving the original independent-account fold
contract and selected-audit retention. Its28captures contain78measured starts
and14attested queued rows;36offslots remain unmeasured. Generic FullSession
and direct-target metric calendars stay distinct. Reset preserves compatible
immutable WFO batches; do not apply the different prepared-evaluation stale
generation contract. Full native/public/work/metadata and escaped-output
checks qualify this dependency bridge, not whole-study lineage or a new soak.

The [routed cold consumer bridge](upgrades/q121-16/ROUTED_REPORT_CURRENT_REPORT.md)
reuses21original routed packets/cases without native execution or JIT. Current
report and typed ledger consumers retain original producer vintages, failed
outer tasks versus completed physical dispatches, capture-off nulls and rejected
cashcarry's unavailable physical counters. All old metric keys match the exact
historical source; added closed-action reporting remains unavailable without
typed authority. Cold restoration is not a current account, renewed resource
soak, financial callback or whole-study execution certificate.
