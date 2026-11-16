# Mode1 Next Whole-Public Diagnostic And Census Route

16 November 2026 UTC. **DESIGN_ONLY / NOT_IMPLEMENTED / NOT_EXECUTION_ADMISSION**.

Authority is the owner's disjoint read-only request and the
[sidecar admission](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-16/MODE1_READ_ONLY_DIAGNOSTIC_MAP_ADMISSION.md),
bounded by the [completion contract](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-16/COMPLETION_EXECUTION_CONTRACT.md).
This sidecar writes only this new document. No application imports, tests,
packet/request decoding, accounts, optimizer calls, native execution, builds,
network, process inspection/control, cleanup or commits were performed.
Text inspection of source and existing metadata is not runtime qualification.
The main agent's sealed dense Carry source, gates, activity and forecasts are
untouched and are not duplicated here. No timing lane may overlap that work.

## 1. Decision

The smallest useful successor is a source/cold-qualified, opt-in measurement
adapter around **one unchanged `make_case("wfo_mode1").call()` on CURRENT**,
combining whole-run census, sampling/phase profiling and original-output custody.
It is not another helper benchmark, fixed-parameter scorer, prepared-native
reroute, new executor or changed WFO factory. No fresh tiny financial controls
are proposed: reuse their valid, exact-dependency proofs below.

Default diagnostic roster: one CURRENT public call, no diagnostic warmups or
repeats. One additional B0 whole-public profile is conditional on the first
result exposing a specific old/current attribution question that retained
profiles/source cannot answer. Do not launch B0 and ENTRY profiles together.
Neither call is a qualified latency sample. The old 84 calls are preserved;
a future matched campaign is a separate decision, not automatically another
84 calls appended to this diagnostic.

The missing integrations are now principally in the **measurement consumer**.
The earlier [Mode1 join review](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-16/MODE1_LEGACY_JOIN_REVIEW.md)
identified a missing scalar deployment scope and neutral planner join; the
[whole-work source result](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-16/LEGACY_WHOLE_WORK_JOIN_REPORT.md)
subsequently implemented those. Do not implement them a second time. Actual
full-public/current-artifact coverage, complete output adaptation and a
status-aware benchmark consumer remain unqualified.

## 2. Frozen Workload And Historical Disposition

The callable is the WFO branch of
[public15_cases.py](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/public15_cases.py:294),
using the AST-loaded `_market`, `_transition_strategy` and `_selection_config`
from [the public matrix](/root/bobby/pool_alpha/quantbt/benchmarks/native_event/benchmark_phase77_1_public_matrix.py:322).
It is not a function named `wfo_mode1` to replace with a look-alike.

| Dimension | Required unchanged contract |
|---|---|
| Market | 4,096 synthetic daily UTC BTC bars; original deterministic OHLCV/funding formula starting 2020-01-01; no resampling or private alpha |
| Method | `mode_1_decay`, global schedule, rolling `365D` IS, `semi_yearly` split, original last-730-row split and four folds; meta off |
| Search | 16 attempted `tpe_legacy` proposals, seed 731, no early stopping; amplitude `[.2,.4,.6,.8]`, period `[5,10,20,40]`; retain duplicate/pruned attempts, not an exhaustive grid |
| Selection | Original robust-decay/top-IS-fraction 0.50 policy and original post-search IS/forward evaluations; do not turn this global method into a causal/OOS claim |
| Route | Endpoint scalar scorer, Rust direct targets, `signal_notional`; `native_prepared_wfo="off"`, `wfo_execution_reuse="off"`; preserve existing ordinary prepared-market/view cache defaults |
| Account | Capital 20,000, leverage 3, maintenance .005, allocation 1,000, fee .0004, fee-rate .0002, slippage .0001, funding/pyramiding on; independent score accounts and original stitched final account |
| Output | `report_level="standard"`, `research_retention="full_trial_ledger"`, `financial_retention="compact"`; do not raise/lower native output profiles to simplify capture |
| Original contract digest | `7c23bd73502ee4e75d031e1633565db894de0ce9a3ac3f3d83b969f97ec7d596` |

The contract digest does not cover every effective default. Also pin factory
bytes/AST provenance, resolved endpoint/WFO configuration, dependencies, data,
native route and the source manifest. A matching version string or digest of
only this table cannot establish a matching arm.

Preserve the [N04 final report](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-16/N04_FINAL_PERFORMANCE_REPORT.md)
and [read-only inventory](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-16/MODE1_REMEASUREMENT_READ_ONLY_REVIEW.md):
B0/ENTRY/historical-B2 medians 0.750992147/0.8387321035/0.831016788 seconds;
B2/B0 p50 ratio 1.1065585589938265, 95% CI
[1.0666042641018658, 1.1532912881398423], p95 ratio 1.1166564445179743,
RSS ratio 1.0107442306784753. **Latency REGRESSION / overall INCONCLUSIVE**
because work fields were missing in all 20 pairs. Current source is not that
historical B2. An improved current helper or single profile cannot erase this.

Each original arm had 3 warmups + 20 measured warm + 5 fresh-process cold calls:
`3 * 28 = 84` successful public calls and `84 * 16 = 1,344` proposal slots.
These are not certified physical account starts. Keep the original raw rows,
failures, source/economic hashes and inconclusive comparisons unchanged.

## 3. Exact Arm And Artifact Roots

All paths below are existing metadata identities, not staging performed here.
The historical arm manifest is
[night-n04-010/arms-final.json](/root/bobby/pool_alpha/quantbt/.maturin/q121-16-7/attempt-001/night-n04-010/arms-final.json),
SHA256 `3da94139e873f968bd55355382b1db98c2811375eb699d04740419d3b722dfd3`.
Do not execute the expired night controller or rewrite that manifest.

### B0: Published Core 1.2.0 / Native 0.4.3

