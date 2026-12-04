"""Source-bound dense engineering roles using the unchanged execution writer."""
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from tools.q121_runtime import carry167_roles as original

PARAMS = dict(funding_lookback=3, entry_bps=0.5)
CASES = ("dense-score", "dense-audit")
CLOSING = int(datetime(2023, 5, 1, tzinfo=timezone.utc).timestamp()) * 1_000_000_000
OPENING = int((datetime(2023, 5, 1, tzinfo=timezone.utc) - timedelta(days=730)).timestamp()) * 1_000_000_000


def specification(name):
    if type(name) is not str or name not in CASES:
        raise ValueError("exact dense engineering role required")
    return dict(case=name, params=dict(PARAMS), retention="audit" if name == "dense-audit" else "score",
        fold=16, window="IS", financial_invocations=1, optimizer_proposals=0)


def check_projection(name, value):
    spec = specification(name)
    if (type(value) is not dict or any(type(value.get(key)) is not int for key in (
            "opening_at_ns", "closing_at_ns", "daily_endpoints"))
            or (value["opening_at_ns"], value["closing_at_ns"], value["daily_endpoints"], value.get("retention"))
            != (OPENING, CLOSING, 730, spec["retention"])):
        raise ValueError("exact dense730D/retention clocks required")


def inputs(name):
    from tools.q121_runtime.carry167_live_pilot import OLD, verify_prepared_inputs
    from tools.q121_runtime.carry167_pilot_inputs import load_inputs, payload
    from tools.q121_runtime.wfo163_risk_probe import original_calendar
    from quantbt.optimization.meta_selection.observer import market_signature
    spec = specification(name)
    verify_prepared_inputs()
    frame, facts, _ = load_inputs(SimpleNamespace(lane=OLD))
    endpoint, window = payload(frame, facts, "late-audit")
    index = original_calendar(frame.index)[spec["fold"]].train_index
    return frame, facts, endpoint, replace(window, index=index, params=spec["params"],
        source_signature=market_signature(frame, index))


@contextmanager
def bound_executor(module=None):
    if module is None:
        from tools.q121_runtime import carry167_role_controls as module
    if module.roles is not original:
        raise ValueError("unchanged original role dependency required before binding")
    binding = SimpleNamespace(CASES=CASES, PARAMS=PARAMS, specification=specification,
        check_projection=check_projection, inputs=inputs,
        validate_score=original.validate_score, parity_payload=original.parity_payload)
    module.roles = binding
    try:
        yield module
    finally:
        module.roles = original
