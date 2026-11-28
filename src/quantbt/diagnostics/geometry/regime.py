"""Descriptive geometry on one complete candidate-by-state return panel."""

from itertools import combinations
from math import comb, fsum, isfinite


REGIME_GEOMETRY_SCHEMA = "quantbt.ri.regime_geometry_plan.v1"
REGIME_ROBUSTNESS_SCHEMA = "quantbt.ri.regime_geometry_plan.v2"
_PLAN_FIELDS = {"schema", "binding", "minimum_periods", "rank_tolerance", "basin_floor", "basin_tolerance"}


def _parameters(plan, binding):
    if (type(plan) is not dict or plan.keys() != _PLAN_FIELDS or plan["schema"] != REGIME_GEOMETRY_SCHEMA
            or plan["binding"] != binding):
        raise ValueError("geometry plan requires the exact bank, partition, ledger and metric")
    minimum = plan["minimum_periods"]
    tolerance, floor, basin_tolerance = (plan[k] for k in ("rank_tolerance", "basin_floor", "basin_tolerance"))
    if (type(minimum) is not int or minimum < 1
            or any(type(value) not in (int, float) or not isfinite(value)
                   for value in (tolerance, floor, basin_tolerance))
            or tolerance < 0 or basin_tolerance < 0):
        raise ValueError("geometry requires integer support and finite utility thresholds")
    return minimum, tolerance, floor, basin_tolerance


def _dispersion(matrix, state_weights, candidates):
    candidate_means = [fsum(weight * row[index] for row, weight in zip(matrix, state_weights, strict=True))
                       for index in range(candidates)]
    state_means = [fsum(row) / candidates for row in matrix]
    grand_mean = fsum(candidate_means) / candidates
    parameter = fsum((value - grand_mean) ** 2 for value in candidate_means) / candidates
    state = fsum(weight * (value - grand_mean) ** 2
                 for value, weight in zip(state_means, state_weights, strict=True))
    interaction = fsum(
        weight * fsum((value - candidate_mean - state_mean + grand_mean) ** 2
                      for value, candidate_mean in zip(row, candidate_means, strict=True)) / candidates
        for row, weight, state_mean in zip(matrix, state_weights, state_means, strict=True)
    )
    total = fsum((parameter, state, interaction))
    return dict(parameter=parameter, state=state, interaction=interaction, total=total,
                interaction_share=interaction / total if total else None,
                zero_total_reason=None if total else "CONSTANT_UTILITY"), candidate_means


def _reversals(left, right, tolerance):
    eligible = reversed_count = 0
    for i, j in combinations(range(len(left)), 2):
        a, b = left[i] - left[j], right[i] - right[j]
        if abs(a) > tolerance and abs(b) > tolerance:
            eligible += 1
            reversed_count += (a > 0) != (b > 0)
    return dict(eligible_pairs=eligible, reversed_pairs=reversed_count,
                excluded_pairs=comb(len(left), 2) - eligible,
                fraction=reversed_count / eligible if eligible else None)


def describe_regime_geometry(panel, plan, *, bank_id, ledger_snapshot_id, candidates, work_budget,
                             geometry=None, points=None):
    """Use exact comparable cells, registered thresholds and a fixed bank."""
    if type(plan) is dict and plan.get("schema") == REGIME_ROBUSTNESS_SCHEMA:
        from .regime_robustness import describe_robustness

        if geometry is None or points is None or not _PLAN_FIELDS <= plan.keys():
            raise ValueError("version-two geometry requires the source-bound effective points")
        base = {name: plan[name] for name in _PLAN_FIELDS} | {"schema": REGIME_GEOMETRY_SCHEMA}
        result = _describe_regime_geometry(panel, base, bank_id=bank_id, ledger_snapshot_id=ledger_snapshot_id,
                                           candidates=candidates, work_budget=work_budget)
        result["robustness"] = describe_robustness(panel, plan, result, geometry=geometry,
                                                    points=points, work_budget=work_budget)
        return result
    return _describe_regime_geometry(panel, plan, bank_id=bank_id, ledger_snapshot_id=ledger_snapshot_id,
                                     candidates=candidates, work_budget=work_budget)


