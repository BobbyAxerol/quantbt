"""Bounded descriptive regime cells over a frozen continuous bank or one native reset fold."""

from collections import defaultdict
from math import isclose, isfinite
from statistics import mean

from quantbt.mode5.dossier.records import Record, require_text

from .regime_native_panel import RESET_PATH, RESET_SCHEMA, project_native_reset

_SCHEMA = "quantbt.ri.regime_parameter_panel.v1"
_PARTITION = "quantbt.ri.regime_scoring_partition.v1"
_PATHS = "quantbt.ri.regime_retained_candidate_paths.v1"
MODE5_RESET_SCHEMA = "quantbt.ri.mode5_reset_paths.v1"
MODE5_CONTINUOUS_SCHEMA = "quantbt.ri.mode5_continuous_paths.v1"
_METRIC = "net_simple_mean.v1"
_ESTIMATOR = "arithmetic_mean.v1"
_CHANNEL = "RETAINED_PERIOD_NET_SIMPLE_RETURN"
_PATH = "CONTINUOUS_ACCOUNT_ATTRIBUTION"


def _fields(value, names):
    if type(value) is not dict or value.keys() != set(names):
        raise ValueError("unexpected regime partition or retained path fields")


def _bounded_rows(rows, budget):
    if type(rows) is not list or len(rows) > budget:
        raise ValueError("regime partition or path rows exceed the declared budget")


def _partition(raw, admitted, budget):
    _fields(raw, ("schema", "binding", "axis_id", "states", "intervals"))
    if raw["schema"] != _PARTITION or raw["binding"] != _binding(admitted):
        raise ValueError("scoring partition differs from the exact authorized cohort and path")
    require_text(raw["axis_id"])
    states = raw["states"]
    _bounded_rows(states, budget)
    for state in states:
        require_text(state)
    if not states or len(set(states)) != len(states):
        raise ValueError("distinct declared regime states required")
    _bounded_rows(raw["intervals"], budget)
    declared = {state: [] for state in states}
    by_id = {}
    start = admitted["window"]["start_ns"]
    for row in raw["intervals"]:
        _fields(row, ("id", "start_ns", "end_ns", "state", "available_ns", "vintage"))
        require_text(row["id"])
        require_text(row["vintage"])
        if (any(type(row[key]) is not int for key in ("start_ns", "end_ns", "available_ns"))
                or row["id"] in by_id or type(row["state"]) is not str or row["state"] not in declared
                or row["start_ns"] != start or not row["available_ns"] <= start < row["end_ns"]):
            raise ValueError("ordered full partition with opening-available state evidence required")
        declared[row["state"]].append(row["id"])
        by_id[row["id"]] = row
        start = row["end_ns"]
    if start != admitted["window"]["end_ns"]:
        raise ValueError("scoring partition does not cover the exact declared window")
    return declared, by_id


def _binding(admitted):
    return {key: admitted[key] for key in ("context_id", "bank_id", "path_kind", "role", "window")}


def _valid_number(value):
    return type(value) in (int, float) and isfinite(value) and value >= -1


def _equal_metric(actual, expected):
    return isclose(actual, expected, rel_tol=1e-13, abs_tol=1e-15)


def _retained_path(path, observation, candidate_id, declared, intervals, metric_id):
    _fields(path, ("evaluation_id", "candidate_id", "source_ref", "samples", "cells"))
    if (path["candidate_id"], path["source_ref"]) != (candidate_id, observation.source_ref):
        raise ValueError("retained path differs from the original evaluation or effective candidate")
    samples = path["samples"]
    _bounded_rows(samples, len(intervals))
    values = {}
    supports = defaultdict(list)
    for index, sample in enumerate(samples):
        _fields(sample, ("interval_id", "net_simple_return"))
        key, value = sample["interval_id"], sample["net_simple_return"]
        if (type(key) is not str or key in values or key not in intervals or not _valid_number(value)):
            raise ValueError("retained sample falls outside the exact comparable partition")
        if value == -1 and index + 1 < len(samples):
            raise ValueError("retained path contains returns after its terminal loss")
        values[key] = value
        supports[intervals[key]["state"]].append(key)
    if list(values) != [key for key in intervals if key in values]:
        raise ValueError("retained samples must preserve the ordered partition")
    cells = path["cells"]
    _bounded_rows(cells, len(declared))
    measured = {}
    for row in cells:
        _fields(row, ("state", "interval_ids", "value"))
        state, support, value = row["state"], row["interval_ids"], row["value"]
        if (type(state) is not str or state not in declared or state in measured or not supports[state]
                or support != supports[state] or not _valid_number(value)
                or not _equal_metric(value, mean(values[key] for key in support))):
            raise ValueError("retained cell does not reconcile to its measured state support")
        measured[state] = row
    if len(values) == len(intervals):
        expected = observation.metrics.data[metric_id]
        if expected is None or not _equal_metric(mean(values.values()), expected):
            raise ValueError("complete retained path does not reconcile to the original metric")
    return measured


