"""APF point-in-time context readback over exact canonical return intervals."""
from dataclasses import asdict
from math import fsum

import numpy as np

from quantbt.mode5.diagnostics.access import AccessPolicy
from quantbt.mode5.diagnostics.identity import digest
from quantbt.mode5.dossier.records import Record

from ..quick_context import align_openings_asof
from ..quick_preflight import _authorize
from .contracts import APFPlan
from .contribution import baseline_weights, insertion_paths, sleeve_path
from .errors import EvidenceError, ResourceLimit
from .normalization_inputs import validate_points
from .regime_cohort import describe_regime_cohort, interval_rows_by_run
from .regime_contracts import APFRegimeComparisonV1
from .regime_statistics import decompose_covariance, describe_tails, log_dependence
from .research_inputs import aligned
from .research_metrics import path_metrics
from .sources import DirectoryEvidenceSource, InMemoryEvidenceSource, ResolverEvidenceSource


def _periods(bundle, request, plan, access):
    start = request.recipe.evaluation_start_ns
    stop = request.recipe.evaluation_end_ns
    data = bundle.record.data
    original = data["tables"]["economic_path"]
    validate_points(original, data["manifest"])
    points = [point for point in original if start <= point["time_ns"] <= stop]
    intervals = ((a, b) for a, b in zip(points, points[1:])
                 if (a["time_ns"] - start) % plan.frequency_ns == 0
                 and b["time_ns"] - a["time_ns"] == plan.frequency_ns)
    assignments, witnesses = align_openings_asof(intervals, request.context, access)
    selected = {(row["start_ns"], row["end_ns"]): row for row in assignments}
    periods = []
    for opening in range(start, stop, plan.frequency_ns):
        closing = opening + plan.frequency_ns
        periods.append(selected.get((opening, closing), dict(start_ns=opening, end_ns=closing,
            start_sequence=None, label="UNKNOWN", state_ref=None, reason="EXACT_DECISION_INTERVAL_MISSING")))
    return periods, witnesses


def _grid_panel(panel, periods):
    scheduled = {(row["start_ns"], row["end_ns"]) for row in periods}
    exact = [i for i, interval in enumerate(panel["intervals"]) if interval in scheduled]
    return dict(panel, intervals=[panel["intervals"][i] for i in exact],
                rows=[tuple(column[i] for column in panel["rows"]) for i in exact], values=panel["values"][exact],
                complete=len(exact) == len(periods))


def _cohort(panel, periods, plan, by_run):
    available = {key: index for index, key in enumerate(panel["intervals"])}
    indices = {key: [] for key in dict.fromkeys(["UNKNOWN", *(row["label"] for row in periods)])}
    for entry in periods:
        key = entry["start_ns"], entry["end_ns"]
        index = available.get(key)
        entry["eligible"] = index is not None
        if index is not None:
            indices[entry["label"]].append(index)
            entry["simple_returns"] = panel["values"][index].tolist()
            entry["exclusions"] = []
        else:
            exclusions = []
            for column, rows in enumerate(by_run):
                row = rows.get(key)
                reasons = [] if row else ["EXACT_INTERVAL_MISSING"]
                if row:
                    reasons = list(row["reasons"])
                    if row["simple_net_return"] is None:
                        reasons.append("SIMPLE_RETURN_UNAVAILABLE")
                    if row["data_role"] not in plan.allowed_roles or row["stage"] not in plan.allowed_stages:
                        reasons.append("ROLE_OR_STAGE_EXCLUDED")
                    if row["available_at_ns"] > plan.asof_ns:
                        reasons.append("INTERVAL_NOT_AVAILABLE_AT_CUTOFF")
                if reasons:
                    exclusions.append(dict(column=column, reasons=reasons))
            entry["simple_returns"] = None
            entry["exclusions"] = exclusions
    return {label: np.array(rows, dtype=int) for label, rows in indices.items()}


