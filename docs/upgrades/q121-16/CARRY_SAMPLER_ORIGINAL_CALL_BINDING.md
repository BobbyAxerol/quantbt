# Carry Study 27: Original Call Binding

Source-only sidecar, 16 November 2026 UTC, under
[CARRY_SAMPLER_PREFIX_REPLAY_ADMISSION.md](CARRY_SAMPLER_PREFIX_REPLAY_ADMISSION.md)
and the owner's bounded request. Read repository AGENTS.md and admission.
No project imports/execution, tests/replay, finance/build, network or Git
commands. No original journal/blob or generated census reads. No commit.

Exact path bases used below:
- C = /root/bobby/pool_alpha/quantbt
- W = C/upgrade/local/q121-16-7-owner-followup
- R = C/.maturin/q121-16-7/attempt-001/carry-full-runtime-01
- O = C/.venv/lib/python3.12/site-packages/optuna

## Concrete Recipe

**Suggestion order: funding_lookback, then entry_bps.
Study 27 seed: 27000812, NOT base seed 731.**
The actual branch is no-bridge/default SamplerConfig, resulting in
TPESampler(seed=27000812), with logging_completed as its original callback.

For main's metadata-only implementation, not executed here:

```python
param_ranges = {
    "funding_lookback": (3, 60, 3),
    "entry_bps": (0.0, 2.0, 0.1),
}
study_seed = (731 + 27 * 1_000_003) % 2**32  # 27000812
sampler = optuna.samplers.TPESampler(seed=study_seed)
# Original: fresh study, direction="maximize", pruner=DuplicatePruner().
# Each trial suggests in precisely this order:
funding_lookback = trial.suggest_int("funding_lookback", 3, 60, step=3)
entry_bps = trial.suggest_float("entry_bps", 0.0, 2.0, step=0.1)
```

Distributions are IntDistribution(3,60,step=3,log=False) and
FloatDistribution(0.0,2.0,step=0.1,log=False). No fixed override, categorical
conversion, sorted-key suggestion order, enqueue, warm start or fold26 state
reuse. stable_params_key sorts keys ONLY for duplicate identity.

Latest owner scope: replay only 112 terminal attempts, trials 0--111, then stop.
**Do not ask/suggest trial112.** Its BEFORE_ORIGINAL_SAMPLING intent has
params=null, with no pending parameter witness. Counts/schema are owner-supplied; no census read here.

## Actual Original Call Chain

Source references below are C-relative; all 16 cited QuantBT source files
were individually hash-matched to R/seal.json source_pins.

1. R/commands/study-carry-mode4/entry.json records exactly:
   C/.venv/bin/python -B -m tools.q121_runtime.carry167_full_lane
   runtime worker study-carry-mode4.
    tools/q121_runtime/carry167_full_lane.py:326--332 dispatches worker;
   carry167_full_worker.py:53--56 calls carry167_coordinator.run.
2. carry167_coordinator.py:192--200 takes sealed supplement_encoding
   native_refs_v1, actual_ops and actual_inputs. Lines 130--133 enter
   actual-work capture, record_study and capture_meta, then call
   endpoint.backtest(data=inputs.frame, param_ranges=ops.param_ranges,
   meta_history=history).
3. carry167_coordinator_bindings.py:10--18 calls
   wfo163_study.make_endpoint("carry","mode4",facts,
   preserve_undefined_oos=True). Lines 66--92 import and forward
   examples.q121_public_carry.PARAM_RANGES. Its ordered literal is at
   examples/q121_public_carry.py:13:
   {"funding_lookback":(3,60,3),"entry_bps":(0.,2.,.1)}.
4. tools/q121_runtime/wfo163_study.py:54--70 explicitly replaces
   optuna_trials=128, random_seed=731, optuna_early_stopping=None,
   sampler_config=None, sampler_warm_start=(), mode_4_is_only_robust and
   per_fold_causal. Base factory examples/q121_public_carry.py:45--63 uses
   medoid, is_subperiods=1, use_scalar_trial_scoring=False and
   metadata deterministic_is_shard_reuse=no_rng_v1,
   financial_undefined_is_policy=prune_undefined_v1. Wrapper adds
   research_retention=full_trial_ledger, financial_retention=score and
   financial_undefined_oos_policy=preserve_undefined_v1.
5. src/quantbt/endpoint.py:2218--2223 supplies absent parameter_constraints,
   result_constraints and mode5_calibration as None.
   Lines 2531 and 4011--4016 forward param_ranges unchanged into engine.run.
   Line 2102 installs compact_trial_ledger=True.
