"""One APF research dossier assembled from qualified canonical fields."""
from dataclasses import asdict
import numpy as np

from quantbt.mode5.dossier.records import Record

from .contribution import baseline_weights, contribution
from .contracts import RunKey
from .errors import EvidenceError
from .models import fit_research, replication, risk_components
from .capital_risk import capital_risk
from .recipes import APFMandate, APFRecipe
from .research_inputs import aligned, series_map
from .research_metrics import path_metrics
from .results import APFResult


def _pair(panel, recipe):
    from .dependence import pair_diagnostics
    x = panel["values"]
    if len(x) == 0:
        return dict(status="INSUFFICIENT_OVERLAP",observations=0)
    def observed(column,field):
        values = [r[field] for r in panel["rows"][column]]
        if not all(v is not None for v in values):
            return None
        return np.asarray(values)!=0 if field=="active_exposure" else values
    result = pair_diagnostics(x[:,0],x[:,1],recipe,
        log_left=observed(0,"log_net_return"),log_right=observed(1,"log_net_return"),
        active_left=observed(0,"active_exposure"),active_right=observed(1,"active_exposure"))
    if not panel["complete"]:
        result["lags"] = dict(status="BLOCKED",reason="COMPLETE_CALENDAR_REQUIRED_NOT_ROW_NUMBER_SHIFT")
        result["rolling"] = dict(status="BLOCKED",reason="COMPLETE_CALENDAR_REQUIRED")
    a,b = panel["series"]
    result.update(calendar_complete=panel["complete"],intervals=panel["intervals"],
        exact_observed_return_clone=bool(np.array_equal(x[:,0],x[:,1])),
        same_lineage=a["manifest"]["alpha"]["lineage_id"]==b["manifest"]["alpha"]["lineage_id"],
        exclusions=panel["excluded"],causal_claim="DESCRIPTIVE_PAIRED_RETURNS_NOT_DEPLOYMENT_PERMISSION")
    result["active_only"]["basis"] = "REPORTED_ACTIVE_EXPOSURE_NONZERO_NOT_LEG_LEVEL_POSITION_OR_FILL_CERTIFICATION"
    dd = [[r["investment_drawdown"] for r in rows] for rows in panel["rows"]]
    if all(v is not None for col in dd for v in col):
        result["drawdown_overlap"] = dict(observations=len(x),both_underwater=float(np.mean((np.asarray(dd[0])>0)&(np.asarray(dd[1])>0))),
            basis="RETAINED_FULL_RUN_UNIT_PATH_NOT_RESET_EVALUATION_EPISODES")
    else:
        result["drawdown_overlap"] = dict(status="UNAVAILABLE",reason="COMPLETE_UNIT_DRAWDOWN_MARKS_REQUIRED")
    return result