def _describe_regime_geometry(panel, plan, *, bank_id, ledger_snapshot_id, candidates, work_budget):
    binding = dict(bank_id=bank_id, ledger_snapshot_id=ledger_snapshot_id,
                   partition_id=panel["partition_id"], metric=panel["metric"])
    minimum, tolerance, floor, basin_tolerance = _parameters(plan, binding)
    if (panel["metric"]["direction"] != "maximize" or panel["metric"]["estimator"] != "arithmetic_mean.v1"
            or panel["metric"]["unit"] != "decimal_return"):
        raise ValueError("geometry requires the existing maximizing arithmetic net return channel")
    occupied = [state for state in panel["states"] if state["expected_ids"]]
    empty_states = [state["state"] for state in panel["states"] if not state["expected_ids"]]
    support = [dict(state=state["state"], periods=len(state["expected_ids"]), status=(
                    "UNKNOWN_STATE" if state["state"] == "UNKNOWN" else "INSUFFICIENT_PERIODS"
                    if len(state["expected_ids"]) < minimum else "ELIGIBLE_PERIODS"))
               for state in occupied]
    missing = [
        dict(state=state["state"], candidate_id=cell["candidate_id"], evaluation_id=cell["evaluation_id"],
             source_ref=cell["source_ref"], reason=cell["status"])
        for state in occupied for cell in state["cells"] if cell["status"] != "COMPARABLE"
    ]
    output = dict(schema="quantbt.ri.regime_geometry.v1", binding=binding, candidate_ids=candidates,
                  support=support, empty_states=empty_states,
                  missing_probe_plan=dict(status="INPUTS_REQUIRED" if missing else "NO_MISSING_CELLS",
                                          requested_cells=missing, execution="SEPARATE_REGISTERED_PLAN"),
                  estimator="equal_candidate_occupancy_weighted_population.v1")
    if missing or any(row["status"] != "ELIGIBLE_PERIODS" for row in support) or len(candidates) < 2 or len(occupied) < 2:
        return dict(output, status="INSUFFICIENT_COMMON_SUPPORT", dispersion=None, gap=None, pairs=[], basins=[])
    if comb(len(candidates), 2) * comb(len(occupied), 2) > work_budget:
        raise ValueError("regime rank-pair comparisons exceed the diagnostic observation budget")
    if any([cell["candidate_id"] for cell in state["cells"]] != candidates for state in occupied):
        raise ValueError("regime geometry order must match the frozen bank")

    periods = sum(row["periods"] for row in support)
    weights = [row["periods"] / periods for row in support]
    matrix = [[cell["value"] for cell in state["cells"]] for state in occupied]
    names = [state["state"] for state in occupied]
    dispersion, means = _dispersion(matrix, weights, len(candidates))
    static = max(range(len(candidates)), key=means.__getitem__)
    leaders = [max(range(len(row)), key=row.__getitem__) for row in matrix]
    static_value = means[static]
    hindsight = fsum(weight * row[leader] for weight, row, leader in zip(weights, matrix, leaders, strict=True))
    gap = fsum(weight * (row[leader] - row[static])
               for weight, row, leader in zip(weights, matrix, leaders, strict=True))
    pairs = [dict(left=names[i], right=names[j], **_reversals(matrix[i], matrix[j], tolerance))
             for i, j in combinations(range(len(names)), 2)]
    basins = []
    for name, row, leader in zip(names, matrix, leaders, strict=True):
        members = [candidate for candidate, value in zip(candidates, row, strict=True)
                   if value >= max(floor, row[leader] - basin_tolerance)]
        basins.append(dict(state=name, candidates=members, design_mass=len(members) / len(candidates),
                           status="OBSERVED_BASIN" if members else "NO_ADMISSIBLE_BASIN"))
    return dict(output, status="DESCRIPTIVE_COMMON_SUPPORT", dispersion=dispersion, pairs=pairs, basins=basins,
                gap=dict(oracle=hindsight, static=static_value, value=gap, units="decimal_return",
                         static_candidate=candidates[static], tie_rule="FROZEN_BANK_ORDER",
                         state_choices=[dict(state=name, candidate_id=candidates[leader], weight=weight)
                                        for name, leader, weight in zip(names, leaders, weights, strict=True)],
                         claim="HINDSIGHT_COMMON_BANK"))