6. src/quantbt/walkforward.py:1644--1650 derives a seed per fold.
   Lines 1687--1694 pass folds=[fold], random_seed=fold_seed,
   study_id=int(fold.fold_id), evaluate_oos_candidates=False for
   per_fold_causal. _derive_fold_seed at 5332--5334 is
   (int(base_seed)+int(fold_id)*1_000_003) % 2**32.
   Each optimize_params call creates its own records, seen_params, sampler
   and study. Coordinator validates fold IDs 0--27 at :55--60.
7. walkforward.py:5665--5666 forwards _sample_params to
   src/quantbt/optimization/space.py. Its :57--76 iterates
   dict(param_ranges).items() in insertion order; :37--44 chooses integer
   versus stepped-float suggestion from the numeric tuples.

## Sampler And Control Flags

walkforward.py:1175--1190 and :1898--1907 activate WfoSamplerStudy only for
explicit sampler config/warm start, feasible_support_projection_v1,
constraints or Mapping-valued specs. None applies: medoid, tuple ranges,
no constraints, no sampler config/warm start. Thus bridge=None: no
ObservedSampler, bridge enqueue or bridge attrs. Importing logging_completed
from wfo_study does NOT enable a bridge.

walkforward.py:2002--2020 constructs:
build_sampler(SamplerConfig(), seed=study_seed,
search_space=param_ranges, objective_count=1), DuplicatePruner(), then
optuna.create_study(direction="maximize",sampler=sampler,pruner=pruner).
Storage/name omitted, load_if_exists=False (O/study/study.py:1178--1187).
Not the unrelated OptunaOptimizer/OptimizationConfig branch.

src/quantbt/optimization/config.py:67--95 defaults SamplerConfig to
name="tpe", kwargs={}, constraint_mode="sampler", mixed_space_policy="reject",
sobol_policy="legacy_v1". optimization/samplers.py:46--64 adds seed;
:87--93 passes only seed to TPESampler. No multivariate/group recipe or
constraints_func injection.

Pinned Optuna 4.8.0 constructor, O/samplers/_tpe/sampler.py:305--359:
consider_prior=True, prior_weight=1.0, consider_magic_clip=True,
consider_endpoints=False, n_startup_trials=10, n_ei_candidates=24,
gamma=default_gamma, weights=default_weights, multivariate=False, group=False,
warn_independent_sampling=True, constant_liar=False, constraints_func=None,
categorical_distance_func=None (stored as {}). Two independent RNG owners
are _rng=LazyRandomState(seed) and _random_sampler=RandomSampler(seed=seed)
at :348--349. No broader TPE transition audit was repeated.

DuplicatePruner (walkforward.py:931--942) has trial_params=set(), but this
objective does not call trial.report/should_prune. Actual duplicate handling
uses separate seen_params at :1891--1942: after both suggestions compute
space.stable_params_key, raise TrialPruned("duplicate parameter set") if
already seen, otherwise add BEFORE evaluation. Keep both trackers distinct;
do not populate pruner.trial_params as though prune() were called.
Stable key is sorted compact JSON (optimization/space.py:79--82).

financial_undefined_is_policy=prune_undefined_v1 makes
completion_safe_logging=True despite bridge=None (:2008--2012), so
callbacks=[logging_completed]. No EarlyStoppingCallback:
optuna_early_stopping=None. Original optimize kwargs are n_trials=128,
callbacks=that list, show_progress_bar=False.
O/study/study.py:388--398 omitted defaults: n_jobs=1, timeout=None, catch=(),
gc_after_trial=False. Recorder enforces n_jobs=1.
O/study/_optimize.py:67--76 uses reseed_sampler_rng=False in the serial branch.

## Standalone Callback Closure

Source-extract these exact dependencies, without importing QuantBT modules:
- src/quantbt/optimization/wfo_study.py:393--402: logging_completed.
- src/quantbt/optimization/constraints.py:19--22: constraints_from_trial.
- constraints.py:8: CONSTRAINTS_USER_ATTR="quantbt_constraints".
- Bind optuna to pinned Optuna. wfo_study.py:11,15 contain original imports.
  constraints_from_trial otherwise needs only builtins.
  set_trial_constraints is imported alongside the helper but is NOT called
  by logging_completed and is not required in its extraction closure.

