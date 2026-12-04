"""Cold study evidence and descriptive reporting; never selects or executes."""
from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import fields, is_dataclass
from enum import Enum
import json
import math

import numpy as np
import pandas as pd

from quantbt.core.research_audit import ColumnarResearchTableV1, _canonical_value
from quantbt.diagnostics import ResearchDecisionReport
from quantbt.diagnostics.access import AccessPolicy
from tools.q121_runtime.wfo163_observation_compare import snapshot


def values(value):
    """Expose declared fields and numeric buffers, without repr or pickle."""
    if value is pd.NaT or value is pd.NA:
        return dict(pandas_null="NaT" if value is pd.NaT else "NA")
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (pd.Series, pd.DataFrame)):
        index = (value.index.as_unit("ns").asi8 if isinstance(value.index, pd.DatetimeIndex)
            else values(tuple(value.index)))
        if isinstance(value, pd.DataFrame):
            return dict(index=index, columns=values(tuple(value.columns)),
                data=tuple(values(value.iloc[:, i].to_numpy()) for i in range(value.shape[1])))
        return dict(index=index, values=values(value.to_numpy()), columns=None)
    if isinstance(value, np.ndarray) and value.dtype.hasobject:
        return dict(array_dtype="object", shape=value.shape,
            items=tuple(values(v) for v in value.flat))
    if is_dataclass(value):
        return {f.name: values(getattr(value, f.name)) for f in fields(value)}
    if isinstance(value, Mapping):
        return {str(k): values(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return tuple(values(v) for v in value)
    if type(value).__module__ == "_quantbt_native":
        return {k: values(getattr(value, k)) for k in dir(value)
            if not k.startswith("_") and not callable(getattr(value, k))}
    return value


def save(path, value):
    # JSON reports retain nonfinite values explicitly using the shared codec.
    def readable(item):
        if isinstance(item, Mapping):
            return {str(k): readable(v) for k, v in item.items()}
        if isinstance(item, (list, tuple)):
            return [readable(v) for v in item]
        if isinstance(item, float) and not math.isfinite(item):
            return _canonical_value(item)
        return item
    with path.open("x") as stream:
        json.dump(readable(value), stream, sort_keys=True, indent=2, allow_nan=False,
            default=lambda v: _canonical_value(values(v)))
        stream.write("\n")


def retain(archive, key, value):
    archive.append(ColumnarResearchTableV1.from_records(table_name="study_evidence",
        chunk_id=key, records=[dict(label=key, payload=values(value))]))


TA_ECONOMICS = ("equity", "returns", "positions", "fees", "funding", "margin",
    "initial_capital", "liquidated", "liquidation_bar")
NATIVE_ECONOMICS = ("nav", "balance_keys", "balance_counts", "position_keys",
    "position_lots", "position_basis", "position_realized_counts")
SCORE_ECONOMICS = ("end_times_ns", "nav", "unit_nav", "returns", "valid",
    "sample_status", "sample_reasons", "opening_at_ns", "opening_nav", "status",
    "reason", "original_fill_count", "bankruptcy_at_ns")


def retain_account(archive, label, result):
    if hasattr(result, "native"):
        payload = dict(native=values(result.native), score=values(result.score),
            observations=values(result.observation_history.buffers))
    else:
        payload = {k: values(getattr(result, k)) for k in TA_ECONOMICS}
        for name in ("fills", "orders", "trades"):
            if hasattr(result, name):
                payload[name] = values(getattr(result, name))
            elif name+"_report" in result.metadata:
                payload[name+"_report"] = values(result.metadata[name+"_report"])
            else:
                payload[name] = dict(status="NOT_SUPPLIED")
    retain(archive, label, payload)


def account_parity(left, right):
    """Compare economics only: retention changes reporting and source IDs."""
    if hasattr(left, "native"):
        a = dict(native={k: snapshot(getattr(left.native, k)) for k in NATIVE_ECONOMICS},
            score={k: snapshot(getattr(left.score, k)) for k in SCORE_ECONOMICS})
        b = dict(native={k: snapshot(getattr(right.native, k)) for k in NATIVE_ECONOMICS},
            score={k: snapshot(getattr(right.score, k)) for k in SCORE_ECONOMICS})
    else:
        a = {k: snapshot(values(getattr(left, k))) for k in TA_ECONOMICS}
        b = {k: snapshot(values(getattr(right, k))) for k in TA_ECONOMICS}
    if a != b:
        raise AssertionError("declared score/audit economic fields differ")
    return dict(status="PASS", fields=list(SCORE_ECONOMICS if hasattr(left, "native")
        else TA_ECONOMICS), native_fields=list(NATIVE_ECONOMICS) if hasattr(left, "native") else [])


def check_attempts(artifact, mode, folds):
    groups, statuses, ids, analysis_rows = Counter(), Counter(), set(), 0
    for chunk in artifact.chunks("trials"):
        for row in chunk.to_records():
            # Legacy Mode5 appends selection/analysis rows to the trial table.
            # Keep those archived, but never count them as optimizer attempts.
            if mode == "mode5" and row["record_ordinal"] >= 256:
                analysis_rows += 1
                continue
            group = row["study_id"] if mode == "mode4" else 0
            key = (group, row["trial_id"])
            if key in ids or not 0 <= row["trial_id"] < (128 if mode == "mode4" else 256):
                raise AssertionError("duplicate attempted disposition")
            ids.add(key)
            groups[group] += 1
            statuses[row["status"]] += 1
    expected = ({f.fold_id: 128 for f in folds} if mode == "mode4" else {0: 256})
    if dict(groups) != expected:
        raise AssertionError(f"incomplete attempted ledger: {dict(groups)} != {expected}")
    return dict(attempts=sum(groups.values()), by_study=dict(groups), dispositions=dict(statuses),
        separately_retained_post_search_rows=analysis_rows)


def support_counts(detail, records):
    """Keep support masks and their full fold denominator, including missing data."""
    payload = detail["payload"]
    rows = payload["rows"]
    total_ids = list(dict.fromkeys(str(r["fold_id"]) for population in (
        payload.get("roster", ()), records, rows) for r in population))
    learned = [r for r in records if r["meta_proposal_uses_past_matured_forward"]]
    learned_ids = {str(r["fold_id"]) for r in learned}
    matured = [r["matured_origins"] for r in learned]
    paired = [r for r in rows if r.get("status") == "OBSERVED" and all(
        ((r.get("policies") or {}).get(p) or {}).get("measurement_status") == "VALID"
        for p in ("native", "applied"))]
    active = [r for r in paired if all(
        (activity := ((r["policies"][p].get("observations") or {}).get(
            "selected_forward") or {}).get("activity_count")) is not None and activity > 0
        for p in ("native", "applied"))]
    learned_paired = [r for r in paired if str(r["fold_id"]) in learned_ids]
    learned_active = [r for r in active if str(r["fold_id"]) in learned_ids]
    paired_ids = {str(r["fold_id"]) for r in paired}
    missing_ids = [fold_id for fold_id in total_ids if fold_id not in paired_ids]
    rows_by_id = {str(r["fold_id"]): r for r in rows}
    missing = []
    for fold_id in missing_ids:
        row = rows_by_id.get(fold_id)
        row_status = (row.get("status") or "NONE") if row is not None else "MISSING_FOLD_RECORD"
        policies = {}
        for policy in ("native", "applied"):
            source = ((row.get("policies") or {}).get(policy) or {}) if row is not None else {}
            observations = source.get("observations") or {}
            missing_operands = dict(source.get("missing_operands") or {})
            measurements = {}
            for name in ("anchor_is", "selected_is", "anchor_forward", "selected_forward"):
                observation = observations.get(name) or {}
                status = observation.get("status") or missing_operands.get(name) or "NONE"
                reason = observation.get("reason")
                if status != "VALID" and reason is None:
                    reason = (row_status if row_status != "OBSERVED" else
                        "MISSING_POLICY" if not source else
                        "MISSING_MEASUREMENT" if status == "NONE" else status)
                if status != "VALID":
                    missing_operands.setdefault(name, status)
                measurements[name] = dict(identity=observation.get("identity"),
                    output_ref=observation.get("output_ref"), status=status, reason=reason,
                    raw_sharpe=observation.get("raw_sharpe"))
            policies[policy] = dict(evaluation_id=source.get("evaluation_id"),
                measurement_status=source.get("measurement_status") or "NONE",
                reason=source.get("measurement_reason") or source.get("reason") or (
                    row_status if row_status != "OBSERVED" else
                    "MISSING_POLICY" if not source else None),
                missing_operands=missing_operands, measurements=measurements)
        missing.append(dict(fold_id=fold_id, row_status=row_status, policies=policies))

    def span(population):
        origins = [pd.Timestamp(r["origin"]) for r in population]
        return (max(origins)-min(origins)).total_seconds()/86400 if origins else 0.
    reasons = []
    if not matured or min(matured) < 12:
        reasons.append("NO_FIT_WITH_AT_LEAST_12_ACTUAL_MATURED_ORIGINS")
    if len(learned_paired) < 12 or span(learned_paired) < 365:
        reasons.append("LEARNED_PAIRED_VALID_SUPPORT_BELOW_12_OR_365_DAYS")
    if len(learned_active) < 12 or span(learned_active) < 365:
        reasons.append("LEARNED_PAIRED_ACTIVE_SUPPORT_BELOW_12_OR_365_DAYS")
    return dict(status="INCONCLUSIVE" if reasons else "SUPPORTED_DESCRIPTIVE_ONLY",
        shortfalls=reasons, learned_origins=len(learned),
        total_fold_ids=total_ids, total_folds=len(total_ids),
        total_calendar_origins=len(payload.get("roster", rows)),
        missing_paired_fold_ids=missing_ids, missing_paired_origins=len(missing_ids),
        missing_paired_measurements=missing,
        minimum_actual_matured_before_fit=min(matured) if matured else None,
        paired_origins=len(paired), paired_origin_span_days=span(paired),
        paired_active_origins=len(active), paired_active_origin_span_days=span(active),
        paired_fold_ids=[r["fold_id"] for r in paired],
        learned_paired_origins=len(learned_paired), learned_paired_origin_span_days=span(learned_paired),
        learned_paired_fold_ids=[r["fold_id"] for r in learned_paired],
        learned_paired_active_origins=len(learned_active),
        learned_paired_active_origin_span_days=span(learned_active),
        learned_paired_active_fold_ids=[r["fold_id"] for r in learned_active],
        uncertainty="NOT_ESTIMATED_NO_REGISTERED_CI_PROTOCOL")


def report_mode4(result, output):
    meta = result.metadata["walk_forward"]["meta_selection"]
    revisions = meta["observed_revisions"]
    cutoff = max(r.revision_available_at.value for r in revisions)+1
    access = AccessPolicy("q121163-historical-counterfactual-diagnostics-v1",
        ("diagnostic_development",), tuple(sorted({r.task.corpus_id for r in revisions})),
        int(cutoff), "diagnostic")
    report = ResearchDecisionReport.from_result(result, access=access,
        source_ref=str(output/"evidence"), role="diagnostic_development",
        max_report_bytes=16*1024**2)
    detail = report.to_dict(private=True, detail=True)
    save(output/"decision-report.json", detail)
    (output/"decision-report.md").write_text(report.to_markdown(private=True, detail=True))
    return support_counts(detail, meta["records"])
