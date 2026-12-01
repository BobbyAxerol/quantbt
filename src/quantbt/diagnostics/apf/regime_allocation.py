"""Read-only, single-rebalance research plan with a separately granted prefix."""
from dataclasses import asdict
from math import fsum, isfinite

import numpy as np

from quantbt.mode5.diagnostics.access import AccessPolicy
from quantbt.mode5.diagnostics.identity import digest
from quantbt.mode5.dossier.records import Record

from ..quick_preflight import _authorize
from .allocation_groups import grouped_weights
from .baseline import PortfolioBaseline
from .contracts import APFPlan, RunKey
from .contribution import baseline_weights
from .errors import EvidenceError
from .regime_contracts import APFRegimeAllocationV1
from .research_inputs import aligned, logical_key
from .sources import DirectoryEvidenceSource, InMemoryEvidenceSource, ResolverEvidenceSource


def _constraints(weights, cash, cap, reserve, candidate_column, candidate_cap):
    if not all(isfinite(w) and 0 <= w <= cap + 1e-12 for w in weights):
        return "INVALID_OR_OVER_CAP_TARGET"
    if not isfinite(cash) or not reserve-1e-12 <= cash <= 1 + 1e-12:
        return "RESERVE_CONSTRAINT"
    if weights[candidate_column] > candidate_cap + 1e-12:
        return "CANDIDATE_CAP_CONSTRAINT"
    if abs(fsum(weights) + cash - 1.) > 1e-12:
        return "UNFUNDED_TARGET"
    return None


def _target(panel, request, weights, cash):
    size = len(weights)
    if not panel["complete"] or len(panel["values"]) < request.recipe.min_pair:
        return None, None, "INSUFFICIENT_COMPLETE_PREFIX"
    if request.policy == "fixed":
        return weights.tolist(), cash, None
    fit = grouped_weights(panel["values"], [row["manifest"]["alpha"]["lineage_id"] for row in panel["series"]],
                          request.recipe)
    if request.policy == "inverse_vol" and len(fit["weights"]) == size and not any(fit["weights"]):
        return None, None, "NO_POSITIVE_VOL_SUPPORT"
    return fit["weights"], fit["cash_weight"], None