- Core wheel: `/root/bobby/pool_alpha/quantbt/.maturin/release120-20261023/public-core/quantbt_engine-1.2.0-py3-none-any.whl`;
  SHA256 `68331929bbb96a84401ab39632baffb10b8f687f8fa4495a4430347ccf03b659`.
- Native wheel: `/root/bobby/pool_alpha/quantbt/.maturin/release120-20261023/public-native/quantbt_native-0.4.3-cp312-cp312-manylinux_2_17_x86_64.manylinux2014_x86_64.whl`;
  SHA256 `475a7679714f6dca84b1fdd58e2fe137e12c8b976ebf382c7ba5b098028e3bee`.
- Original `core_root` and `native_root`:
  `/root/bobby/pool_alpha/quantbt/.maturin/q121-16-7/attempt-001/scratch/night-n04-02/baseline`.
  Native extension SHA256 `4e39d88ada3ba56602ba69fc461cf5a5217b6586c1926a4c7f40d556f4f55393`.
- Authority: [night167.py B0 constants](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/night167.py:27)
  plus the exact manifest above. N04 staging was removed according to its
  cleanup report; these are historical roots, not currently installed arms.

### ENTRY: Original N04 B1, Not Q121-15 B1

- Core 1.2.1 was a frozen **source snapshot**, not an identified ENTRY core wheel:
  `/root/bobby/pool_alpha/quantbt/.maturin/q121-16-7/attempt-001/scratch/night-n04-02/source-b1/src`.
  Its complete member mapping is `arms.B1.files` in the historical manifest.
  Do not substitute today's `src`, a tag, a same-version wheel or a guessed Git tree.
- Native wheel: `/root/bobby/pool_alpha/quantbt/.maturin/q121-16-5/attempt-001/native-wheel-fx-v1/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl`;
  SHA256 `e54cdfb1a48be6706f91890d3afc1c1eea70111a2a15faeacbe3ac596a0c16fa`.
- Original native root:
  `/root/bobby/pool_alpha/quantbt/.maturin/q121-16-7/attempt-001/scratch/night-n04-02/native`;
  extension SHA256 `b0f31794c6429a271e228acc85beb2cdd852cd4f7b0d212cef07d10192e46c65`.
- Authority: [original native candidate](/root/bobby/pool_alpha/quantbt/.maturin/q121-16-7/attempt-001/night-n04-02/native-candidate.json)
  and `arms.B1`. Historical B2 used this same native artifact, with core root
  `/root/bobby/pool_alpha/quantbt/src` but the **then-recorded** `arms.B2.files`.
- ENTRY staging is removed. This sidecar identifies its exact required member
  map but does not establish a complete restorable source archive. Restoring
  every required member against that map is an open preparation gate; a
  partial encoder preimage alone is not the ENTRY package.

### CURRENT: Current Core Source / Exact 1913 Native

- Core root: `/root/bobby/pool_alpha/quantbt/src`; package root
  `/root/bobby/pool_alpha/quantbt/src/quantbt`. This is current source 1.2.1,
  **not an installed final core wheel**. Appendix hashes describe this read,
  not a complete launch seal or proof that all 1.2.1 sources agree.
- Native wheel: `/root/bobby/pool_alpha/quantbt/.maturin/q121-16-7/attempt-001/legacy-target-public-01/wheels/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl`;
  SHA256 `1913a40caa649dfc866c134e4dad055bf95e3d5007ddc9c2f676d3e3fb43f4f0`.
- Extension SHA256 `9402f3dd55409ffd8610c642b08625e9a4b4ec8bae17589dab3257c56a60745e`;
  native source-pin-file SHA256 `dc3620624d290738d58294f97a8648e307eae8978dfa1b350ff4950bc7cad1e5`.
- Previous qualification staging root:
  `/root/bobby/pool_alpha/quantbt/.maturin/q121-16-7/attempt-001/legacy-target-public-01/scratch/import`,
  derived from [the target lane](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/legacy167_target_public_lane.py:40)
  and [its base roots](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/controller_native/context.py:55).
  Its report says staging was removed. A future isolated consumer needs its
  own admitted root and fresh RECORD/origin/extension/capability verification;
  do not borrow any active Carry import root.
- Authority: [candidate.json](/root/bobby/pool_alpha/quantbt/.maturin/q121-16-7/attempt-001/legacy-target-public-01/candidate.json),
  SHA256 `f80ffaed8bd1977676b33e3f26ead1f6fe59cd88edc50ec67cfadf3b0f775434`,
  and [legacy_target_public_result.json](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-16/legacy_target_public_result.json).

The fixed scorer profiles used native
`e18239bc0f8637ba60c0805f7254e8cc9b73f4c94570ca2149a44807e4145903`,
not CURRENT 1913 or historical ENTRY e54. Keep that distinction on every reused
row. B0/ENTRY compatible native actual-work authority is **UNAVAILABLE / NOT
ESTABLISHED** here. No runtime capability was probed. Never add current Python
capture modules to an old arm and call it unchanged B0/ENTRY. A backport is a
different artifact and cannot fill the historical missing counters.

## 4. Existing Route, Exact Hooks And Gaps