def _screen(result, panel, groups, request, plan, weights, cash):
    mandate, recipe = request.mandate, request.recipe
    blocked = sorted({reason for pair in result.record.data["comparability"]["pairs"]
                      for reason in pair["reasons"] if reason not in {
                          "NONPOSITIVE_EQUITY_LOG_PANEL_BLOCKED", "INSUFFICIENT_OVERLAP"}})
    if blocked:
        return dict(status="BLOCKED", reasons=blocked, surface=[]), dict(status="UNAVAILABLE", reasons=blocked)
    if not len(panel["values"]):
        return (dict(status="BLOCKED", reasons=["NO_COMMON_RETURNS"], surface=[]),
                dict(status="UNAVAILABLE", reasons=["NO_COMMON_RETURNS"]))
    base = sleeve_path(panel["values"], weights, cash, mandate)
    surface, size_tails = [], []
    tails = dict(status="UNAVAILABLE", reasons=["FUNDING_OR_SUPPORT_UNAVAILABLE"])
    for size in mandate.sizes:
        paths, reason = insertion_paths(panel["values"], weights, cash, panel["keys"],
                                        request.candidate, size, mandate)
        if paths is None:
            surface.append(dict(size=size, status="BLOCKED", reason=reason))
            if size:
                size_tails.append(dict(size=size, status="UNAVAILABLE", reason=reason))
            continue
        paths_by_name = dict(p0=base, pcash=paths["pcash"], pnew=paths["pnew"])
        if size:
            tails = describe_tails(base, paths["pnew"], groups, recipe)
            tails["status"] = "FULL_COMMON_COHORT" if panel["complete"] else "OBSERVED_COHORT_ONLY"
            size_tails.append(dict(size=size, **tails))
        row = dict(size=size, status="BLOCKED", initial_capital=mandate.initial_capital,
                   portfolio_weights=dict(p0=weights.tolist(), pcash=paths["cash_weights"].tolist(),
                                          pnew=paths["new_weights"].tolist()),
                   cash_weights=dict(p0=cash, pcash=paths["control_cash"], pnew=paths["new_cash"]),
                   allocator_cost_per_period=paths["extra"])
        if not panel["complete"]:
            row.update(reason="COMPLETE_COMMON_CALENDAR_REQUIRED")
        else:
            summaries = {name: path_metrics(values, panel["intervals"], plan.reporting_currency,
                                             plan.year_days, recipe.tail_mass)
                         for name, values in paths_by_name.items()}
            row["summaries"] = summaries
            if all(summary["path"] for summary in summaries.values()):
                pnl = {key: np.diff([point["unit_nav"] for point in summary["path"]])*mandate.initial_capital
                       for key, summary in summaries.items()}
                row.update(status="RETURN_MIXTURE", realized_fills=None,
                    state_contribution={label: dict(
                        p0_pnl=fsum(pnl["p0"][indices]), pcash_pnl=fsum(pnl["pcash"][indices]),
                        pnew_pnl=fsum(pnl["pnew"][indices]),
                        new_minus_p0_pnl=fsum((pnl["pnew"]-pnl["p0"])[indices]),
                        new_minus_cash_pnl=fsum((pnl["pnew"]-pnl["pcash"])[indices]))
                        for label, indices in groups.items()})
            else:
                row["reason"] = "ONE_OR_MORE_MIXTURE_PATHS_UNAVAILABLE"
        surface.append(row)
    screen_status = "RETURN_MIXTURE" if all(row["status"] == "RETURN_MIXTURE" for row in surface) else "PARTIAL_OR_BLOCKED"
    if len(size_tails) > 1:
        supported = sum(row["status"] != "UNAVAILABLE" for row in size_tails)
        tail_status = (tails["status"] if supported == len(size_tails)
                       else "PARTIAL" if supported else "UNAVAILABLE")
        tails = dict(status=tail_status, by_size=size_tails)
    return dict(status=screen_status, surface=surface, capital_currency=plan.reporting_currency,
                convention="CONTINUOUS_HYPOTHETICAL_PRE_RETURN_REBALANCED_SLEEVES",
                execution_status="REQUIRES_ACTUAL_JOINT_REPLAY"), tails