def _paths(raw, *, admitted, rows, declared, intervals, partition_id, budget, owner):
    schema = raw.get("schema") if type(raw) is dict else None
    supported = {RESET_SCHEMA: ("registration", "capture", "members"),
                 MODE5_RESET_SCHEMA: ("study", "environment_id"), MODE5_CONTINUOUS_SCHEMA: ("study",),
                 _PATHS: ("paths",)}
    fields = ("schema", "binding", "partition_id", "ledger_snapshot_id", "metric")
    _fields(raw, fields + supported.get(schema, ()))
    objective = admitted["objective"]
    metric = dict(objective, estimator=_ESTIMATOR, channel=_CHANNEL)
    allowed = (RESET_SCHEMA, MODE5_RESET_SCHEMA) if admitted["path_kind"] == RESET_PATH else (_PATHS, MODE5_CONTINUOUS_SCHEMA)
    if (schema not in allowed or raw["binding"] != _binding(admitted)
            or raw["partition_id"] != partition_id or raw["ledger_snapshot_id"] != admitted["ledger_snapshot_id"]
            or raw["metric"] != metric or (metric["metric_id"], metric["unit"]) != (_METRIC, "decimal_return")):
        raise ValueError("retained path metric, partition or trial ledger differs from its registered contract")
    provenance = {}
    if schema == RESET_SCHEMA:
        paths, native = project_native_reset(
            raw, admitted=admitted, intervals=intervals, rows=rows, budget=budget, equal=_equal_metric,
            context=owner.context)
        provenance["native_reset"] = native
    elif schema == MODE5_RESET_SCHEMA:
        from .regime_mode5_panel import project_mode5_reset

        paths, mode5 = project_mode5_reset(raw["study"], environment_id=raw["environment_id"],
            owner=owner, admitted=admitted, rows=rows, intervals=intervals)
        provenance["mode5_reset"] = mode5
    elif schema == MODE5_CONTINUOUS_SCHEMA:
        from .regime_mode5_continuous import project_mode5_continuous

        paths, mode5 = project_mode5_continuous(raw["study"], owner=owner, admitted=admitted,
                                               rows=rows, intervals=intervals)
        provenance["mode5_continuous"] = mode5
    else:
        paths = raw["paths"]
    _bounded_rows(paths, budget)
    eligible = {row["evaluation_id"]: row["candidate_id"] for row in admitted["coverage"]["attempts"]
                if row["eligibility"] == "ELIGIBLE_RETAINED_SCALAR"}
    observations = {row.evaluation_id: row for row in rows}
    retained = {}
    total = 0
    for path in paths:
        evaluation = path.get("evaluation_id") if type(path) is dict else None
        if type(evaluation) is not str or evaluation not in eligible or evaluation in retained:
            raise ValueError("retained path requires a distinct eligible original evaluation")
        measured = _retained_path(path, observations[evaluation], eligible[evaluation],
                                  declared, intervals, objective["metric_id"])
        total += len(path["samples"]) + len(path["cells"])
        if total > budget:
            raise ValueError("retained regime sample and cell budget exceeded")
        retained[evaluation] = dict(path_id=Record.of(path).identity, source_ref=path["source_ref"], measured=measured)
    return retained, metric, provenance