| Boundary | Existing source hook | Successor responsibility |
|---|---|---|
| Isolation/factory | [night167_worker.py `isolate`, `prepare_case`, `run`](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/night167_worker.py:350) | Reuse exact-root/pin/no-bytecode-fallback concepts in a fresh finite worker; retain READY fixture provenance. Do not reuse expired clocks or old all-arm startup queue. |
| Public-call timer | [worker `run`](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/night167_worker.py:475) | Existing `wall_ns` encloses only `case.call`; setup/imports/evidence are separate. Add an opt-in consumer outside production defaults, not a different factory. |
| Independent planner/generations | [walkforward.py `evaluate_params_is`, `evaluate_params`, `_score_strategy_outputs_batch`](/root/bobby/pool_alpha/quantbt/src/quantbt/walkforward.py:2137), [wfo_work_lineage.py](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/wfo_work_lineage.py) | Keep logical tasks declared before payload/dispatch. Join all candidate/fold/role/generation IDs, including shared-generation consumers and failures. |
| Scalar fallback | [endpoint.py `score_batch`, `__call__`, `_score_single_vectorized_prepared`](/root/bobby/pool_alpha/quantbt/src/quantbt/endpoint.py:5340) | This factory's batch facade still performs scalar calls in original task order. A logical batch is not one native crossing. |
| Final deployment | [endpoint.py scalar branch](/root/bobby/pool_alpha/quantbt/src/quantbt/endpoint.py:4118), `scalar_deployment_scope` | Already implemented around the original `_run_single`, binding original deployment generations. Verify its actual one-task/one-account join; do not change executor. |
| FFI/physical owner | [native_vectorized.py `_rust_target_payload`](/root/bobby/pool_alpha/quantbt/src/quantbt/backends/native_vectorized.py:162), [legacy_work_capture.py `_Invocation.call_native`](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/legacy_work_capture.py:268) | Reuse the once-only crossing and capsule snapshot before output getters/adaptation. Request fingerprint/native row identity remain distinct from Python signatures. |
| Closed census | [work_capture.py `source_plan_snapshot`, `legacy_snapshot`, `legacy_work_ledger_snapshot`](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/work_capture.py:245), [legacy_work_ledger.py](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/legacy_work_ledger.py) | Obtain the neutral planner/legacy ledger after the capture context closes. Do not call financial-only `lineage_snapshot()` as a substitute or synthesize financial bindings. |
| Existing financial/lineage hashes | [public15_worker.py `result_evidence`](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/public15_worker.py:385) | Preserve its financial/contract/WFO lineage hashes and schemas; add separate complete-output/census references. Its final-result nullable three counters are not whole-WFO totals. |
| Comparator | [night167_benchmark.py `reduction`](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/night167_benchmark.py:89) | New opt-in status/coverage reduction is needed. Existing nullable `callbacks/fills/commands` equality cannot certify six-counter work; retain the old consumer for old receipts. |

The reducer's `producer_attestation`, `native_producer_revision`,
`financial_qualification` and `source_clock_qualification` are explicitly not
authenticated by detached reconciliation. Its `full_study_qualified=False` must
remain false in the exported original metadata. Add external qualification
references; do not overwrite that field to claim closure.

## 5. Minimal Adapter Contract

Future implementation shape, not code executed here:

1. Select and seal one CURRENT arm plus the unchanged factory and dependencies.
   Create a fresh run/sample ID and exact producer-manifest digest. Reject a
   malformed advertised capability before dispatch; missing old capability
   remains explicit unsupported evidence, not a fallback counter producer.
2. For the diagnostic only, enter external profiling/original-owner observers
   and `capture_actual_work(run_id=..., producer_revision=..., lineage=True,
   legacy=True, maximum_records=256)`, then invoke `case.call()` exactly once.
   Do not pass a financial native binding, enable prepared-native execution,
   change profile flags in the endpoint config or prime with account calls.
3. Stop the public-call clock at return/raise, close capture in `finally`, then
   persist all available results/original native outputs/exceptions before
   assertions. Snapshot the closed source plan, legacy records and ledger;
   retain raw snapshots even if ledger construction/adaptation fails.
4. Export a versioned additive sample envelope with exact arm/factory/source/
   artifact/dependency IDs; unchanged economic and WFO hashes; capture/ledger
   references; independent expected-roster reference; six counters; native
   progress census; output completeness; separate profiling/evidence costs.
5. Validate the independently planned roster and qualified producer/artifact
   references as well as ledger closure. A caller-supplied SHA, a schema match
   or agreement among only observed rows is not source/artifact authentication.

The **six counter names and definitions stay unchanged** from
[work_telemetry.py](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/work_telemetry.py:18):

| Counter | Actual authority/population |
|---|---|
| `strategy_evaluations` | One actual source strategy-generation dispatch per source span; all consuming tasks retained, not one dispatch per consumer |
| `callbacks` | User event callback dispatch; these target routes are `NOT_APPLICABLE`, value null, not zero and not TPE callbacks |
| `fills` | Native live commit of nonzero execution fill events, including qualified failure prefixes |
| `commands` | Native resolved nonzero target-delta submissions before admission, including rejected submissions; not raw target cells or holds |
| `native_boundary_calls` | Once-only execution bridge crossing, not probe/getter/preparation calls and not a native batch's row count |
| `scored_bars` | Native actual scoring progress, `target_metric_calendar_steps_including_opening_v1`; never `len(index)`, returns length or a proposal-derived estimate |

Retain per-unit `status/value/source/producer_revision/reason`, aggregate
`definition/status/value/missing_invocations`, and whole-run
`capture_closed/capture_complete/coverage_complete/coverage_reasons` with the
full work-unit/task/source/legacy-record references. External attestation must
bind both Python producer source and exact native source/wheel/extension.

Also export a **separate census**, not a seventh redefined work counter:
proposal attempts/states/duplicates, unique effective candidates, selection
evaluations, logical tasks by role/disposition, source dispatches, bridge
crossings, expected/received native input slots, actual `account_starts`,
entered/completed scoring steps, opening observations and failure/cancelled/
unreceived prefixes. Sum native starts only where qualified complete progress
supports the total; otherwise total null plus the known per-row prefix.
Never use planner `account_entered=False` as legacy evidence of zero starts.

### Status And Comparison Rules

- `MEASURED(0)` requires an actual qualified owner observation. It is not the
  default for absent old capabilities, empty retained fills or failed getters.