def plan_regime_allocation(service, *, comparison, training_plan, request, baseline, access):
    if (type(comparison) is not Record or type(training_plan) is not APFPlan
            or type(request) is not APFRegimeAllocationV1 or type(baseline) is not PortfolioBaseline
            or type(access) is not AccessPolicy):
        raise TypeError("typed regime comparison, allocation request, prefix, baseline and access required")
    if request.mode == "joint_replay":
        raise EvidenceError("EXECUTION_REPLAY_REQUIRED: no exact admitted RI slot route and matched campaign/feedback roster")
    if type(service.source) not in (DirectoryEvidenceSource, InMemoryEvidenceSource, ResolverEvidenceSource):
        raise TypeError("built-in APF source with manifest-first authorization required")
    report = comparison.data
    if (comparison.identity != request.comparison_id or report.get("schema") != "quantbt.apf.regime_comparison.v1"
            or report.get("baseline_id") != baseline.record.identity):
        raise EvidenceError("exact comparison and registered baseline binding required")
    if (access.purpose != "selection" or training_plan.allowed_roles != ("IS",)
            or training_plan.allowed_stages != ("research",)
            or not request.training_end_ns <= training_plan.asof_ns <= request.decision_cutoff_ns <= access.cutoff_ns):
        raise PermissionError("research IS prefix and current decision-time selection grants required")
    if report["asof_ns"] > request.decision_cutoff_ns:
        raise EvidenceError("comparison binding postdates the allocation decision")
    clock_fields = ("reporting_currency", "risk_numeraire", "calendar", "frequency_ns", "normalization", "year_days")
    if any(getattr(training_plan, field) != report["normalization_plan"][field] for field in clock_fields):
        raise EvidenceError("training and comparison normalization contracts differ")
    if baseline.record.data["available_at_ns"] > request.decision_cutoff_ns:
        raise EvidenceError("baseline unavailable at allocation cutoff")

    eval_keys = tuple(RunKey(**row["run"]) for row in report["evidence"])
    train_keys = tuple(grant.run for grant in request.training_grants)
    if (len({logical_key(key) for key in train_keys}) != len(train_keys)
            or tuple(map(logical_key, train_keys)) != tuple(map(logical_key, eval_keys))
            or any(a == b for a, b in zip(train_keys, eval_keys, strict=True))):
        raise EvidenceError("one separately committed logical prefix vintage per comparison run required")
    entries = dict(zip(train_keys, zip(request.training_grants, report["evidence"], strict=True), strict=True))
    grants = {}

    def admit(manifest):
        if manifest.key not in entries:
            return False
        grant, original = entries[manifest.key]
        m = manifest.record.data
        family = digest({field:m[field] for field in ("alpha","economics")})
        if (m["clock"]["watermark_ns"] > request.training_end_ns or m["clock"]["end_ns"] > request.training_end_ns
                or family != original["alpha_economics_id"]):
            raise EvidenceError("training must be a separately sealed compatible prefix, without future rows")
        grants[manifest.key] = _authorize(manifest, grant.sources, training_plan, access)
        return True

    bundles = service._validated_snapshot(train_keys, training_plan, admit_manifest=admit)
    prepared = service._prepare_validated(bundles, runs=train_keys, plan=training_plan)
    panel = aligned(prepared, train_keys, request.training_start_ns, request.training_end_ns)
    mandate = report["mandate"]
    weights, cash = baseline_weights(baseline, eval_keys, mandate["initial_capital"])
    target, target_cash, reason = _target(panel, request, weights, cash)
    baseline_keys = {RunKey(**row["run_key"]) for row in baseline.record.data["constituents"]}
    candidate_column = next(i for i, key in enumerate(eval_keys) if key not in baseline_keys)
    limits = (request.recipe.max_weight, mandate["reserve_floor"], candidate_column, mandate["candidate_cap"])
    if reason is None:
        reason = _constraints(target, target_cash, *limits)
    status, fallback_reason = "PLAN_READY", None
    if reason is not None:
        status = "FALLBACK"
        if request.fallback == "cash":
            target, target_cash = [0.]*len(eval_keys), 1.
        else:
            target, target_cash = weights.tolist(), cash
        fallback_reason = _constraints(target, target_cash, *limits)
        if fallback_reason is not None:
            status, target, target_cash = "INFEASIBLE", None, None
    turnover = (fsum(abs(a-b) for a,b in zip(target,request.pretrade_weights,strict=True)) +
                abs(target_cash-request.pretrade_cash)) if target is not None else None
    plan = dict(status=status, reason=reason, fallback=request.fallback, fallback_reason=fallback_reason,
        sleeve_weights=target, cash_weight=target_cash, run_order=[asdict(key) for key in eval_keys],
        cutoff_ns=request.decision_cutoff_ns, effective_at_ns=request.effective_at_ns,
        training_plan_id=training_plan.identity, training_snapshot_id=panel["snapshot_id"],
        training_run_keys=[asdict(key) for key in train_keys], training_interval=[request.training_start_ns,request.training_end_ns],
        training_support=len(panel["intervals"]), training_exclusions=panel["excluded"],
        training_intervals=panel["intervals"], source_grants=[[w.identity for w in grants[key]] for key in train_keys],
        policy=request.policy, recipe_id=request.recipe.identity, max_weight=request.recipe.max_weight,
        min_cash=mandate["reserve_floor"], candidate_cap=mandate["candidate_cap"], pretrade_at_ns=request.pretrade_at_ns,
        pretrade_weights=request.pretrade_weights, pretrade_cash=request.pretrade_cash,
        target_turnover=turnover, turnover_convention="FULL_L1_SLEEVE_AND_CASH_TARGET_DIFF",
        actual_notional_turnover=None, costs=dict(scope="DECLARED_PROXY_ONLY",
            allocator_cost_per_period=mandate["allocator_cost_per_period"],
            cash_return_per_period=mandate["cash_return_per_period"], sleeve_fees="ALREADY_NET"))
    return Record.of(dict(schema="quantbt.apf.regime_allocation.v1", comparison_id=comparison.identity,
        baseline_id=baseline.record.identity, decision_id=digest(plan), plan=plan,
        execution=dict(status="PLAN_ONLY", blocker="MATCHED_NATIVE_RI_SLOT_WITNESSES_REQUIRED",
                       financial_replay=False, orders_created=0)))
