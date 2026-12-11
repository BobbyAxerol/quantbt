"""The canonical read-only diagnostics/APF service for all consumer wrappers."""
from collections import OrderedDict
from dataclasses import asdict

from quantbt.mode5.dossier.records import Record
from quantbt.mode5.diagnostics.identity import digest

from .contracts import APFPlan, EvidenceBudget, RunKey
from .baseline import baseline_guard
from .errors import EvidenceError, ResourceLimit
from .normalization import normalize
from .planner import comparability
from .results import APFResult


class QuantBTDiagnostics:
    """Normalize archived results, not strategies; never execute a simulation."""
    def __init__(self, source, *, budget=None):
        if not callable(getattr(source, "catalog", None)):
            raise TypeError("EvidenceSource.catalog required")
        self.source = source
        self.budget = budget or EvidenceBudget()
        if not isinstance(self.budget, EvidenceBudget):
            raise TypeError("typed EvidenceBudget required")
        self._cache, self._bytes = OrderedDict(), 0
        self.work = dict(normalizations=0, cache_hits=0, cache_evictions=0, financial_replays=0)

    def catalog(self, *, asof_ns, selection_mode="pinned_run_set"):
        return self.source.catalog(asof_ns=asof_ns, selection_mode=selection_mode)

    def _panel(self, bundle, plan):
        key = digest(dict(evidence=bundle.identity, plan=plan.identity, chart_view="canonical_apf.v1"))
        if key in self._cache:
            self.work["cache_hits"] += 1
            self._cache.move_to_end(key)
            return self._cache[key]
        panel = normalize(bundle, plan)
        self.work["normalizations"] += 1
        self._retain(key,panel)
        return panel

    def _retain(self, key, record):
        size = len(record.payload.encode())
        if size <= self.budget.cache_bytes:
            while self._cache and self._bytes + size > self.budget.cache_bytes:
                _, removed = self._cache.popitem(last=False)
                self._bytes -= len(removed.payload.encode())
                self.work["cache_evictions"] += 1
            self._cache[key] = record
            self._bytes += size

    def _validated_snapshot(self, runs, plan, *, admit_manifest=None):
        if not isinstance(plan, APFPlan) or type(runs) is not tuple or any(not isinstance(r, RunKey) for r in runs):
            raise TypeError("explicit immutable run-key tuple and APFPlan required")
        if not runs or len(runs) > self.budget.max_runs or len(set(runs)) != len(runs):
            raise ResourceLimit("bounded distinct run set required; no implicit truncation")
        catalog = (self.catalog(asof_ns=plan.asof_ns, selection_mode=plan.selection_mode)
                   if admit_manifest is None else self.source.catalog(
                       asof_ns=plan.asof_ns, selection_mode=plan.selection_mode, admit_manifest=admit_manifest))
        bundles = catalog.snapshot(runs)
        if tuple(b.manifest.key for b in bundles) != runs:
            raise EvidenceError("source snapshot must preserve exact requested identities/order")
        total = 0
        for bundle in bundles:
            manifest = bundle.manifest.record.data
            if manifest["clock"]["available_at_ns"] > plan.asof_ns:
                raise EvidenceError("source revision not available at requested cutoff")
            total += len(bundle.record.payload.encode())
            if total > self.budget.max_total_bytes or any(len(v) > self.budget.max_rows for v in bundle.record.data["tables"].values()):
                raise ResourceLimit("source snapshot byte/row budget exceeded")
        return bundles

    def prepare_returns(self, *, runs, plan, baseline=None, candidate=None, constituent_action=None,
                        risk_comparison=None):
        bundles = self._validated_snapshot(runs,plan)
        return self._prepare_validated(bundles,runs=runs,plan=plan,baseline=baseline,
            candidate=candidate,constituent_action=constituent_action,risk_comparison=risk_comparison)

    def _prepare_validated(self, bundles, *, runs, plan, baseline=None, candidate=None, constituent_action=None,
                           risk_comparison=None):
        if risk_comparison is not None:
            from .risk_inputs import validate_risk_inputs
            validate_risk_inputs(bundles, risk_comparison)
        panels = tuple(self._panel(bundle, plan) for bundle in bundles)
        compared = comparability(bundles, panels, plan, risk_comparison=risk_comparison)
        baseline_check = baseline_guard(baseline, candidate, bundles, plan, constituent_action)
        status = "QUALIFIED_LEVEL_R" if all(p.data["status"] == "SUPPORTED_RETURN" for p in panels) else "PARTIAL_EVIDENCE"
        roots = tuple(str(root) for root in getattr(self.source, "protected_roots", ()))
        return APFResult(Record.of(dict(schema="quantbt.apf_result.v1", status=status,
            plan=asdict(plan), plan_id=plan.identity,
            snapshot_id=digest([b.identity for b in bundles]),
            series=[dict(manifest=b.manifest.record.data, panel=p.data) for b, p in zip(bundles, panels)],
            input_inventory=[dict(run_key=b.manifest.record.data["key"],
                retained_tables=sorted(b.record.data["tables"]),
                runtime_metadata=b.manifest.record.data.get("runtime"),
                runtime_status="RETAINED_WITH_EXPLICIT_UNKNOWNS" if "runtime" in b.manifest.record.data else "UNAVAILABLE_NOT_INFERRED",
                exposure_status="RETURNED_OBSERVATIONS_ONLY_NOT_LEVEL_E_CERTIFICATION",
                parameter_schedule="DIGEST_ONLY" if b.manifest.record.data["alpha"]["parameter_binding"]["kind"] == "SCHEDULE"
                    and "parameter_activations" not in b.record.data["tables"] else "DECLARED_BINDING",
                next_inputs=["Supply engine/native/source/data/instrument provenance for implementation comparison."]
                    if "runtime" not in b.manifest.record.data else []) for b in bundles],
            comparability=compared.data,
            baseline_preflight=baseline_check,
            field_manifest=dict(version="canonical_apf.v1", return_basis=plan.normalization,
                interval="(period_start, period_end]", first_row="BASELINE_NOT_A_RETURN",
                availability_clock="SEGMENT_UNIT_STATE_AND_VALUATION_DEPENDENCIES",
                valuation_clock_field="valuation_available_at_ns",
                drawdown_basis="FLOW_ADJUSTED_UNIT_NAV", physical_funds="SEPARATE_CAPITAL_FACT",
                chart_consumer="READ_CANONICAL_FIELDS_NO_FINANCIAL_RECOMPUTATION"),
            limitations=["Q121-13 qualifies evidence and returns only, not Q121-14 dependence/contribution/replay.",
                "Level E requires exposure evidence; Level X requires separate replay qualification.",
                "No score, alpha, account, allocation or source archive is mutated.",
                "Mode 5 full-sample calibration remains retrospective, not strict OOS.",
                "Source attestations establish declared provenance, not truth of external records."])), roots)

    def qualify(self, *, runs, plan, **options):
        return self.prepare_returns(runs=runs, plan=plan, **options)

    def preflight_quick(self, *, run, plan, access, source_dependencies, context, path_kind, outputs,
                        economics_profile=None, population_catalog=None, population_ref=None, conditional_plan=None):
        """Qualify requested RI Quick outputs from one sealed completed account."""
        from ..quick_preflight import preflight_quick
        return preflight_quick(self, run=run, plan=plan, access=access,
                               source_dependencies=source_dependencies, context=context,
                               path_kind=path_kind, outputs=outputs, economics_profile=economics_profile,
                               population_catalog=population_catalog, population_ref=population_ref,
                               conditional_plan=conditional_plan)

    def analyze_quick(self, *, run, plan, access, source_dependencies, context, path_kind,
                      outputs=("STATE_NET_PNL", "STATE_PERIOD_RETURNS", "EPISODES"), economics_profile=None,
                      conditional_plan=None):
        """Reduce qualified regime outputs from the same authorized account snapshot."""
        from ..quick_analysis import analyze_quick
        return analyze_quick(self, run=run, plan=plan, access=access,
                             source_dependencies=source_dependencies, context=context,
                             path_kind=path_kind, outputs=outputs, economics_profile=economics_profile,
                             conditional_plan=conditional_plan)

    def qualify_regime_axes(self, *, run, plan, access, source_dependencies, axes, path_kind,
                            vintage="AS_KNOWN", min_periods=1):
        """Read joint support over the original account opening grid."""
        from ..regime_joint_context import qualify_regime_axes

        return qualify_regime_axes(self, run=run, plan=plan, access=access,
            source_dependencies=source_dependencies, axes=axes, path_kind=path_kind,
            vintage=vintage, min_periods=min_periods)

    def analyze_regime_mechanism(self, *, access, context, run=None, plan=None, source_dependencies=(), path_kind=None,
                                 catalog=None, evidence_ref=None, transition_plan_ref=None, native_lifecycle_ref=None,
                                 exposure_plan=None, opportunity_as_known_ns=None, recovery_as_known_ns=None,
                                 transition_cost_model_ref=None):
        """Read retained mechanism evidence under the selected profile and current grant."""
        if transition_cost_model_ref is not None and transition_plan_ref is None:
            raise TypeError("modeled cost comparison requires the original transition registration")
        if recovery_as_known_ns is not None:
            if (any(value is not None for value in (context, run, plan, path_kind, transition_plan_ref,
                                                    native_lifecycle_ref, exposure_plan, opportunity_as_known_ns))
                    or source_dependencies):
                raise TypeError("recovery evidence owns its registered cohort, path and clock")
            from ..regime_recovery import read_recovery_cohort

            return read_recovery_cohort(catalog=catalog, evidence_ref=evidence_ref, access=access,
                                        as_known_ns=recovery_as_known_ns, budget=self.budget)
        if opportunity_as_known_ns is not None:
            if (any(value is not None for value in (context, run, plan, path_kind, transition_plan_ref,
                                                    native_lifecycle_ref, exposure_plan)) or source_dependencies):
                raise TypeError("opportunity evidence owns its registered account, horizon and basis")
            from ..regime_opportunity import read_opportunity_lifecycle

            return read_opportunity_lifecycle(catalog=catalog, evidence_ref=evidence_ref, access=access,
                                              as_known_ns=opportunity_as_known_ns, budget=self.budget)
        if exposure_plan is not None:
            if transition_plan_ref is not None or native_lifecycle_ref is not None:
                raise TypeError("exposure reference and lifecycle requests have distinct evidence scopes")
            from ..regime_exposure import analyze_regime_exposure_reference

            return analyze_regime_exposure_reference(self, exposure_plan=exposure_plan, catalog=catalog,
                evidence_ref=evidence_ref, access=access, context=context, run=run, plan=plan,
                source_dependencies=source_dependencies, path_kind=path_kind)
        if native_lifecycle_ref is not None:
            if any(value is not None for value in (run, plan, path_kind, evidence_ref, transition_plan_ref)) or source_dependencies:
                raise TypeError("native lifecycle evidence owns its source horizon and account scope")
            from ..regime_native_lifecycle import analyze_native_lifecycle

            return analyze_native_lifecycle(self, catalog=catalog, evidence_ref=native_lifecycle_ref,
                                            context=context, access=access)
        from ..regime_mechanism import analyze_regime_mechanism

        return analyze_regime_mechanism(self, run=run, plan=plan, access=access,
                                        source_dependencies=source_dependencies, context=context,
                                        path_kind=path_kind, catalog=catalog, evidence_ref=evidence_ref,
                                        transition_plan_ref=transition_plan_ref,
                                        transition_cost_model_ref=transition_cost_model_ref)

    def quick_dossier(self, *, run, plan, access, source_dependencies, context, path_kind,
                      outputs=("STATE_NET_PNL", "STATE_PERIOD_RETURNS", "EPISODES"), economics_profile=None,
                      conditional_plan=None):
        """Assemble a detached report after the same Quick authorization and reduction."""
        from ..quick_dossier import assemble_quick_dossier

        analysis = self.analyze_quick(run=run, plan=plan, access=access,
                                      source_dependencies=source_dependencies, context=context,
                                      path_kind=path_kind, outputs=outputs, economics_profile=economics_profile,
                                      conditional_plan=conditional_plan)
        return assemble_quick_dossier(analysis, run=run, asof_ns=plan.asof_ns,
                                      access_cutoff_ns=access.cutoff_ns,
                                      protected_roots=self.source.protected_roots)

    def compare_joint_replays(self, *, replays, replay_plan, plan, recipe, mandate, attributions=()):
        """Analyze explicitly supplied account paths; never trigger execution."""
        from .joint_replay import compare_joint_replays
        from .replay_contracts import APFJointReplayCase
        if type(replays) is not tuple or any(not isinstance(r, APFJointReplayCase) for r in replays):
            raise TypeError("immutable typed replay cases required")
        if type(attributions) is not tuple:
            raise TypeError("immutable attribution tuple required")
        runs = tuple(r.run for r in replays)
        bundles = self._validated_snapshot(runs, plan)
        result = self._prepare_validated(bundles, runs=runs, plan=plan)
        compared = compare_joint_replays(result, replay_plan=replay_plan, replays=replays,
                                        recipe=recipe, mandate=mandate, source_bundles=bundles)
        if attributions:
            from .attribution import reconcile_joint_attributions
            return reconcile_joint_attributions(compared, replays=replays, attributions=attributions)
        return compared

    def compare_regimes(self, *, plan, comparison, access, risk_comparison=None, include_cohort_audit=False,
                        resource_catalog=None, resource_ref=None):
        """Compare authorized same-capital APF inputs by one point-in-time axis."""
        from .regime_comparison import compare_regimes

        return compare_regimes(self, plan=plan, comparison=comparison, access=access,
                               risk_comparison=risk_comparison, include_cohort_audit=include_cohort_audit,
                               resource_catalog=resource_catalog, resource_ref=resource_ref)

    def plan_regime_allocation(self, *, comparison, training_plan, request, baseline, access):
        """Return an authorized allocation plan with no account execution."""
        from .regime_allocation import plan_regime_allocation

        return plan_regime_allocation(self, comparison=comparison, training_plan=training_plan,
                                      request=request, baseline=baseline, access=access)

    def research_dossier(self, *, mechanism, parameter_panel, forward):
        """Render three already qualified, sealed RI Research outputs."""
        from .research_dossier import ResearchDossier

        return ResearchDossier.assemble(mechanism=mechanism, parameter_panel=parameter_panel,
                                        forward=forward, protected_roots=self.source.protected_roots)

    def regime_dossier(self, *, comparison, allocation):
        """Render two already qualified, linked APF records."""
        from .regime_dossier import APFRegimeDossier

        return APFRegimeDossier.assemble(comparison, allocation,
                                        tuple(getattr(self.source, "protected_roots", ())))

    def apf(self, *, runs, plan, **options):
        """APF alias into the same service, not a second numerical implementation."""
        recipe = options.pop("analysis_recipe",None)
        registration = options.pop("research_registration", None)
        endpoint_weights = options.pop("endpoint_weights", None)
        risk_comparison = options.pop("risk_comparison", None)
        if recipe is None:
            if endpoint_weights is not None:
                raise TypeError("endpoint weights require an explicit analysis_recipe and research_registration")
            if registration is not None:
                raise TypeError("research registration requires an explicit analysis_recipe")
            return self.prepare_returns(runs=runs, plan=plan, risk_comparison=risk_comparison, **options)
        if endpoint_weights is not None and registration is None:
            raise TypeError("endpoint weights require an explicit research_registration")
        from .research import build_research
        research_options = {name:options.pop(name) for name in ("mandate","training","execution_bridge") if name in options}
        unknown = set(options)-{"baseline","candidate","constituent_action"}
        if unknown:
            raise TypeError("unexpected APF return option: "+sorted(unknown)[0])
        candidate,baseline = options.get("candidate"),options.get("baseline")
        if baseline is None:
            options.pop("candidate",None)
        from .recipes import APFMandate, APFRecipe
        if not isinstance(recipe,APFRecipe) or not isinstance(candidate,RunKey):
            raise TypeError("typed APFRecipe and candidate RunKey required")
        for name,kind in (("mandate",APFMandate),("training",APFResult),("execution_bridge",Record)):
            if research_options.get(name) is not None and not isinstance(research_options[name],kind):
                raise TypeError("typed research option required: "+name)
        if registration is not None:
            from .registration import APFResearchRegistration
            if not isinstance(registration, APFResearchRegistration) or not isinstance(plan, APFPlan):
                raise TypeError("typed research registration and APFPlan required")
            registration.review(recipe=recipe, mandate=research_options.get("mandate"), baseline=baseline,
                                asof_ns=plan.asof_ns, endpoint_weights=endpoint_weights)
            research_options["research_registration"] = registration
            if endpoint_weights is not None:
                research_options["endpoint_weights"] = endpoint_weights
        bundles = self._validated_snapshot(runs,plan)
        if risk_comparison is not None:
            from .risk_inputs import validate_risk_inputs
            validate_risk_inputs(bundles, risk_comparison)
        baseline_check = baseline_guard(baseline,options.get("candidate"),bundles,plan,options.get("constituent_action"))
        binding = dict(snapshot=[b.identity for b in bundles],plan=plan.identity,
            baseline=baseline_check,recipe=recipe.identity,
            training=getattr(research_options.get("training"),"identity",None),
            mandate=getattr(research_options.get("mandate"),"identity",None),
            bridge=getattr(research_options.get("execution_bridge"),"identity",None),
            candidate=getattr(candidate,"identity",None),schema="quantbt.apf_research.v1")
        if registration is not None:
            binding["research_registration"] = registration.identity
        if endpoint_weights is not None:
            binding["endpoint_weights"] = endpoint_weights.identity
        if risk_comparison is not None:
            binding["risk_comparison"] = risk_comparison.identity
        key = digest(binding)
        if key in self._cache:
            self.work["analysis_cache_hits"] = self.work.get("analysis_cache_hits",0)+1
            self._cache.move_to_end(key)
            roots = tuple(dict.fromkeys(str(root) for root in (
                *getattr(self.source,"protected_roots",()),
                *getattr(research_options.get("training"),"protected_roots",()))))
            return APFResult(self._cache[key],roots)
        result = self._prepare_validated(bundles,runs=runs,plan=plan,risk_comparison=risk_comparison,**options)
        enriched = build_research(result,recipe=recipe,candidate=candidate,baseline=baseline,**research_options)
        roots = tuple(dict.fromkeys((*enriched.protected_roots,
            *getattr(research_options.get("training"),"protected_roots",()))))
        enriched = APFResult(enriched.record, roots)
        self.work["analysis_runs"] = self.work.get("analysis_runs",0)+1
        self._retain(key,enriched.record)
        return enriched

    @property
    def retained_cache_bytes(self):
        return self._bytes

    def clear(self):
        self._cache.clear()
        self._bytes = 0