- `NOT_APPLICABLE(null)` is accepted only with the matching route/definition
  and explicit applicability proof on both arms. A target callback N/A is
  compatible with another qualified target callback N/A, not with old null.
- `UNAVAILABLE(null)` blocks same-work qualification. Preserve reason and known
  prefixes; no backfill from positions, metrics, final-result counters or arrays.
- Missing/duplicate/foreign tasks, unfinished spans, unbound generation roles,
  stale runtime generations, misaligned physical input/output rows, unexpected
  owners and overflow fail closed. Retain actual request-to-task mappings;
  candidate hashes are not native integer candidate ordinals.
- Native COMPLETE followed by getter/public-adapter FAILED is one completed
  native account plus an operational failure. Preserve both statuses and the
  original owner/error; do not rerun finance to repair serialization.
- Preserve existing financial/contract/WFO-lineage mismatch HOLDs. For work,
  compare definition, applicability, qualified coverage and measured value,
  not entire run-local IDs or equality of producer hashes across different arms.
  Keep raw IDs for within-arm completeness and cross-arm semantic leaf matching.
- Valid six-counter totals alone do not establish identical accounts or clocks.
  Economic/lineage/output parity is a separate gate. A latency subgate can be
  REGRESSION while overall work-qualified performance remains INCONCLUSIVE.

The adapter must represent an old arm without importing new core capture code:
use an outer measurement envelope with `UNAVAILABLE` counter entries and
`coverage_complete=False` where exact old producers cannot supply evidence.
Existing raw nullable fields remain historical fields, not upgraded certificates.

## 6. Sampling And Time Attribution In The Same Call

Use an external `cProfile` call graph plus a bounded, observation-only nested
span stack in the future diagnostic worker. Existing production profile flags
remain false exactly as the factory sets them. Record inclusive intervals and
exclusive self-time separately; assign child intervals once, retain residual
unattributed time, and never add overlapping cumulative rows into a whole-call
total. No fabricated zero for an uninstrumented phase.

| Phase | Source-bound diagnostic hooks | Required distinction |
|---|---|---|
| Fixture/import | Worker `isolate` / `prepare_case` | Outside public-call time; preserve original fixture lifetime |
| WFO preparation | `WalkForwardEngine.run`, `_prepare_walkforward_calendar_plan`, scorer `bind_walkforward_context`, `_prepared_single_market_view` | Calendar/alignment, one parent market preparation and cached views versus independent final-market preparation |
| Study preparation | `prepare_wfo_studies`, `WfoSamplerStudy.sampler`, normalized-space construction, `optuna.create_study` | Constructor/storage/space work versus proposal time; no extra study or seed |
| Proposal generation | [ObservedSampler `_call` and methods](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/wfo_study.py:21), `WfoSamplerStudy.suggest` | Per-method/trial/parameter spans for before/infer/relative/independent/after; retain existing `sampler_wall_seconds`, parameter-call counts and ask/tell digest |
| Trial wrapper | [optimize_params objective](/root/bobby/pool_alpha/quantbt/src/quantbt/walkforward.py:1868), stable key/seen-set, record/user-attr writes | Duplicate PRUNED path versus scored candidate; study/Optuna overhead outside the objective separately from nested scoring |
| Candidate generation | `_call_strategy_for_indices`, strategy validation/lifecycle/fingerprint/seed work | Strategy generation and lifecycle overhead versus market/request preparation; strategy dispatch is not an event callback |
| Scalar scoring | `_score_strategy_outputs_batch`, scorer `score_batch`/`__call__` | Payload construction, batch facade, per-row scalar calls, returned metric mapping |
| Target preparation | Backend `_use_rust_target_runtime`, `_rust_target_payload`; `NativeExecutionPreparationCache.prepare_market`, `prepare_template`, `direct_target_request`; probe function | Capability/probe, NumPy/pandas packing and request/cache signatures separate from actual execution |
| Actual native execution | `_Invocation.call` delegate invocation of `execute_typed` | Time only the delegate for this boundary; `_Invocation.call_native` includes capability/capsule work and `_native_observation` in `finally`, so its total is not native kernel time |
| Post-native work | Native capsule snapshot/parse; backend array access/adaptation, `compute_performance_metrics`, scalar `full_report` | Work capture/getters/copying and metric computation separate; scalar `full_report` copies an existing map |
| Selection/deployment | `_select_is_candidate_records`, post-search `evaluate_params`, `_select_oos_candidate_record`, stitching, scalar deployment scope / `_run_single` | IS-search objective work versus post-search IS/forward selection and one stitched final account |
| Research/output | Research-audit finalization, public result construction; post-call custody/hashes/readback | In-public retention cost versus diagnostic serialization/profile export after return |

`WfoSamplerStudy.metadata` already says `startup_adaptive_counts="not_exposed"`.
Do not label trials 0..9 as measured startup or equate COMPLETE count with TPE
history size. The locally read dependency is Optuna 4.8.0:
[TPESampler.sample_independent](/root/bobby/pool_alpha/quantbt/.venv/lib/python3.12/site-packages/optuna/samplers/_tpe/sampler.py:460)
uses COMPLETE **and PRUNED** history and actually branches to its random sampler
when below `_n_startup_trials`; otherwise it calls `_sample`. Thus the future
observer can record **actual branch entry** to RandomSampler `sample_independent`
versus `TPESampler._sample`, tagged with active trial/parameter, without calling
`_get_trials`, suggesting again or consuming RNG for instrumentation. Obtain
the actual delegate's constructor setting from pinned source/config, not the
metadata field's descriptive fallback. Empty `sample_relative` and bookkeeping
calls are separate phases, not adaptive proposals. If a pinned dependency arm
does not expose the same hooks, phase coverage is UNAVAILABLE, not guessed.