def build_research(result, *, recipe, candidate, baseline=None, mandate=None, training=None, execution_bridge=None,
                   research_registration=None, endpoint_weights=None):
    if not isinstance(recipe,APFRecipe) or not isinstance(candidate,RunKey):
        raise TypeError("explicit APFRecipe and candidate RunKey required")
    if mandate is not None and not isinstance(mandate,APFMandate):
        raise TypeError("typed APFMandate required")
    if endpoint_weights is not None and research_registration is None:
        raise TypeError("endpoint weights require an explicit research_registration")
    series = series_map(result)
    if candidate not in series:
        raise EvidenceError("exact candidate missing")
    if candidate in recipe.factor_runs:
        raise EvidenceError("candidate cannot also be a reference factor")
    keys = tuple(k for k in series if k not in recipe.factor_runs)
    refs = tuple(k for k in keys if k != candidate)
    dependence = []
    for ref in refs:
        p = aligned(result,(ref,candidate),recipe.evaluation_start_ns,recipe.evaluation_end_ns)
        dependence.append(dict(reference=asdict(ref),candidate=asdict(candidate),diagnostics=_pair(p,recipe)))
    joint = aligned(result,keys,recipe.evaluation_start_ns,recipe.evaluation_end_ns)
    aggregate = dict(status="UNAVAILABLE",reason="BASELINE_AND_CAPITAL_MANDATE_REQUIRED")
    if baseline is not None and mandate is not None and joint["complete"]:
        from .dependence import pair_diagnostics
        w,cash = baseline_weights(baseline,keys,mandate.initial_capital)
        book = joint["values"]@w+cash*mandate.cash_return_per_period
        cand = joint["values"][:,keys.index(candidate)]
        aggregate = pair_diagnostics(book,cand,recipe,
            log_left=np.log1p(book) if np.all(book>-1) else None,
            log_right=np.log1p(cand) if np.all(cand>-1) else None)
        aggregate["basis"] = "PRE_RETURN_COMMON_CAPITAL_WEIGHTED_BOOK_NOT_MEAN_PAIRWISE_CORRELATION"
    fit = None
    factors = dict(status="UNAVAILABLE",reason="SEPARATELY_AVAILABLE_TRAIN_SNAPSHOT_REQUIRED")
    allocator = dict(status="UNAVAILABLE",reason="TRAIN_SNAPSHOT_AND_COMPLETE_EVALUATION_REQUIRED")
    if training is not None:
        fit = fit_research(training,result,keys,recipe)
        factors = replication(training,result,candidate,recipe.factor_runs or refs,recipe)
        if fit.data["status"] == "FITTED_TRAIN_ONLY" and joint["complete"]:
            weights = fit.data["weights"]["weights"]
            plan = result.record.data["plan"]
            cash_return = mandate.cash_return_per_period if mandate is not None else 0.
            cost = mandate.allocator_cost_per_period if mandate is not None else 0.
            y = joint["values"]@np.asarray(weights)+fit.data["weights"]["cash_weight"]*cash_return-cost
            frozen = path_metrics(y,joint["intervals"],plan["reporting_currency"],plan["year_days"],recipe.tail_mass)
            return_risk = risk_components(fit.data["covariance"]["matrix"], weights)
            allocator = dict(status="FROZEN_TRAIN_ONLY_RESEARCH_NOT_DEPLOYABLE",fit=fit.data,
                evaluation=frozen,risk=return_risk,
                capital_risk=capital_risk(return_risk,
                    capital=mandate.initial_capital if mandate is not None else None,
                    currency=plan["risk_numeraire"], reporting_currency=plan["reporting_currency"],
                    interval_ns=plan["frequency_ns"]),
                cash_return_assumption=cash_return,allocator_cost_assumption=cost,
                size_selection="NO_EVALUATION_WINNER_SELECTION; IN_SAMPLE_EXPANSION_IS_NOT_EDGE")
            if refs:
                old_fit = fit_research(training,result,refs,recipe)
                old = aligned(result,refs,recipe.evaluation_start_ns,recipe.evaluation_end_ns)
                if old_fit.data["status"] == "FITTED_TRAIN_ONLY" and old["complete"] and old["intervals"] == joint["intervals"]:
                    old_y = old["values"]@np.asarray(old_fit.data["weights"]["weights"])+old_fit.data["weights"]["cash_weight"]*cash_return-cost
                    allocator["same_allocator_without_candidate"] = dict(fit=old_fit.data,
                        evaluation=path_metrics(old_y,old["intervals"],plan["reporting_currency"],plan["year_days"],recipe.tail_mass))
    purpose = result.record.data["plan"]["purpose"]
    marginal = dict(status="NOT_REQUESTED",surface=[])
    if purpose == "CONTRIBUTION":
        if baseline is None or mandate is None:
            raise EvidenceError("contribution requires baseline and predeclared mandate")
        if result.record.data["baseline_preflight"]["status"] == "ACTION_REQUIRED":
            raise EvidenceError("explicit constituent replace/update action required")
        marginal = contribution(result,keys,candidate,baseline,mandate,recipe)
    bridge = dict(status="NOT_SUPPLIED",reason="ACTUAL_POLICY_INTENT_OR_RECORDED_FILL_EVIDENCE_REQUIRED")
    if execution_bridge is not None:
        if not isinstance(execution_bridge,Record) or execution_bridge.data.get("schema") != "quantbt.apf_execution_bridge.v1":
            raise EvidenceError("explicit qualified execution bridge Record required")
        from .bridge import validate_execution_bridge
        bridge = validate_execution_bridge(execution_bridge)
        if bridge["asof_ns"] > result.record.data["plan"]["asof_ns"]:
            raise EvidenceError("bridge knowledge frontier exceeds dossier cutoff")
        candidate_manifest = series[candidate]["manifest"]
        expected = dict(alpha_code_digest=candidate_manifest["alpha"]["code_digest"],
            parameter_digest=candidate_manifest["alpha"]["parameter_binding"]["digest"],
            scope_id=candidate_manifest["scope"]["scope_id"],currency=result.record.data["plan"]["reporting_currency"],
            risk_numeraire=result.record.data["plan"]["risk_numeraire"])
        if any(binding[k] != v for binding in (bridge["expected_bindings"],bridge["observed_bindings"]) for k,v in expected.items()):
            raise EvidenceError("bridge candidate identity/scope/units do not match the dossier")
    data = result.record.data
    data["analysis"] = dict(schema="quantbt.apf_research.v1",purpose=purpose,recipe=asdict(recipe),recipe_id=recipe.identity,
        status="QUALIFIED_RESEARCH_DOSSIER_NOT_AUTOMATIC_APPROVAL",candidate=asdict(candidate),
        dependence=dependence,aggregate_dependence=aggregate,factor_replication=factors,allocator=allocator,
        contribution=marginal,execution_bridge=bridge,
        support=dict(joint_observations=len(joint["values"]),complete_calendar=joint["complete"],
            temporal_blocks=len(joint["values"])//recipe.block_size,
            families=data["comparability"]["counts"]["families"],lineages=data["comparability"]["counts"]["lineages"]),
        evidence_axes=dict(return_screen="READ_ONLY_QUALIFIED_INPUTS",observed_data="ONLY_IF_EXPLICITLY_SUPPLIED",
            execution="SEPARATE_ACTUAL_REPLAY_REQUIRED_NOT_INFERRED_FROM_MIXTURES"),
        next_inputs=["Supply per-leg exposure/order/venue/collateral records for detailed footprint/capacity.",
            "Supply actual shared-account replay for executable conclusions.",
            "Learning-procedure uncertainty requires a separately registered refit experiment."],
        score_or_capital_mutation=False)
    data["analysis"]["return_novelty"] = ("EXACT_OBSERVED_CLONE_REWEIGHTING_NOT_NEW_RETURN_DIVERSIFIER"
        if any(p["diagnostics"].get("exact_observed_return_clone") for p in dependence)
        else "NO_EXACT_CLONE_FOUND_NOT_INDEPENDENCE_PROOF")
    if research_registration is not None:
        from .registration import APFResearchRegistration
        if not isinstance(research_registration, APFResearchRegistration):
            raise TypeError("typed research registration required")
        data["analysis"]["research_registration"] = research_registration.review(
            recipe=recipe, mandate=mandate, baseline=baseline, asof_ns=data["plan"]["asof_ns"],
            endpoint_weights=endpoint_weights)
    return APFResult(Record.of(data),result.protected_roots)
