"""State, tail and closing exposure provenance for an existing APF comparison."""

from collections import Counter, defaultdict
from math import fsum

from quantbt.mode5.diagnostics.identity import digest


def interval_rows_by_run(series):
    return [{(row["period_start_ns"], row["period_end_ns"]): row for row in run["panel"]["rows"]}
            for run in series]


def _closing_exposure(row, plan):
    if row is None:
        return "EXACT_INTERVAL_ROW_MISSING"
    if row["stage"] not in plan.allowed_stages or row["data_role"] not in plan.allowed_roles:
        return "ROLE_OR_STAGE_EXCLUDED"
    if row["valuation_available_at_ns"] > plan.asof_ns:
        return "CLOSING_EXPOSURE_NOT_AVAILABLE_AT_CUTOFF"
    if row["valuation_status"] != "VALID":
        return "CLOSING_VALUATION_" + row["valuation_status"]
    if row["active_exposure"] is None:
        return "CLOSING_EXPOSURE_NOT_SUPPLIED"
    return "FLAT" if row["active_exposure"] == 0 else "ACTIVE"


def _state_coverage(periods, by_run, plan):
    samples = [Counter() for _ in by_run]
    missing = [Counter() for _ in by_run]
    reasons = Counter()
    observed = 0
    for period in periods:
        interval = period["start_ns"], period["end_ns"]
        observed += period["eligible"]
        for exclusion in period["exclusions"]:
            reasons.update(exclusion["reasons"])
        for column, rows in enumerate(by_run):
            state = _closing_exposure(rows.get(interval), plan)
            if state == "ACTIVE" or state == "FLAT":
                samples[column][state.lower()] += 1
                samples[column]["matched_return"] += period["eligible"]
            else:
                missing[column][state] += 1
    return dict(scheduled=len(periods), matched_returns=observed, excluded_returns=len(periods) - observed,
                sleeve_exclusion_reasons=dict(reasons), exposure_by_sleeve=[
                    dict(column=column, active_samples=found["active"], flat_samples=found["flat"],
                         matched_return_samples=found["matched_return"], missing_samples=sum(absent.values()),
                         missing_reasons=dict(absent)) for column, (found, absent) in enumerate(
                        zip(samples, missing, strict=True))])


def _crowding(series, weights):
    lineages = defaultdict(list)
    for column, run in enumerate(series):
        manifest = run["manifest"]
        lineage = manifest["alpha"]["lineage_id"]
        lineages[lineage].append(dict(column=column, run=manifest["key"], baseline_weight=float(weights[column]),
                                      manifest=run["panel"]["manifest_id"]))
    return dict(lineage=dict(status="DECLARED_MANIFEST_LINEAGE_ONLY", groups=[
            dict(lineage_id=key, members=members,
                 summed_baseline_weight=fsum(member["baseline_weight"] for member in members))
            for key, members in lineages.items()]),
        collateral=dict(status="UNAVAILABLE", reason="AUTHORITATIVE_COMMON_COLLATERAL_SOURCE_REQUIRED"),
        venue=dict(status="UNAVAILABLE", reason="AUTHORITATIVE_COMMON_VENUE_SOURCE_REQUIRED"))


def describe_regime_cohort(periods, series, by_run, plan, weights, recipe):
    """Attach coverage to the exact returns and state mask already used by APF."""
    by_state = {"UNKNOWN": []}
    for period in periods:
        by_state.setdefault(period["label"], []).append(period)
    coverage = {label: _state_coverage(rows, by_run, plan) for label, rows in by_state.items()}
    observed = sum(item["matched_returns"] for item in coverage.values())
    state_known = len(periods) - len(by_state["UNKNOWN"])
    mask = [[row["start_ns"], row["end_ns"], row["eligible"], row["state_ref"], row["label"]]
            for row in periods]
    scope = "OBSERVED_COHORT_ONLY"
    if observed == len(periods) and state_known == len(periods):
        scope = "COMPLETE_REGISTERED_COHORT"
    if not observed:
        scope = "UNAVAILABLE"
    return dict(schema="quantbt.apf.regime_cohort_audit.v1", status=scope,
        calendar=dict(scheduled=len(periods), matched_returns=observed,
                      excluded_returns=len(periods)-observed, state_known=state_known,
                      states_unknown=len(periods)-state_known, mask_sha256=digest(mask)),
        by_state=coverage, exposure_clock="AVAILABLE_VALID_EXACT_INTERVAL_CLOSING_MARK",
        covariance_population="JOINT_ELIGIBLE_ARITHMETIC_RETURNS_DDOF0",
        tail_populations=dict(common_return_rows=observed, mass=recipe.tail_mass,
            within_state=dict(cohort="COMMON_ELIGIBLE_ROWS_IN_STATE", threshold="WITHIN_STATE_QUANTILE",
                              ties="INCLUSIVE", counts_by_state={label: row["matched_returns"]
                                                             for label, row in coverage.items()}),
            fixed_baseline=dict(cohort="COMMON_ELIGIBLE_ROWS", threshold="FULL_OBSERVED_BASELINE_QUANTILE",
                                state_conditioning="AFTER_FIXING_BASELINE_THRESHOLD", ties="INCLUSIVE"),
            own_tail=dict(cohort="COMMON_ELIGIBLE_ROWS", threshold="EACH_PATH_OWN_TAIL_MASS",
                          tail_weight="FRACTIONAL_BOUNDARY_ATOM")),
        crowding=_crowding(series, weights),
        portfolio_economics="HYPOTHETICAL_FIXED_WEIGHT_SLEEVE_MIXTURE",
        physical_risk=dict(status="UNAVAILABLE", reason="EXACT_SCOPE_NATIVE_TELEMETRY_REQUIRED"),
        crisis_inference=dict(status="UNAVAILABLE", reason=(
            "JOINT_RETURN_OR_STATE_COVERAGE_MISSING" if scope != "COMPLETE_REGISTERED_COHORT"
            else "DESCRIPTIVE_SAMPLE_AND_REPLAY_AUTHORITY_ONLY")))