```python
CONSTRAINTS_USER_ATTR = "quantbt_constraints"

def constraints_from_trial(frozen_trial):
    return tuple(float(value) for value in
                 frozen_trial.user_attrs.get(CONSTRAINTS_USER_ATTR, ()))

def logging_completed(study, trial):
    if trial.state == optuna.trial.TrialState.COMPLETE and any(
        all(v <= 0 for v in constraints_from_trial(t))
        for t in study.get_trials(
            deepcopy=False, states=(optuna.trial.TrialState.COMPLETE,)
        )
    ):
        previous = study.user_attrs.get("previous_best_value")
        if previous != study.best_value:
            study.set_user_attr("previous_best_value", study.best_value)
```

No-bridge Carry does not set quantbt_constraints. Missing key returns (),
all(()) is True, and the just-completed trial provides a COMPLETE candidate.
Thus COMPLETE executes the best-value comparison; PRUNED/FAIL short-circuit.
Preserve the actual any/all scan and float conversions if constraints are
present; do not replace this with a sampler constraints_func.
It changes STUDY user_attrs["previous_best_value"], not trial attrs or RNG.
Run after terminal observation/tell, before the next ask.

## Wrapper State And Frontier

tools/q121_runtime/carry167_study_capture.py:311--365 installs locked temporary
wrappers on financial runtime/invocation methods, engine.optimize_params and
Study.optimize, restoring them by identity. engine_call :222--256 records
bound arguments in _STUDY but delegates original args/kwargs unchanged.
optimize_call :258--308 increments recorder proposal_count, writes intent
BEFORE original objective sampling, then records objective return/raise.
It replaces callbacks with completion: original callbacks first, terminal
capture in finally (:292--307). logging_completed therefore runs BEFORE
proposal_terminal serialization.

Terminal capture reads metadata, without Optuna attr writes or RNG draws.
Recorder/writer counters, ContextVars, patched global methods and
failed/poisoned flags DO change; custody failures can terminate execution.
These wrappers are not literally state-free.

Actual-work capture (optimization/work_capture.py:338--367) owns context state,
with lineage=True, native binding and maximum_records=100000 from
carry167_coordinator_bindings.py:77--79.
capture_meta (carry167_study_provenance.py:296--312,386--420) delegates
begin_fold/select/observe/finalize unchanged while tracking stages/snapshots
and enforcing clock/custody checks. Neither inspected wrapper installs a
sampler, changes ranges/kwargs, enqueues trials or reseeds TPE.
Native/account/model state remains outside this sampler-only binding.

Main must preserve actual terminal states, attrs and float/distribution bits.
A rejected-record -inf is NOT an Optuna objective return: duplicate and
undefined-measurement outcomes are PRUNED, not synthetic scores.
Financial undefined handling writes financial_undefined_measurement plus
qms_rejection_reason (walkforward.py:1911--1921,1965--1972).
compact_ledger=True skips optional fold_metrics/params/mean_* trial attrs
at :1992--1999.

Influential limitations:
- Main alone authenticates/reconciles its 112 terminal records, exact order,
  bits/attrs and duplicates. No census or replay was inspected here.
- Pending112 intent with params=null cannot locate the killed process's
  eventual RNG position, sampled params or objective/terminal progress.
  Stop after trial111, without trial112 ask/suggest.
- Matching source/launch metadata does not independently establish every
  ambient mutation or uniquely recover killed RNG objects. A matching
  proposal sequence is necessary, not original hidden-state equivalence,
  model/history hydration or a full-WFO certificate.
- W is a later worktree, not the original import root. Bind extracted source
  to the C/original hashes below, not silently to changed W defaults.

No initializer, parameter-order or callback dependency remained unidentified
in the inspected original branch; original-state equivalence stays conditional.

## Exact Hashes

Full-file SHA-256 matched individually to original seal source_pins (16
QuantBT files) or pins (3 Optuna files). No whole-tree census was done.