def _cell(candidate, evaluation, state, expected, path):
    measured = path["measured"].get(state) if path else None
    observed = measured["interval_ids"] if measured else []
    if not expected:
        status = "EMPTY_STATE"
    elif path is None:
        status = "RETAINED_PATH_UNAVAILABLE"
    elif measured is None:
        status = "RETAINED_CELL_UNAVAILABLE"
    elif observed != expected:
        status = "OBSERVED_SUBSET"
    else:
        status = "UNKNOWN_STATE" if state == "UNKNOWN" else "COMPARABLE"
    return dict(candidate_id=candidate, evaluation_id=evaluation, state=state,
                path_id=path["path_id"] if path else None, source_ref=path["source_ref"] if path else None,
                value=measured["value"] if measured else None, expected_count=len(expected),
                observed_ids=observed, rank=None, status=status)


def _ranks(cells, direction):
    comparable = [cell for cell in cells if cell["status"] == "COMPARABLE"]
    ordered = sorted(comparable, key=lambda cell: cell["value"], reverse=direction == "maximize")
    prior = None
    rank = 0
    for number, cell in enumerate(ordered, start=1):
        if prior != cell["value"]:
            prior, rank = cell["value"], number
        cell["rank"] = rank
    return len(ordered)


def describe_regime_panel(owner, admitted, rows, catalog, partition_ref, paths_ref):
    if admitted["path_kind"] not in (_PATH, RESET_PATH):
        raise ValueError("retained regime cells require an explicit supported account path")
    partition = catalog.require_ref(partition_ref)
    budget = owner.budget.max_observations
    declared, intervals = _partition(partition, admitted, budget)
    partition_id = Record.of(partition).identity
    retained, metric, provenance = _paths(catalog.require_ref(paths_ref), admitted=admitted, rows=rows,
                              declared=declared, intervals=intervals, partition_id=partition_id, budget=budget,
                              owner=owner)
    members = admitted["coverage"]["candidate_ids"]
    if len(members) * len(declared) > budget:
        raise ValueError("candidate-by-regime grid exceeds the declared report row budget")

    first_evaluation = {}
    for attempt in sorted(admitted["coverage"]["attempts"], key=lambda row: row["ordinal"]):
        if attempt["eligibility"] in ("ELIGIBLE_RETAINED_SCALAR", "PRIMARY_METRIC_UNAVAILABLE"):
            first_evaluation.setdefault(attempt["candidate_id"], attempt["evaluation_id"])
    active_axes = {row.point.identity: list(row.point.active_names) for row in rows}

    states = []
    for state, expected in declared.items():
        cells = []
        for candidate in members:
            evaluation = first_evaluation.get(candidate)
            cell = _cell(candidate, evaluation, state, expected, retained.get(evaluation))
            cells.append(dict(cell, active_axes=active_axes.get(candidate)))
        ranked = _ranks(cells, metric["direction"])
        states.append(dict(state=state, expected_ids=expected, comparable_candidates=ranked,
                           adverse_values=sum(cell["rank"] is not None and cell["value"] < 0 for cell in cells),
                           cells=cells))
    representatives = set(first_evaluation.values())
    qualified = sum(state["comparable_candidates"] for state in states)
    expected = sum(len(members) for state in states if state["expected_ids"] and state["state"] != "UNKNOWN")
    return dict(schema=_SCHEMA, status="COMPLETE" if qualified and qualified == expected else
                "PARTIAL" if qualified else "UNAVAILABLE",
                partition_id=partition_id, partition_ref=partition_ref, paths_ref=paths_ref,
                axis_id=partition["axis_id"], metric=metric, usage="DESCRIPTIVE_DEVELOPMENT_ONLY",
                evaluation_rule="FIRST_COMPLETE_EXACT_WINDOW_ATTEMPT_IN_FROZEN_LEDGER",
                ranking_rule="COMPETITION_RANK_ON_EXACT_STATE_SUPPORT",
                source_paths=[dict(evaluation_id=evaluation, path_id=path["path_id"],
                                   disposition="REPRESENTATIVE" if evaluation in representatives
                                   else "SECONDARY_EVALUATION")
                              for evaluation, path in retained.items()],
                states=states) | provenance
