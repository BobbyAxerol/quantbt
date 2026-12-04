"""Exact-interval panels and train/evaluation rights for read-only APF research."""
import numpy as np

from .contracts import RunKey
from .errors import EvidenceError, ResourceLimit
from .results import APFResult


def series_map(result):
    if not isinstance(result, APFResult):
        raise TypeError("qualified immutable APFResult required")
    data = result.record.data
    if len(data["series"]) > 16:
        raise ResourceLimit("APF research supports at most 16 explicitly pinned series")
    return {RunKey(**s["manifest"]["key"]): s for s in data["series"]}


def logical_key(key):
    return (key.source_namespace, key.producer_id, key.run_id)


def aligned(result, keys, start, end):
    series = series_map(result)
    plan = result.record.data["plan"]
    if end > plan["asof_ns"]:
        raise EvidenceError("evaluation end is beyond the qualified knowledge frontier")
    columns, excluded = [], []
    for key in keys:
        if key not in series:
            raise EvidenceError("exact pinned run missing from qualified panel")
        s = series[key]
        clock = s["manifest"]["clock"]
        if clock["calendar"] != plan["calendar"] or clock["frequency_ns"] != plan["frequency_ns"]:
            raise EvidenceError("incompatible calendar/frequency; explicit requalification/resampling required")
        if plan["purpose"] in {"CONTRIBUTION","REPLICATION"} and s["manifest"]["economics"]["risk_numeraire"] != plan["risk_numeraire"]:
            raise EvidenceError("risk numeraire must be qualified before contribution/replication")
        rows = {}
        denied = 0
        for r in s["panel"]["rows"]:
            if not start <= r["period_start_ns"] < r["period_end_ns"] <= end:
                continue
            valid = (r["simple_net_return"] is not None and not r["reasons"] and
                r["data_role"] in plan["allowed_roles"] and r["stage"] in plan["allowed_stages"] and
                r["available_at_ns"] <= plan["asof_ns"])
            if valid:
                rows[(r["period_start_ns"],r["period_end_ns"])] = r
            else:
                denied += 1
        columns.append(rows)
        excluded.append(dict(run=key.identity,invalid_or_ineligible_rows=denied))
    common = sorted(set.intersection(*(set(c) for c in columns))) if columns else []
    if len(common) > 32768:
        raise ResourceLimit("research panel exceeds 32768 intervals; narrow the explicit window")
    frequency = plan["frequency_ns"]
    complete = bool(common and common[0][0] == start and common[-1][1] == end and frequency is not None and
        all(b-a == frequency for a,b in common) and
        all(a[1] == b[0] for a,b in zip(common,common[1:])))
    values = np.array([[c[i]["simple_net_return"] for c in columns] for i in common],dtype=float).reshape(len(common),len(keys))
    return dict(intervals=common, values=values, rows=[[c[i] for i in common] for c in columns],
        series=[series[k] for k in keys], complete=complete, excluded=excluded,
        frequency_ns=frequency, snapshot_id=result.record.data["snapshot_id"], keys=keys)


def training_keys(training, evaluation_series, keys, cutoff):
    if training.record.data["plan"]["asof_ns"] > cutoff:
        raise EvidenceError("training must be a separately available prefix snapshot, not a full-run row slice")
    prior = series_map(training)
    resolved = []
    for key in keys:
        matches = [k for k in prior if logical_key(k) == logical_key(key)]
        if len(matches) != 1:
            raise EvidenceError("one explicit training vintage per logical run required")
        old = prior[matches[0]]["manifest"]
        current = evaluation_series[key]["manifest"]
        if old["alpha"] != current["alpha"] or old["economics"] != current["economics"]:
            raise EvidenceError("training alpha/parameter/economic contract differs; refit with an explicit compatible recipe")
        if old["clock"]["available_at_ns"] > cutoff:
            raise EvidenceError("training vintage was not available at fit cutoff")
        resolved.append(matches[0])
    return tuple(resolved)


def compatible_plans(training, evaluation):
    a,b = training.record.data["plan"],evaluation.record.data["plan"]
    fields = ("reporting_currency","risk_numeraire","calendar","frequency_ns","normalization","year_days")
    if any(a[k] != b[k] for k in fields):
        raise EvidenceError("training/evaluation normalized reporting contracts differ; requalification required")
