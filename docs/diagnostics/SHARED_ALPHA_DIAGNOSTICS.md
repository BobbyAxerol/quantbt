# Shared Alpha Diagnostics

For completed WFO decision consistency and R/Q, use the separate additive
[fold decision report](FOLD_DECISION_REPORTS.md). It reads original observations
without treating post-WFO outcomes as earlier pre-search evidence. Full-set
Mode 5 decisions keep their distinct full-development permissions and scope.

## Scope

`quantbt.diagnostics` is an opt-in pre-search module, independent of WFO mode,
schedule, financial route and meta activation. It analyzes retained candidate
observations and existing source-bound analyses. It does not fetch data, call
a strategy, optimize, fit Ridge, choose an executed parameter dictionary or
change the account engine. This is feature-branch source functionality, not a
claim that an already published wheel contains it.

The owner-approved [scope](../../upgrade/implement.md#shared-alpha-diagnostics)
reuses Mode 5 geometry/statistics and QMS sampler/access contracts. Existing
`tools.mode5_geometry` and `tools.mode5_diagnostics` imports retain compatibility;
they reference the same packaged owners, not copied mathematical implementations.
The historical `mode5` names on source/access/metric owners do not impose Mode 5
on callers. This change does not expand the public meta capability matrix.

## Workflow

1. Define the effective parameter schema, alpha/market/economics/route identity,
   metric names/units/direction, generation method and activity definition.
2. Declare a permitted development manifest, exact cutoff and evidence readiness.
3. Use the existing financial endpoint/evaluator to produce observations. Missing
   values are null; failed/pruned observations are not sentinel bad performance.
4. Analyze existing observations once, reusing the shared geometry reducers.
5. Inspect coverage, branch-local associations, activity, optional local/regime/
   factor evidence and sampler compatibility. Supply a traceable recipe shortlist
   with rationale, hypothesis/comparison status and explicitly missing evidence.
6. Record a researcher choice with a reason, then separately freeze/apply the
   corresponding optimization config. A report choice does not start a run.

Run the [synthetic example](../../examples/shared_alpha_diagnostics.py):

```bash
PYTHONPATH=src .venv/bin/python -m examples.shared_alpha_diagnostics
```

```python
from quantbt import AlphaDiagnostics, DiagnosticContext, DiagnosticObservation
from quantbt.diagnostics import AccessPolicy, AccessWitness, DiagnosticNeeds, compile_plan

# Context, access and rows come from the declared pre-search evidence contract.
diagnostics = AlphaDiagnostics(param_ranges, context=context, access=access)
report = diagnostics.analyze(rows, advice=recipe_options)
payload = report.to_dict()
text = report.to_markdown()

# Optional label; this only declares retention, not engine or meta support.
plan = compile_plan(DiagnosticNeeds(objective=("return",), audit=("fill_audit",)),
    route_id="intrabar", backend="rust", optimization_mode="mode_4_is_only_robust",
    optimization_schedule="per_fold_causal")
```

The same API works before any WFO mode is selected. It also accepts caller
labels for Modes 1-5 or a future method without altering their methodology.
Mode 4 evidence must be prefix-authorized at each decision; Mode 5 may analyze
its explicitly declared full development scope. Full-development reports cannot
be used as inputs to earlier chronological decisions.

## Output And Interpretation

| Section | Returned evidence | What it does not imply |
|---|---|---|
| Geometry | Shared schema ID, variable/conditional/source-inactive axes, observed values and constraints | Effective dimension theorem or permission to remove a parameter |
| Coverage | All dispositions, effective duplicates, defined/undefined primary metrics | Complete exploration of the parameter domain |
| Activity | Producer-defined count, missing and zero counts, observed range | Fills equal closed trades, or low activity automatically invalid |
| Associations | Existing branch-local multi-metric Spearman and finite-panel bootstrap | Causal factor effects, neutral design from adaptive TPE or global Sobol indices |
| Optional analyses | Hash-bound fragility/environment/factor results from the existing catalog | Recomputed or independently certified source methodology |
| Compatibility | Existing factory geometry preflight for four sampler recipes | Dependency availability, fastest sampler or best economic recipe |
| Advice | Explicit source refs, rationale, basis, missing proof and researcher choice | Automatic routing, execution or economic superiority |

Finite-panel associations require an explicitly outcome-blind roster. Adaptive
or reviewed search rosters keep coverage/activity but return association status
`NOT_ESTIMATED_ADAPTIVE_OR_REVIEWED_ROSTER`. A caller's design declaration is
not independent design certification. Categorical values are branches, never
ordinal numbers; conditional parent order and activity masks remain intact.
Repeated effective candidates stay in the coverage ledger but do not produce
association intervals by masquerading as distinct supported points.
Structured sensitivity/probes remain available under
`quantbt.diagnostics.geometry` through the unchanged registered design contracts.

Optional `DiagnosticAnalysis` entries require the existing `EvidenceCatalog`.
The selected source object must bind `context_id` in its hash-verified bytes.
Current policy rechecks role, manifest and readiness even if the catalog was
created under a later policy. Source files are reverified; no absent local/
regime/factor analysis is invented. A filename, source ref or report hash alone
is not permission or scientific certification.

`DiagnosticAdvice` is researcher-supplied, not an alpha-name classifier. Its
references must exist; `OBSERVED_COMPARISON` additionally needs a verified source
analysis. This checks provenance, not the scientific adequacy of that comparison.
No combined score, automatic ranking or universal kernel recommendation is added.
`report.with_choice(access=..., sampler_id=..., selector_id=..., reason=...)`
records only a choice from the explicit shortlist; incompatible samplers fail.
Unknown/conditional/mixed-space overrides continue through the existing
[sampler-space helper](../meta_selection/SAMPLER_SPACE_HELPER.md), not hidden
category-to-integer conversion in diagnostics.

## Ownership And Safety

Frozen contexts/observations and canonical `Record` reports survive deepcopy/
pickle without writable-buffer/hash drift. Dictionary exports are fresh copies.
Context/schema, every observation's metrics/content, witnesses and cutoff are
bound into the report identity. Reports are metadata, not authenticated proof
against a malicious producer. Reuse the existing `DiagnosticReuse` and bounded
prepared cache when retaining financial evidence; there is no new global cache.
`report.authorize(new_policy)` rechecks retained witnesses and requires exact
policy identity; changed rights/cutoffs require reassembly, not cache relabeling.

Observation/report budgets fail explicitly; rows or metrics are never dropped
to fit. Numeric bootstrap uses its own generator and does not consume global
NumPy/Python or Optuna RNG. Report assembly is cold NumPy/SciPy/Python, reusing
existing reducers; no extra Rust bridge, native build, model or dependency is
introduced. It is not advertised as an all-Rust runtime.

Metrics/accounting, existing selectors/samplers/defaults, history permissions
and all Ridge/loss/hyperparameter versions remain unchanged. Diagnostics does
not require meta to be enabled. Private strategy/data/ranges remain caller-owned;
reports may contain sensitive observations/analysis, so only synthetic fixtures
and sanitized evidence should be published.

Installed-wheel/source-final packaging and M5-11.7 broader Mode 4/5 reporting
remain separate gates. See the [local implementation report](SHARED_ALPHA_DIAGNOSTICS_REPORT.md).

## Optional Researcher View

The additive [pre-search researcher contract](PRESEARCH_RESEARCHER_REPORT.md)
adds an actual trial ledger, branch/boundary support, original-mark account
attribution, source-backed analysis details, explicit recipe option cards and
six-matrix availability. Use `research=DiagnosticResearch(...)` with the same
`AlphaDiagnostics.analyze` API; omitting it preserves the existing report payload
and identity. Prefix/full-development/retrospective rights are distinct. Missing
inputs are named, not guessed from aggregate Sharpe. Public exports redact all
private prose, parameter/state values and source identifiers.

## Regime trial evidence preflight

For prepared native direct-target score batches, callers can register the
producer's native candidate and fold coordinates with
`TargetCaptureRegistration` in `quantbt.diagnostics.regime_capture`.
Call `qualify_target_capture` with the same `TargetWfoWorkCapture` owner
after the original invocation. The receipt binds the immutable plan and
intent, effective parameter SHA-256, trial and branch, train and scored
windows, original request and terminal result. Native candidate IDs are
decimal strings in the portable report to preserve all 64 bits. This
supplies a scalar identity bridge for this producer. Regime-conditioned
values still require comparable path and partition witnesses.
[Native capture witness](../upgrades/ri/ri-native-capture-custody.md)

`AlphaDiagnostics.qualify_regime_panel` checks one retained study cohort
against a separately registered candidate bank. It uses the same context,
effective geometry, observation validation and attempt ledger as the shared
diagnostics owner. The return is a detached `Record` for diagnostic readback.

```python
report = diagnostics.qualify_regime_panel(
    observations,
    research=frozen_research,
    catalog=catalog,
    bank_ref=catalog.ref("registered-bank"),
    ledger_ref=catalog.ref("sealed-trials"),
)
coverage = report.data["coverage"]
```

- Register the bank before the scored window. Its exact
  `quantbt.ri.regime_candidate_bank.v1` fields are `schema`, `context_id`,
  `geometry_id`, `objective`, `path_kind` and ordered `candidate_ids`.
  The candidate IDs are `EffectiveGeometry.resolve(params).identity`.
  `objective` holds the exact `metric_id`, `unit` and `direction` of the
  diagnostic context's primary metric. `path_kind` is
  `CONTINUOUS_ACCOUNT_ATTRIBUTION` or `INDEPENDENT_RESET_ENVIRONMENTS`.
- Seal the retained typed inputs with
  `freeze_regime_trial_ledger(research, tuple(observations), path_kind=...)`.
  Save its canonical `payload` as a separate catalog source. The binding
  covers the ordered attempts and exact observation identities. The retained
  observations stay with their original producer, including dispositions.
- Register both sources with the existing `EvidenceCatalog`. Use
  `bind_regime_evidence_source(sha256, role=..., start_ns=..., end_ns=..., ready_ns=...)`
  for each source's witness. The policy owner grants the two exact witness
  manifest IDs and the underlying observation/cohort manifest. At each read,
  the reader checks the current grants and cutoff, verifies source bytes
  and checks that ledger availability covers the cohort's readiness.
- Coverage preserves attempt order, missing primary metrics, short windows,
  off-bank candidates and unlinked observations. Inactive aliases resolve
  to the same candidate ID. Valid zero values can support a bank member.
  Full coverage here means eligible retained scalar evidence for every bank
  member. The report also records missing per-regime cells and comparable
  path/partition provenance. The declared path family binds the request.
  Actual path equivalence requires matching source provenance.

New evaluations, selector changes and forward decisions belong to
separately authorized workflows.
[RI-06 implementation and evidence](../../upgrade/implement.md#ri-06)

### Descriptive geometry on the retained bank

To request a geometry read, pass `geometry_ref` alongside the exact
`partition_ref` and `paths_ref`. Grant the geometry plan through the
same evidence catalog with the panel's role and scored window. The
`quantbt.ri.regime_geometry_plan.v1` record contains:

- `binding` with the exact bank, trial ledger snapshot, partition and
  panel metric as `bank_id`, `ledger_snapshot_id`, `partition_id`
  and `metric`.
- `minimum_periods`, `rank_tolerance`, `basin_floor` and
  `basin_tolerance`, all on the declared return or support basis.

The read uses equal weight over frozen effective candidates and
period-occupancy weights across states. It reports parameter, state and
interaction dispersion, material pair reversals, observed basin
membership and a hindsight opportunity gap in net simple return units.
Incomplete cells or occupied unknown states leave the common-bank
calculation unavailable. Missing-cell entries identify the evidence
needed for a separately registered probe. This view rechecks the current
catalog grant and leaves the original observations, attempts and winner
intact. The hindsight gap is descriptive.
[Qualified Mode 5 scope](../upgrades/ri/ri-goal-p05-regime-geometry.md)

### Native direct-target reset folds

The existing `AlphaDiagnostics.qualify_regime_panel` reader also accepts
`quantbt.ri.native_target_reset_paths.v1` for a bank declared as
`INDEPENDENT_RESET_ENVIRONMENTS`. Request one registered fold per panel.
The retained path source binds the original direct-target capture
crosswalk, exact score and compact requests, common reset capital,
market, artifact, close clock and economic profile. The score capture
can retain the accounting parity fields through
`qualify_target_capture(..., include_path_score=True)`.

The reader reduces the original compact account marks through canonical
no-flow unitization. Terminal, truncated and unavailable paths retain
their dispositions and cannot receive comparable ranks. The ranking
channel is descriptive development evidence and uses arithmetic mean net
simple returns on each state's exact common clock support.
[Qualified fixture and verification](../upgrades/ri/ri-native-reset-panel.md)

### Mode 5 reset calibration

Before sealing the Mode 5 search, opt in to
`observed_daily_utc_v1` in `recipe["retention"]["ri_reset_clock"]`.
Use the existing public `Mode5Calibration` with registered reset windows
and coordinate-only warm starts. Each panel window starts at the
original account's opening capital boundary, one bar before its first
scored mark. Its measured returns come from the Mode 5 account
observation owner, including the first-day economics.

Use `freeze_mode5_reset_study(result, calibration)` from
`quantbt.diagnostics.regime_mode5_panel` to detach the original
`DecisionReport`, account observations, selected replay and separately
scoped final account. Derive the diagnostic context and one environment's
ledger inputs with `mode5_reset_context` and `mode5_reset_inputs`. Use the
same frozen bank, content-bound grant and opening-available state
partition for every candidate in that environment.

Give the panel an `INDEPENDENT_RESET_ENVIRONMENTS` bank and a
`quantbt.ri.mode5_reset_paths.v1` source. The source contains the
exact `binding`, `partition_id`, `ledger_snapshot_id`, panel `metric`,
`environment_id`, and detached `study`. Seal these through the existing
evidence catalog. The report identifies the original Mode 5 objective
and decision separately from its descriptive daily net simple returns.
Incomplete or terminal daily evidence stays unavailable for comparable
ranks. The verified profile uses `sequential_exact` with complete observed
UTC days. [Public study and oracle](../upgrades/ri/ri-mode5-reset-readback.md)

### Mode 5 continuous calibration

Use `freeze_mode5_continuous_study(result, calibration)` from
`quantbt.diagnostics.regime_mode5_continuous` to detach paid-for
scored paths from the original `ContinuousAccountRetention`. The
adapter verifies the original trial, effective point, execution and
decision, and retains the selected replay and final account references
separately. No additional calibration retention option is required.

Use `mode5_continuous_context` and `mode5_continuous_inputs` to build
the ledger input for the whole scored window. Admit a
`CONTINUOUS_ACCOUNT_ATTRIBUTION` bank and a
`quantbt.ri.mode5_continuous_paths.v1` catalog record with `binding`,
`partition_id`, `ledger_snapshot_id`, `metric`, and detached `study`.
Grant the matching role, window and readiness. The initial capital
boundary precedes the first scored close by one bar. The preload
remains provenance and contributes no returns to the panel.
The qualified legacy pct-equity profile uses the existing daily
return reducer and keeps capital continuous across each year or
regime boundary. [Qualification](../upgrades/ri/ri-mode5-continuous-readback.md)

#### Chronological cross-fit of retained candidates

`ResearchDecisionReport.compare_crossfit` reads an exact catalog-bound
development plan and outcome roster. Register the ordered candidate bank,
partition, disjoint origin windows and chronological split before the
observations. The report chooses the static and state winners using only
labels available strictly before the split, with the registered bank order
breaking ties. It scores the frozen choices on later origins using the
shared mean net simple return objective.

The signed full-origin result retains terminal returns. Failed or absent
operands block that result and remain visible beside any descriptive paired
subset. This report uses the current grant and consumes zero confirmation
looks. [RI cross-fit qualification](../upgrades/ri/ri-next-local-p09-crossfit-and-confirmation.md)

The same reader accepts `quantbt.ri.crossfit_plan.v2` with a sealed
`quantbt.ri.crossfit_evidence.v2` roster. Register a common opening
capital, cost contract, currency and outcome horizon, an origin calendar,
ordered outer blocks and an embargo. The evidence records each state's
original availability and every candidate's disposition. Training uses
only complete common-bank origins available strictly before each fit
cutoff. The `asof_ns` option projects the report within the current
grant without changing the registered fits.

The multi-block report measures paired deletion sensitivity over the
registered market blocks. `fixed_fit` holds the original selections
fixed. `refit` reselects from the eligible earlier common bank. Both
retain incomplete deletions and report ranges only with full support.
These ranges summarize sensitivity to the registered deletions. The
report does not assign coverage probabilities or claim policy outcomes.

The shared `EvidenceCatalog` checks all registered source lengths and
current grants before it reads or parses any source. The default caps
are 64 MiB for one source and 64 MiB for the full catalog. Callers can
register tighter limits through `max_source_bytes` and
`max_total_bytes`. An exceeded cap raises `EvidenceCatalogLimit`.
The response-v2 reader also charges each retained neighbor against its
current output cap before retaining it. Complete reports preserve
neighbor order and weights. The full receipt remains subject to
`max_report_bytes`.

#### Bounded reduction of a retained Mode 5 bank

Register `register_mode5_reduction(owner, study, archive_witness=...,
cohort_witness=..., maximum_workers=2, maximum_bytes=...)` from
`quantbt.diagnostics.regime_mode5_reduction`. The archive witness binds
the canonical study bytes, original role and full preload through scored
end. The cohort witness binds the exact scored output window. The plan
captures the original source, evaluator, sampler trace, retention and
attempt order.

Call `reduce_frozen_mode5(owner, study, plan=plan, archive_witness=...,
cohort_witness=..., workers=1)` for serial reduction. Two workers are
supported for the same independent account paths and return an identical
checkpoint in original order. A positive `attempt_limit` or a
`RuntimeCancellationV1` gives a partial checkpoint at the next
completed batch boundary. To continue, pass the sealed checkpoint and
its independently reviewed `expected_checkpoint_id` with current
diagnostic grants. A completed result exposes `observations` and
`research` for `qualify_regime_panel`. A partial result exposes
the checkpoint and its disposition.

The checkpoint covers daily reduction over retained Mode 5 accounts.
The original sampler has an in-process-only trajectory scope. The
reducer preserves its trace and never starts an account, optimizer
or resumed strategy.
[Qualification](../upgrades/ri/ri-follow-on-p09-frozen-runtime.md)

#### Design weights, signed probes and timeframe transfer

Supply a cataloged `quantbt.ri.regime_geometry_plan.v2` to the existing
`geometry_ref` read. It uses the same frozen bank, trial ledger,
partition and metric binding as v1. The `design` section records one
positive normalized weight per bank candidate, a schema linkage radius
and minimum basin membership. Weighted Jaccard uses the mass of the
union. An empty union has an explicit unavailable reason. Finite
connected components keep medoids among their observed members.

Register one or two active numeric axes per center in `probes`, with
the normalized radius and any separately declared local cloud.
The read identifies the signed central pair or four-corner contrast.
It reports infeasible directions, collapsed points, unavailable cells
and feasible points outside the bank. Singular cloud status
preserves the separate schema directions. A missing center or cloud
leaves independent feasible requests visible. New points carry an
explicit evaluation prerequisite.

A `transfers` row names the source and target bar durations and
the active elapsed-duration axes. `PRESERVE_ELAPSED_DURATION_V1`
requires an exact positive target bar count and feasible target
parameters. The resulting transfer has its own identity. A separate
`reference` declaration pins the ordered state roster and utility
units for lower-tail mean and regret. A missing required state keeps
the candidate's result unavailable alongside the original attempt
and selection metadata.
[Phase plan and proof](../../upgrade/implement.md#ri-follow-on-p05-geometry-robustness)

## Registered origin similarity for development response

`ResearchDecisionReport.compare_regime_representations` accepts a
`quantbt.ri.response_study_plan.v2` plan. Add `origin_similarity`
with a positive finite `bandwidth` and integer `minimum_neighbors`.
Supply the declared full-source features on a comparable scale fixed
before evaluation. A training origin at Euclidean distance `d` below
the bandwidth `h` contributes weight `1 - d/h`. The weighted response
uses matured development training labels on the same registered
economic basis. The report gives the training group weights and prediction
using feature values known at the evaluation origin. The mature response
residual is the observed relative outcome minus that prediction.
Missing origin features, late features and insufficient neighbors are
explicitly unavailable. Immature or absent outcomes leave the residual
empty. Version one retains its original four arms and report shape.