This local dependency read is not an old-arm dependency attestation. Pin each
arm's actual dependency closure before using these hooks; retain method-entry
counts and unmatched/residual phase coverage. For nested proposal methods,
derive exclusive totals by interval ownership, not subtraction of unrelated
wall-clock measurements. Export study total, objective inclusive time, sampler
delegate time and post-search selection time with overlap semantics explicit.
The existing `sampler_wall_seconds` is delegate time, not all optimizer time.

Keep wall time, worker CPU time and RSS distinct. A Python-observed native
delegate interval includes binding/scheduling overhead and is not Rust-internal
matching time. No native profiling build is proposed. The first full diagnostic
may include first-use Numba compilation/cache loading; label those call-graph
rows and do not compare its total with a historical warm median. Do not add
hidden warmup accounts to make the single profile look warm.

### Competing Hotspots And Valid Negative Evidence

The [helper result](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-16/MODE1_HELPER_DIAGNOSTIC_REPORT.md)
weighs exact helper deltas at about -0.352573 ms versus the historical +80.024641 ms.
This does not support blaming those funding/sealing helpers, and is not a
whole-call decomposition. Keep immutable bytes-backed sealing intact.

The [fixed-profile result](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-16/MODE1_SCORER_PROFILE_REPORT.md)
has six accounts with exact economic parity, but fixed signals and e182 native,
not the selected/stitched whole study. It finds small single native calls,
early metric work and a tradability Python loop, plus large first-use Numba
effects. No native slowdown or reporting rewrite was established.

The [zero-stale fast path](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-16/TRADABILITY_FAST_PATH_REPORT.md)
already removes that ordinary loop with source/oracle/helper parity. Reuse the
proof; do not optimize the same old loop again or forecast public savings by
multiplying helper medians. Remaining competitors include TPE/storage/user-attr
overhead, duplicate bookkeeping, 60 scalar request/probe/adaptation/reduction
paths, strategy lifecycle/index work, calendar/cache validation, research ledger
finalization and binary/dependency/first-use effects. Their ranking is UNMEASURED.

## 7. Minimum Calls Versus Work Slots

The retained/source-derived Mode1 shape is 16 attempts = 7 COMPLETE unique IS
candidates + 9 duplicate PRUNED attempts; top fraction .50 gives four selected
candidates. This is a forecast/input roster, not new telemetry:

- IS search: `7 * 4 = 28` scalar score tasks/accounts.
- Post-search selection: `4 * (4 IS + 4 forward) = 32` scalar accounts.
- Original stitched deployment: one independent full-4,096-bar final account.
- Expected role roster: 44 `candidate_is`, 16 `counterfactual_forward`, one
  `deployment`; 11 logical scoring batches, but 60 scalar score crossings plus
  one final crossing if every planned call completes on the intended route.
- Ordinary W0 source implies 60 score-generation entries plus four final-fold
  generation entries. This is a source-derived expectation, not an observed
  64-dispatch counter. Generation sharing/aliases must remain explicit if present.

Independently build/validate the expected roster from the frozen config/folds,
the actual retained proposal/effective-param/state records and selected-candidate
records, then compare against tasks declared before dispatch and against native
rows. Do not derive expected IDs solely from observed bridge/native records.
Preserve a pre-call intent for the 16 proposal slots and a task intent before
each dispatch; reconcile the realized proposal-dependent roster after return.
Unexpected candidate order/count, missing generations or output mismatch is a
HOLD, not permission to force the forecast counts or run extra trials.

| Proposed stage | Additional public calls | Proposal slots | Physical account treatment |
|---|---:|---:|---|
| This source sidecar | 0 | 0 | 0 executed |
| Later adapter/source/cold witnesses, exact-artifact zero-account surface/fixture checks | 0 | 0 | No finance; their separate costs still charged |
| D-CURRENT: whole-public diagnostic+census+output custody | 1 | 16 | Expected 61 original accounts, not 16; measure actual starts/progress, including failures |
| D-B0: conditional old-arm profile, not default roster | At most 1 | At most 16 | Another expected 61 only if old roster/route matches; old work authority may still be unavailable |
| Fresh fixed financial controls | 0 proposed | 0 | Reuse valid controls; any demonstrated invalidation needs a separately registered exact missing invocation |
| Qualified warm/cold timing | 0 in this proposal | 0 | Separate later admission; no diagnostic sample pooled into it |

For prospective capacity, without relying on reproducing seven unique proposals:
at most 16 distinct IS candidates, at most `ceil(16*.50)=8` selection candidates,
four folds and the existing no-alias/no-execution-reuse scalar route imply
`16*4 + 8*8 + 1 = 129` account-attempt slots per public call. This is a
**source-derived planning ceiling conditional on the pinned route**, not an
assertion that 129 starts occur or an allocation grant. Stop if config/route
invalidates the bound. Default one-call ceiling 129; both conditional calls
combined at most 258 slots/32 proposals. Actual failures can leave unknown
prefixes; no automatic replacement/retry is included.

For the CURRENT diagnostic, prospective `maximum_records=256` bounds each
existing collector. The unchanged W0 route has at most 128 scoring generations
plus four deployment generations, 129 logical tasks and 129 bridge records.
These are separate collector populations, not 390 entries in one source-span
list. Confirm these source bounds and metadata sizes in the cold lane; if an
unexpected owner/span invalidates them, stop rather than raise the cap at runtime.
The ledger's expanded work-unit/output size needs its own bound.

Only consider D-B0 after the current profile identifies a concrete ambiguous
phase whose old full-path behavior cannot be resolved from retained evidence.
Record that question and the exact old source/dependencies/output hooks before
opening it. Skip it for mere old capability absence, noisy one-shot wall time,
or a desire for more samples. Prefer B0 because the unresolved historical
regression comparison is against B0; ENTRY is not a third diagnostic slot.
Even D-B0/CURRENT profiles cannot retroactively prove the historical B2 cause.
An optional B0 profile must use its own pinned Python output boundaries, such
as the original `_rust_target_payload` return and scalar runner returns, with
once-only delegation and original typed owners. It cannot rely on CURRENT's
`_Invocation` class or transplant its capture modules. Qualify those old-arm
observer/output hooks cold first; if unavailable, keep that profile held.

