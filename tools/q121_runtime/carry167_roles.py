"""Four frozen engineering roles on the original Carry calendar, no search."""
from dataclasses import replace
import math
import re

PARAMS = dict(funding_lookback=33, entry_bps=1.2)
CASES = ("early-score", "late-score", "forward-score", "late-audit")
CLOCKS = {
    "early-score": (1577923200000000000, 1640995200000000000, 730),
    "late-score": (1648857600000000000, 1711929600000000000, 730),
    "forward-score": (1711929600000000000, 1714521600000000000, 30),
    "late-audit": (1648857600000000000, 1711929600000000000, 730),
}
SCORE_FIELDS = ("end_times_ns", "nav", "unit_nav", "returns", "valid", "sample_status", "sample_reasons",
    "opening_at_ns", "opening_nav", "status", "reason", "original_fill_count", "bankruptcy_at_ns",
    "raw_sharpe", "total_return", "mean_return", "max_drawdown")


def specification(name):
    if type(name) is not str or name not in CASES: raise ValueError("exact registered Carry role required")
    return dict(case=name, params=dict(PARAMS), retention="audit" if name == "late-audit" else "score",
        fold=0 if name == "early-score" else 27, window="forward" if name == "forward-score" else "IS",
        financial_invocations=1, optimizer_proposals=0)


def check_projection(name, value):
    spec = specification(name)
    opening, closing, days = CLOCKS[name]
    if (type(value) is not dict or any(type(value.get(key)) is not int for key in (
            "opening_at_ns", "closing_at_ns", "daily_endpoints"))
            or (value["opening_at_ns"], value["closing_at_ns"], value["daily_endpoints"], value.get("retention"))
            != (opening, closing, days, spec["retention"])):
        raise ValueError("unchanged original role clocks/retention required")


def inputs(name):
    from types import SimpleNamespace
    from .carry167_live_pilot import OLD, verify_prepared_inputs
    from .carry167_pilot_inputs import load_inputs, payload
    from .wfo163_risk_probe import original_calendar
    from quantbt.optimization.meta_selection.observer import market_signature
    spec = specification(name)
    verify_prepared_inputs()
    frame, facts, prepared = load_inputs(SimpleNamespace(lane=OLD))
    endpoint, window = payload(frame, facts, "mid-audit" if spec["fold"] == 0 else "late-audit")
    if spec["window"] == "forward":
        index = original_calendar(frame.index)[27].test_index
        window = replace(window, index=index, source_signature=market_signature(frame, index))
    return frame, facts, endpoint, replace(window, params=spec["params"])


def parity_payload(result):
    """Declared score and terminal account fields, independent of audit detail."""
    return dict(score={key: getattr(result.score, key) for key in SCORE_FIELDS},
        native_economics={key: getattr(result.native, key) for key in (
            "nav", "balance_keys", "balance_counts", "position_keys", "position_lots",
            "position_basis", "position_realized_counts")})


def validate_score(score, projection):
    """Undefined Sharpe may remain null; invalid/bankrupt accounts cannot pass."""
    import numpy as np
    from quantbt.metrics.financial_wfo import FinancialWfoStatus as Status
    if (type(score.status) is not Status or score.status not in (Status.VALID, Status.ZERO_VARIANCE, Status.INSUFFICIENT)
            or score.bankruptcy_at_ns is not None or score.sample_count != projection["daily_endpoints"]
            or score.opening_at_ns != projection["opening_at_ns"] or not score.valid.all()
            or score.opening_nav is None or not math.isfinite(score.opening_nav) or score.opening_nav <= 0
            or not (np.isfinite(score.nav) & (score.nav > 0)).all()
            or len(score.sample_status) != score.sample_count
            or any(type(s) is not Status or s is not Status.VALID for s in score.sample_status)):
        raise ValueError("invalid/bankrupt/incomplete role measurement retained, not PASS")
    raw = score.raw_sharpe
    if ((score.status is Status.VALID and (raw is None or not math.isfinite(raw)))
            or (score.status is not Status.VALID and raw is not None)):
        raise ValueError("undefined Sharpe must remain null; valid Sharpe must be finite")


def reconcile(rows):
    if type(rows) is not dict or set(rows) != set(CASES): raise ValueError("complete exact four-role roster required")
    for name, value in rows.items():
        spec = specification(name)
        if (type(value) is not dict or value.get("status") != "PASS_CURRENT_REFERENCE_ROLE_CONTROL" or value.get("params") != PARAMS
                or type(value.get("native_invocations")) is not int or value["native_invocations"] != 1
                or type(value.get("optimizer_proposals")) is not int or value["optimizer_proposals"] != 0 or value.get("case") != name
                or value.get("retention") != spec["retention"]
                or type(value.get("parity_sha256")) is not str
                or re.fullmatch(r"[0-9a-f]{64}", value["parity_sha256"]) is None
                or type(value.get("archive")) is not dict
                or value["archive"].get("schema") != "quantbt.q121167.complete_study_archive.native_refs.v1"):
            raise ValueError("complete role source/account/archive disposition required")
        check_projection(name, value["projection"])
    if (rows["late-score"]["parity_sha256"] != rows["late-audit"]["parity_sha256"]
            or rows["late-audit"].get("independent_fill_oracle_passed") is not True):
        raise ValueError("late score/audit accounting/measurement parity required")
    return dict(status="PASS_FOUR_REFERENCE_ROLE_CONTROLS_NOT_FULL_STUDY", native_invocations=4,
        optimizer_proposals=0, same_window_score_audit_pairs=1, full_study_admitted=False,
        whole_phase_qualified=False, timing_scope="INSTRUMENTED_ROLE_DIAGNOSTIC_NOT_MATCHED_SPEEDUP")