def compare_regimes(service, *, plan, comparison, access, risk_comparison=None, include_cohort_audit=False,
                    resource_catalog=None, resource_ref=None):
    if type(plan) is not APFPlan or type(comparison) is not APFRegimeComparisonV1 or type(access) is not AccessPolicy:
        raise TypeError("typed APFPlan, APFRegimeComparisonV1 and AccessPolicy required")
    if type(include_cohort_audit) is not bool:
        raise TypeError("explicit regime cohort audit flag required")
    if (resource_catalog is None) != (resource_ref is None) or resource_ref is not None and not include_cohort_audit:
        raise TypeError("resource evidence requires an exact catalog reference and the cohort audit")
    if access.purpose == "selection" or comparison.recipe.evaluation_end_ns > plan.asof_ns or plan.asof_ns > access.cutoff_ns:
        raise PermissionError("current descriptive access and a completed evaluation window required")
    if plan.purpose != "CONTRIBUTION" or plan.frequency_ns is None or plan.reporting_currency != plan.risk_numeraire:
        raise EvidenceError("regime comparison needs a contribution plan, exact frequency and common risk/report currency")
    interval = comparison.recipe.evaluation_end_ns - comparison.recipe.evaluation_start_ns
    if interval % plan.frequency_ns:
        raise EvidenceError("evaluation boundaries must span complete declared periods")
    period_count = interval // plan.frequency_ns
    sizes = len(comparison.mandate.sizes)
    if period_count > 32768 or len(comparison.context.observations) > service.budget.max_rows:
        raise ResourceLimit("regime cohort or context exceeds budget")
    if sizes > 2 and period_count * sizes > service.budget.max_rows:
        raise ResourceLimit("regime size-by-period grid exceeds budget")
    if type(service.source) not in (DirectoryEvidenceSource, InMemoryEvidenceSource, ResolverEvidenceSource):
        raise TypeError("built-in APF source with manifest-first authorization required")
    if resource_ref is not None:
        from .regime_resources import describe_resources, read_resource_evidence

        resources, resource_witness = read_resource_evidence(
            catalog=resource_catalog, resource_ref=resource_ref, access=access,
            plan=plan, recipe=comparison.recipe, budget=service.budget,
        )

    grants = {item.run: item.sources for item in comparison.grants}
    account_witnesses = {}

    def admit(manifest):
        if manifest.key not in grants:
            return False
        account_witnesses[manifest.key] = _authorize(manifest, grants[manifest.key], plan, access)
        return True

    runs = tuple(grants)
    bundles = service._validated_snapshot(runs, plan, admit_manifest=admit)
    reference = bundles[runs.index(comparison.clock_run)]
    periods, states = _periods(reference, comparison, plan, access)
    result = service._prepare_validated(bundles, runs=runs, plan=plan, baseline=comparison.baseline,
                                       candidate=comparison.candidate, risk_comparison=risk_comparison)
    source = result.record.data
    if source["baseline_preflight"]["status"] == "ACTION_REQUIRED":
        raise EvidenceError("candidate family already exists in baseline")
    start, stop = comparison.recipe.evaluation_start_ns, comparison.recipe.evaluation_end_ns
    panel = _grid_panel(aligned(result, runs, start, stop), periods)
    by_run = interval_rows_by_run(panel["series"])
    groups = _cohort(panel, periods, plan, by_run)
    weights, cash = baseline_weights(comparison.baseline, runs, comparison.mandate.initial_capital)
    screen, tails = _screen(result, panel, groups, comparison, plan, weights, cash)
    role = "FULL_COMMON_COHORT" if panel["complete"] else "OBSERVED_COHORT_ONLY" if len(panel["values"]) else "UNAVAILABLE"
    report = dict(schema="quantbt.apf.regime_comparison.v1", status=role,
        asof_ns=plan.asof_ns, plan_id=plan.identity, normalization_plan=asdict(plan), evaluation=[start, stop],
        snapshot_id=source["snapshot_id"], normalized_result_id=result.identity, recipe_id=comparison.recipe.identity,
        baseline_id=comparison.baseline.record.identity, mandate=asdict(comparison.mandate),
        evidence=[dict(run=asdict(run), manifest=bundle.manifest.identity, bundle=bundle.identity,
                       alpha_economics_id=digest({field: series["manifest"][field] for field in ("alpha","economics")}),
                       grants=[w.identity for w in account_witnesses[run]])
                  for run, bundle, series in zip(runs,bundles,source["series"],strict=True)],
        context=dict(axis=comparison.context.axis_id, scope=comparison.context.scope_id,
                     vintage="AS_KNOWN", clock_run=asdict(comparison.clock_run),
                     used_state_witnesses=[w.identity for w in states],
                     used_context_id=digest([[r["start_ns"],r["start_sequence"],r["state_ref"],r["label"],r["reason"]]
                                             for r in periods])),
        cohort=dict(periods=periods, eligible=len(panel["values"]), excluded=len(periods)-len(panel["values"]),
                    unknown=sum(row["label"]=="UNKNOWN" for row in periods), currency=plan.reporting_currency),
        covariance=decompose_covariance(panel["values"],groups,weights),
        log_dependence=dict(log_dependence(panel["rows"],groups,comparison.recipe.min_pair)),
        tails=tails, screen=screen,
        risk=dict(declared_gross_sizing=source["comparability"].get("risk_comparison"),
                  native=dict(status="UNAVAILABLE", reason="NO_EXACT_NATIVE_TELEMETRY_FOR_COMPARISON_SCOPE")),
        scope="DESCRIPTIVE_APF_SCREEN_WITH_EXPLICIT_AS_OF_RIGHTS")
    if include_cohort_audit:
        report["cohort_audit"] = describe_regime_cohort(
            periods, panel["series"], by_run, plan, weights, comparison.recipe,
        )
        if resource_ref is not None:
            report["cohort_audit"]["crowding"].update(describe_resources(
                resources, resource_witness, ref=resource_ref, report=report,
                candidate=asdict(comparison.candidate), budget=service.budget,
            ))
    record = Record.of(report)
    if resource_ref is not None and len(record.payload.encode()) > service.budget.max_total_bytes:
        raise ResourceLimit("APF resource and cohort report exceeds the output byte budget")
    return record