## 8. Complete Output And Account Custody Gates

The old worker saves financial field digests and selected WFO lineage, then
deletes the result. That is useful existing evidence, **not complete result
custody**. A new diagnostic must preserve the original returned account and
every produced scalar result/native compact account in the same pass:

1. Reuse the original-owner observer pattern in
   [legacy167_target_public_controls.py](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/legacy167_target_public_controls.py:79)
   around `_Invocation.call`, preserving delegate return/raise and restoring
   observers in `finally`. Bind each native output to its bridge/task/request
   before adaptation. Do not retain only the last owner or use a one-owner
   tiny-control assertion for a 61-account run.
2. Retain complete scalar fields (`final_equity`, positions, all metrics,
   liquidation, metadata) at the existing scalar runner return, all scorer
   metric rows and trial/candidate/fold/selection records, plus the original
   full public `BacktestResultV2` declared fields. Native account arrays must
   come from the original owners, not reconstructed equity or final metrics.
3. Preserve the graph: endpoint assigns `wf_result.backtest_result = result`
   and `result.metadata["walk_forward_result"] = wf_result`. Generic recursive
   `asdict`/`wire`/`public_value(result)` cannot serialize this cycle losslessly.
   Use explicit versioned object/account IDs and back-reference records, with
   a complete declared-field roster. Reference the original deployment packet,
   never a replayed account. The existing
   [public projection back-reference pattern](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/carry167_public_projection.py:102)
   is useful design evidence, but its financial-window sink/account assumptions
   are not a qualified Mode1 adapter and must not be invoked as a new Carry lane.
4. Preserve every research artifact table/chunk, manifests, runtime/financial
   payload and all public metadata, not just `research_audit.metadata()` or
   selected legacy tables. Use
   [ResearchAuditArtifactV1.table_names/chunks](/root/bobby/pool_alpha/quantbt/src/quantbt/core/research_audit_artifact.py:71)
   and explicit typed field adapters; preserve DataFrame/index/dtype/null/nonfinite
   semantics, references and unavailable compact-retention audit fields.
   Compact does not authorize inventing a full order/fill audit or rerunning it.
5. Reuse [limited165 packets](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/limited165/packets.py)
   for each original native owner, with original exception/failure custody and
   complete readback. Its direct-object/tiny-output proof does not cover the
   whole cyclic public WFO/research graph. Qualify that missing projection cold
   first; unknown types/getter failures/overflow remain explicit failure.
6. Publish create-only output/index/failure records before economic assertions;
   never truncate, silently drop fields or let a serializer replace an original
   financial exception. Preserve native COMPLETE/public FAILED independently.
   Original owners available on exceptions remain in custody, not retried.

Prefer post-call persistence of bounded original-owner references so evidence
I/O is not disguised as native execution. Bound the whole retained owner set
before entry, not merely each packet; do not keep an unbounded owner list.
If admitted streaming custody is necessary inside the diagnostic public call,
record those exact I/O intervals and the changed diagnostic timing scope.
Do not subtract that instrumented total into a qualified latency observation.

Unchanged caps are 256 arrays / 256 KiB header / 4 MiB per native packet,
256 KiB financial JSON and 2 MiB public JSON absent an exact applicable waiver.
The old worker's 64 MiB logical retained-result guard is not a waiver for those
wire caps. The tiny exact-wheel controls' measured maxima are not a source
bound for this WFO call. Even the 61-account expectation at 4 MiB each is
244 MiB of raw packet allowance before indexes/headers/duplicate custody;
the 129-slot ceiling is 516 MiB before those additions. Neither figure is an
observed output size or the total writer reserve. A full retention/RSS/output
forecast or a separately admitted bounded lossless chunk/reference contract
must precede entry; do not silently fit it into the initial 256 MiB allowance.
This is Mode1 admission work only, not a new forecast of the main Carry queue.

## 9. Reuse, Cold Witnesses And Later Timing

| Existing proof | Reuse scope; not a replacement claim |
|---|---|
| [Legacy whole-work source index](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-16/legacy_whole_work_join_result.json) | 552 executed source nodes/architecture, including 24 neutral planner, 9 scalar delegation and 56 new reconciliation witnesses plus 463 existing regressions. No actual full-public/native/timing run. Preserve lane01 FAIL. |
| [Exact target public proof](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-16/LEGACY_TARGET_PUBLIC_REPORT.md) | 1913 wheel/extension/source/marker/surface and eight tiny direct/shared/prepared/public/default/error controls; 502 tests and separately reused 694 Rust executions. Not whole Mode1 or current installed-core proof. Default-disabled/static rows stay unavailable. |
| [Legacy native bridge proof](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-16/LEGACY_NATIVE_BRIDGE_REPORT.md) | Once-only crossing/capsule/error custody source witnesses, 1,414 executed nodes. Authored owner tests do not authenticate a different native wheel. |
| [Helper diagnostic](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-16/MODE1_HELPER_DIAGNOSTIC_REPORT.md) | Exact helper outputs/source comparison and limited negative attribution; preserve writer failure/incomplete mask attempt, no helper reruns proposed. |
| [Six fixed scorer profiles](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-16/MODE1_SCORER_PROFILE_REPORT.md) | Original IS365/forward184/final4096 account parity and function reachability on B0/e182; not current 1913 full study, not selected signal, not current timing. |
| [Tradability proof](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-16/TRADABILITY_FAST_PATH_REPORT.md) | 132 pure oracle nodes and helper parity on the exact changed source. No affected whole-public performance certificate. |
| N04 raw calls/manifest/statistics | Preserve all 84 Mode1 calls and original economic/contract/lineage hashes and verdicts. Reuse source/artifact proofs only where exact; do not relabel old timings as fresh current pairs. |