| C-relative source (O explicitly marked) | SHA-256 |
|---|---|
| tools/q121_runtime/carry167_full_lane.py | 039b50199929953a1a059766f256e91bdc3227645aa6aeac4148045492544c1e |
| tools/q121_runtime/carry167_full_worker.py | 179e8e373dda3604093039eaee831007b751e5fce61bdf227b1fdc28c486dce9 |
| tools/q121_runtime/carry167_coordinator.py | 4831b549db9cc2a0d08dbbe0fc06d28f8ea7eb14dad77e38d5a592faf8712952 |
| tools/q121_runtime/carry167_coordinator_bindings.py | 63d2618f6afd3a5c0654bd4bc120562fd6048230c69c49fd8c6106955ce4d1a7 |
| tools/q121_runtime/wfo163_study.py | 6491716c36ef32b1e497647046a764a54ed03aff80c931d5a3cc9924c13cd21d |
| examples/q121_public_carry.py | fd33931e1ca3ab0042bcebea3f2aa32f8cd2723893b119cca768a51b1099ba87 |
| src/quantbt/endpoint.py | 84a05be2ad7d3b338f7090bffbd53549793f839126b5c31340f27c6081cb9686 |
| src/quantbt/walkforward.py | cf3b8eb0d660f96954c8dea0b1325fc152a1e0ede0b7a99eccfd38e4754221af |
| src/quantbt/optimization/config.py | ddd2f83d81be71596b27387a602f3e7e5f1e0df4f2437158c5ce8c8e3b75fb28 |
| src/quantbt/optimization/samplers.py | 620b6a9f1ca8c48e39962a604b3fe4da791051d13d66be78b28c5449d6eaceac |
| src/quantbt/optimization/space.py | f19c93bda0025fdd5fb948e387b50686c56f396dd255dc7a64db29e975fc2df3 |
| src/quantbt/optimization/wfo_study.py | 05823cf9f4ba2d9a7befc5b7e17d0a12a5c57cb89714b3a557309345a83b7637 |
| src/quantbt/optimization/constraints.py | 20102f6c672040b8a58f290a4c9ecb3116622b24b54ec9c2787085f3700762df |
| src/quantbt/optimization/work_capture.py | 8d918814ec6e257a8c08fe1bd04f2c9c881849bfef5457027bf6c6a9754745e7 |
| tools/q121_runtime/carry167_study_capture.py | a318a7d1b8105ac5893a1bb44d8cc370f3daaf6e7da3098dc64f9ef0b8fdd455 |
| tools/q121_runtime/carry167_study_provenance.py | 1576214166f354c8d005bb33f6542f9cbaa5f1467c56dbf8a345578475053c01 |
| O/samplers/_tpe/sampler.py | e679c8dcf0af6cc85b70a31154b84c25f0f505ec8a574d2e475797fb78ea051d |
| O/study/study.py | 9376f6a4b0cdee99d15b784750308b33c796380487a8ae9f12be159b222fa747 |
| O/study/_optimize.py | ad1b5b8e88f4f04a17924f0f01cf81035f27152d51053cf7cf13e8982b89adc2 |

Original metadata SHA-256:
- R/seal.json: 698aa1e6cee9d92d93f18acb0230999563bba1f17a2f7402ebbf1c82411c58db
- R/commands/study-carry-mode4/entry.json:
  42bbe55f064acfb1dfe407f9226dc96ce2b4c5c2d9ec6d6dc6238b80e8806f4f

Original seal: Optuna 4.8.0, NumPy 2.2.6, Python 3.12.13, GCC 11.4.0,
resolved interpreter /usr/bin/python3.12. No fresh runtime probe.
PYTHONPATH=R/scratch/import:C/src:C; numeric thread controls=1,
PYTHONDONTWRITEBYTECODE=1, PYTHONNOUSERSITE=1.
Producer revision:
ee0b29c43e09e7c361d0cbd325e4720ea6ab0b119d1a53c3936f74aac94d7b56.
Run ID q121-16-7-current-carry-20261116-01.
Original receipt remains FAIL_RETAINED/-15, source_unchanged=true.

## Sidecar Meter

Inspection checkpoint: 57 exec_command starts, 3 session-output polls.
349009 UTF-8 stdout bytes, counting ALL source, metadata/listings and errors,
conservatively bounds exported source against 524288 B.
Tool-reported command/poll wall_seconds sum: 3.934278304 s against 60 s.
This excludes thinking and orchestration; it is not end-to-end elapsed time.
Start 20:41:37 UTC; source-complete writing followed the 20:46:03 clock check.

Disclosures: jq unavailable; standard Perl JSON::PP read only seal metadata.
An over-broad source rg was outer-display-truncated; an endpoint rg lost one
display token at its own cap. Their full returned stdout bytes were charged;
relevant branches were reread in targeted excerpts. No conclusion relies on
omitted text. An 89581 B source-pin key listing was charged in full; no
journal/blob census. No failed evidence deleted.
Three in-memory size guards rejected drafts before apply_patch; no files changed.

Sole changed path: C/docs/upgrades/q121-16/CARRY_SAMPLER_ORIGINAL_CALL_BINDING.md.
Report limit: 16384 B. Final own-output verification/closed meter follows.

Closed inspection/readback meter: 58 command starts + 3 polls; 364954 B
stdout / 524288 B; tool-reported wall 3.934294685 s / 60 s.
Own-output readback: exact authored 15945 B, PASS; no truncation.
This final bookkeeping-only appendix was added by apply_patch; no more commands.
