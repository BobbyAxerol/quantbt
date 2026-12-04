"""Read-side gross-exposure qualification, not a leverage or margin engine."""
from decimal import Decimal, localcontext
from math import isfinite

from .risk_inputs import ObservationIndex, validate_risk_inputs


def _observation(interval, inputs, plan, policy):
    start, end = interval
    capital = inputs["capital"].at(start, plan.asof_ns)
    exposure = inputs["exposure"].at(start, plan.asof_ns)
    reasons = []
    for name, row in (("CAPITAL", capital), ("EXPOSURE", exposure)):
        if row is None:
            reasons.append(name + "_OBSERVATION_MISSING")
        else:
            if start - row["time_ns"] > policy.maximum_age_ns:
                reasons.append(name + "_OBSERVATION_STALE")
            if row["currency"] != plan.risk_numeraire:
                reasons.append(name + "_RISK_NUMERAIRE_REQUALIFICATION_REQUIRED")
    if capital is not None and capital["capital"] <= 0:
        reasons.append("NONPOSITIVE_DECLARED_CAPITAL")
    if exposure is not None and exposure["measure_id"] != policy.measure_id:
        reasons.append("EXPOSURE_MEASURE_REQUALIFICATION_REQUIRED")
    ratio = None
    if not reasons:
        with localcontext() as context:
            context.prec = 34
            ratio = float(Decimal(str(exposure["gross_notional"])) / Decimal(str(capital["capital"])))
        if not isfinite(ratio):
            ratio = None
            reasons.append("GROSS_CAPITAL_RATIO_NONFINITE")
        elif ratio == 0 and exposure["gross_notional"] > 0:
            ratio = None
            reasons.append("GROSS_CAPITAL_RATIO_UNREPRESENTABLE")
    return dict(period_start_ns=start, period_end_ns=end,
        status="SUPPORTED" if not reasons else "UNAVAILABLE", ratio=ratio,
        capital_observation=capital, exposure_observation=exposure, reasons=sorted(reasons))


def _equal_ratio(left, right):
    values = [Decimal(str(row[name][field])) for row, name, field in (
        (left, "exposure_observation", "gross_notional"), (left, "capital_observation", "capital"),
        (right, "exposure_observation", "gross_notional"), (right, "capital_observation", "capital"))]
    with localcontext() as context:
        context.prec = max(28, sum(len(v.as_tuple().digits) for v in values) + 2)
        return values[0] * values[3] == values[2] * values[1]


def qualify_risk(bundles, panels, plan, policy, pairs):
    raw = validate_risk_inputs(bundles, policy)
    runs, lookups = [], []
    for bundle, panel, rows in zip(bundles, panels, raw):
        indexes = {name: ObservationIndex(values) for name, values in rows.items()}
        intervals = sorted({(r["period_start_ns"], r["period_end_ns"]) for r in panel.data["rows"]
            if r["simple_net_return"] is not None and not r["reasons"]
            and r["data_role"] in plan.allowed_roles and r["stage"] in plan.allowed_stages})
        observations = [_observation(interval, indexes, plan, policy) for interval in intervals]
        lookup = {(r["period_start_ns"], r["period_end_ns"]): r for r in observations}
        lookups.append(lookup)
        ratios = [r["ratio"] for r in observations if r["ratio"] is not None]
        runs.append(dict(run_key=bundle.manifest.record.data["key"], observations=observations,
            requested_intervals=len(observations), supported_intervals=len(ratios),
            ratio_min=min(ratios) if ratios else None, ratio_max=max(ratios) if ratios else None))
    indexes = {bundle.manifest.key: i for i, bundle in enumerate(bundles)}
    from .contracts import RunKey
    counts = dict(MATCHED_DECLARED_GROSS_BASIS=0, DIFFERENT_AS_RUN_RISK_SIZING=0, UNAVAILABLE=0)
    for pair in pairs:
        left = lookups[indexes[RunKey(**pair["left"])]]
        right = lookups[indexes[RunKey(**pair["right"])]]
        supported = ratio_differences = policy_differences = capital_differences = 0
        reasons = set()
        for interval in pair["eligible_intervals"]:
            a, b = left[tuple(interval)], right[tuple(interval)]
            reasons.update(a["reasons"] + b["reasons"])
            if a["ratio"] is None or b["ratio"] is None:
                continue
            supported += 1
            ratio_differences += not _equal_ratio(a, b)
            policy_differences += a["exposure_observation"]["sizing_policy_digest"] != b["exposure_observation"]["sizing_policy_digest"]
            capital_differences += Decimal(str(a["capital_observation"]["capital"])) != Decimal(str(b["capital_observation"]["capital"]))
        requested = len(pair["eligible_intervals"])
        if ratio_differences or policy_differences:
            status = "DIFFERENT_AS_RUN_RISK_SIZING"
        elif supported != requested or not requested:
            status = "UNAVAILABLE"
        else:
            status = "MATCHED_DECLARED_GROSS_BASIS"
        if not requested:
            reasons.add("NO_ELIGIBLE_PAIRED_INTERVALS")
        if ratio_differences:
            reasons.add("DECLARED_GROSS_CAPITAL_RATIOS_DIFFER")
        if policy_differences:
            reasons.add("DECLARED_SIZING_POLICIES_DIFFER")
        pair["risk_qualification"] = dict(status=status, requested_intervals=requested,
            supported_intervals=supported, unsupported_intervals=requested-supported,
            ratio_difference_intervals=ratio_differences, policy_difference_intervals=policy_differences,
            capital_difference_intervals=capital_differences, reasons=sorted(reasons))
        counts[status] += 1
        if status != "MATCHED_DECLARED_GROSS_BASIS":
            pair["warnings"] = sorted(set(pair["warnings"] + ["RISK_SIZING_" + status, *reasons]))
            if pair["status"] == "SUPPORTED_COMPARISON":
                pair["status"] = "DESCRIPTIVE_ONLY"
            if plan.purpose == "CONTRIBUTION":
                pair["reasons"] = sorted(set(pair["reasons"] + ["RISK_STANDARDIZATION_OR_ACTUAL_JOINT_REPLAY_REQUIRED"]))
                if pair["status"] != "INSUFFICIENT_OVERLAP":
                    pair["status"] = "BLOCKED_COMPARISON"
    return dict(schema="quantbt.apf_risk_comparison.v1", policy_id=policy.identity,
        measure_id=policy.measure_id, maximum_age_ns=policy.maximum_age_ns, counts=counts, runs=runs,
        reasons=sorted({reason for pair in pairs for reason in pair["risk_qualification"]["reasons"]}),
        limitations=["Ratios are declared pre-period gross notional / capital, not configured margin leverage.",
            "Matched declared gross basis is not equivalent market, liquidity, margin or option risk.",
            "Provenance is a declared source snapshot, not authenticated venue history.",
            "No returns, allocation, capital, exposure or risk are rescaled."])