Before any later source implementation, re-pin the affected closure and follow
[16.7](/root/bobby/pool_alpha/quantbt/upgrade/implement.md:50920) and its detailed
guide. Keep changes to a small opt-in measurement adapter/worker and focused
tests; the current core/native capture contracts already cover the intended
owner. No production optimization or native rebuild is implied by this map.

Add authored, zero-account witnesses to the existing
[worker tests](/root/bobby/pool_alpha/quantbt/tests/tools/test_night167_worker.py),
[benchmark tests](/root/bobby/pool_alpha/quantbt/tests/tools/test_night167_benchmark.py),
[ledger tests](/root/bobby/pool_alpha/quantbt/tests/q12116/test_legacy_work_ledger.py)
and [lineage wiring tests](/root/bobby/pool_alpha/quantbt/tests/q12116/test_wfo_lineage_wiring.py),
reusing [scalar deployment fixtures](/root/bobby/pool_alpha/quantbt/tests/q12116/test_scalar_deployment_lineage.py),
[bridge wiring fixtures](/root/bobby/pool_alpha/quantbt/tests/q12116/test_legacy_bridge_wiring.py)
and [native bridge fixtures](/root/bobby/pool_alpha/quantbt/tests/q12116/test_legacy_native_bridge.py),
or a narrow adjacent adapter test module:

- Unchanged callable/config/hash schemas; capture closed before reduction;
  disabled adapter never probes new capability; no hidden warmup or retry.
- Six-field strict statuses: N/A versus measured zero versus absent old null;
  definition/applicability/coverage mismatch, wrong producer/artifact reference.
- Missing/duplicate/foreign/unfinished leaves; shared generation with all
  consumers; native input/output permutation; unobserved planner tail; aggregate
  overflow; deliberate removal of one planned task rejected independently.
- Pre-native failure, received failed prefix, queued cancel, native COMPLETE /
  adapter FAILED and output-getter error preserve original exception and owner.
- Sampling spans add no suggestions/history reads/RNG draws; nested delegation
  counted once; actual startup/adaptive branch markers versus unexposed status;
  ask/tell/params/objectives/pruned order unchanged with authored delegates.
- Full public/WFO cyclic graph and research chunks round-trip with explicit
  back-references, unknown fields rejected, caps/overflow retained, no array
  truncation; custody failure never opens another public invocation.

No tests above were run by this sidecar. Reuse existing witness receipts where
exact, and execute only the affected missing source/cold nodes under a new
admission, not the entire legacy matrix to refresh timestamps.

For a later qualified campaign, preserve
[night167_statistics.py](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/night167_statistics.py):
3 warmups/20 ordered warm/5 fresh-process cold per admitted arm, fixed
alternation, paired nonwrapping block size 4, 16,384 PCG64 draws/seed 731,
linear quantiles and two-sided 95% per-cell CIs; quantile ratios, no trimming
or post-outcome repeats. Limits remain p50 point/upper CI <=1.05,
p95 point/upper CI <=1.10, max RSS <=1.10, with complete same-work support.
Profiling/original-owner qualification observers are off in those samples;
any retained opt-in census overhead/scope must be registered consistently.
Do not attach one diagnostic's work counts to all later samples as if observed.

The original warm scope is `case.call`; fixture/import and post-call evidence
costs are separate. Fresh-process cold is process start through first sample,
including fixture/evidence; do not substitute `wall_ns` for that cold quantity.
Preserve setup, public-call, capture-close, ledger, result-hash/custody/readback,
profile export, total command and process-to-sample costs independently.

Absent an exact supported B0/ENTRY producer, the correct overall disposition
remains INCONCLUSIVE/unsupported work comparison even if current latency meets
its point threshold. Resolve the supported-claim/owner disposition before
spending on a new 84-call campaign; no threshold relaxation or artifact backport.

## 10. Concrete Next Action And Open Gates

**Next action:** the main owner may register a separate source/cold-only lane
for the narrow status-aware whole-public measurement/output adapter described
in sections 5, 6 and 8. Its first deliverable is a closed field/type/reference
roster, independent planner expectation, source/dependency/artifact manifest
and zero-account witness results, followed by a proposed D-CURRENT intent for
one exact factory call. That intent is not authorized by this document.

| Gate | What is still missing |
|---|---|
| Source consumer | No implemented/qualified opt-in six-status measurement envelope, independent full roster comparison or status-aware matched reducer |
| Sampling/time | No measured full-path phase distribution, actual startup/adaptive coverage, exclusive/residual attribution or whole-call cause; local dependency hooks need future exact-arm qualification |
| Complete output | No Mode1 whole cyclic public/WFO/research-graph projection/readback, all-scalar/original-owner custody proof or whole-set bound; tiny controls and financial hashes are narrower |
| CURRENT artifact | Fresh admitted isolated 1913 staging/origin/capability handshake and actual whole-public join to the current source; no installed final-core certificate |
| Old arms | B0/ENTRY actual-work capability unestablished/unavailable; ENTRY complete source-restoration availability unproved; no old-arm counter backfill |
| Census | Actual CURRENT candidate/deployment/generation/bridge/native-start/scoring-progress census absent; forecast 61 is not a certificate |
| Accounting | Full same-pass financial/output/selection parity against retained obligations, not merely matching six totals; complete on/off full-factory parity is not proven by one captured call |
| Admission | New finite source/runtime clocks, source seal, maximum-record/output/whole-retention/RSS/time budgets, exclusive worker ownership, failure debit, output custody and protected cleanup inventory before later execution |
| Performance | Historical latency regression/overall INCONCLUSIVE unchanged; no fresh qualified timing roster or accepted supported disposition supplied here |

Reuse existing measured controls for a conservative Mode1-only forecast and
include first-use, profiling, capture and output costs; no unmeasured universal
timeout or helper-to-study extrapolation. Later runtime admission must retain
one financial worker/one numeric thread, source RSS <=512 MiB/native work <=2 GiB,
available RAM >=512 MiB and disk >=5 GiB plus the admitted whole peak. All
guarded failures and uncertainty remain in the continuing work/resource ledger.
This sidecar does not inspect or alter active processes or perform that cleanup.

The [remaining-route reconciliation](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-16/LEGACY_REMAINING_ROUTE_RECONCILIATION.md)
still governs other legacy producers, affected measurements and final handoff.
This document closes only its read-only design assignment, not other owners,
resource soak, current full Carry or 16.8 source/artifact/installed acceptance.
No CI/push/release/publication authority is added.

## Appendix: Bounded Source Observations

These hashes were read from individual source/metadata files during this
sidecar. They are not a full package inventory, binary verification, frozen
execution seal or an assertion that the main agent's whole tree is unchanged.
Re-pin dependencies and affected files before any later admission.

| File | SHA256 |
|---|---|
| [night167_worker.py](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/night167_worker.py) | `ed13a9e0516ceeb42742731f577109b8ec2a5df445a5b3affb07b1d8e05479f6` |
| [night167_benchmark.py](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/night167_benchmark.py) | `5b76e419b1599460807688dd7957a06b3adf4d49134277398244cbfa51f71e11` |
| [night167_statistics.py](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/night167_statistics.py) | `6b99bf27f562aa90fa9a76ccd7f7956bb05a4563124ce9481a87578b8e287824` |
| [public15_cases.py](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/public15_cases.py) | `212075a1eca08ad59da4c89c483b7d075238c8e9c97bcc57e414feee40c4b287` |
| [public matrix](/root/bobby/pool_alpha/quantbt/benchmarks/native_event/benchmark_phase77_1_public_matrix.py) | `4a102216489695f8bc7a343737785a3f109cb3ec90b5e63206799143568fcb1e` |
| [endpoint.py](/root/bobby/pool_alpha/quantbt/src/quantbt/endpoint.py) | `84a05be2ad7d3b338f7090bffbd53549793f839126b5c31340f27c6081cb9686` |
| [walkforward.py](/root/bobby/pool_alpha/quantbt/src/quantbt/walkforward.py) | `cf3b8eb0d660f96954c8dea0b1325fc152a1e0ede0b7a99eccfd38e4754221af` |
| [native_vectorized.py](/root/bobby/pool_alpha/quantbt/src/quantbt/backends/native_vectorized.py) | `b327a75a1d5ffe4246de6d6915d2b982f8c5110d021f11dfc17557eab4fcd7ad` |
| [preprocessor.py](/root/bobby/pool_alpha/quantbt/src/quantbt/core/preprocessor.py) | `1ebd308e842c899fe0455c6bdb4d4fa232151fc8b93c6c529e23a6e450ab6934` |
| [core/results.py](/root/bobby/pool_alpha/quantbt/src/quantbt/core/results.py) | `0637e164d32ea303da22e07a2a609a810e8cad6834eacc1ec3fee002686588d5` |
| [work_capture.py](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/work_capture.py) | `8d918814ec6e257a8c08fe1bd04f2c9c881849bfef5457027bf6c6a9754745e7` |
| [source_work_plan.py](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/source_work_plan.py) | `996322a30a684c50f1c56eebe237f86a88a73212ceedf50cd1c6a358edb24fb5` |
| [legacy_work_ledger.py](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/legacy_work_ledger.py) | `ec19576f5fc11790412841d2b48dfc2cf35f33b4ea66d2030cb18b2d437bada9` |
| [legacy_work_capture.py](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/legacy_work_capture.py) | `2ecc35d956b561410c7f748e13402e46a20d753f1d78df1eb521bfcf194d23af` |
| [legacy_native_bridge.py](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/legacy_native_bridge.py) | `821bcae965642310d466d4f128e8e8b70f8fb2ae89d1375b6adcfaa1b23b2d07` |
| [legacy_native_work.py](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/legacy_native_work.py) | `3b2e4e18ae2849f80e3483af678239f114907e1092be6a37883c4673501cd326` |
| [wfo_work_lineage.py](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/wfo_work_lineage.py) | `7b3c4bbd4a8034f06debff5d7d727b84db024818f07c63df3e14f44020aaf136` |
| [work_telemetry.py](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/work_telemetry.py) | `72a89e9691c13cec0ae844b3710672b1e2c928599faa8715697500bc31c5aff8` |
| [wfo_study.py](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/wfo_study.py) | `05823cf9f4ba2d9a7befc5b7e17d0a12a5c57cb89714b3a557309345a83b7637` |
| [local Optuna TPE source](/root/bobby/pool_alpha/quantbt/.venv/lib/python3.12/site-packages/optuna/samplers/_tpe/sampler.py) | `e679c8dcf0af6cc85b70a31154b84c25f0f505ec8a574d2e475797fb78ea051d` |
| [local Optuna version source](/root/bobby/pool_alpha/quantbt/.venv/lib/python3.12/site-packages/optuna/version.py) | `36cbcd7f29be2ca87292591a66efa2c3396f70859475b771c6096944c842d535` |

All sidecar reading/writing is source/design cost, separate from financial
latency or optimizer work. No existing resource ledger was edited. The owner
can attach this document and tool-command custody to the continuing ledger;
the sidecar's entire shell-command ceiling is 30 seconds and document ceiling
256 KiB, not a new financial/runtime allowance.
