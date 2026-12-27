"""AG385. Active maintenance with bracket cancellation or prior TP.

Capital 309, 310 or 311 and depth 7, 8 or 9 at the last pre-receipt
nanosecond. A separate scenario sells four lots at TP before the IOC.
The guard repeats the 309/9 boundary with explicit rejection checks."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt.contracts.contingent import LevelSpecV1
from tests.q12116 import test_oma_bar1m_active_maintenance as risk

SEED = 20261385


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in sorted(exp.keys()):
        if got[k] != exp[k]:
            return k
    return None


def _run_reconnect(feedback: str, depth: int, capital: int, cut: int, high: str = "124"):
    req = risk.active_request()
    req = replace(
        req,
        financial=replace(
            req.financial,
            opening_balances=((0, 1, (capital, *risk.ZERO[1:])),),
        ),
    )
    cash_after = capital - 4 - 34 * depth
    before = 13 - 2 * (capital - 2 - 350)
    after = 1.3 * (10 - depth) - 2 * (cash_after - 35 * (10 - depth))
    rejection = None
    if after > before:
        rejection = "order risk worsens maintenance deficit"
    elif cash_after < 0:
        rejection = "INSUFFICIENT_NATIVE_CURRENCY"
    closed = 0 if rejection else depth
    inputs = risk.maintenance_inputs(depth=depth, future_high=high)
    prepared = risk.prepare_bar1m_close(req, inputs, feedback_policy=feedback)
    actor = risk.RiskActor()
    with risk.Bar1MCloseStreamV1(prepared, horizon=cut) as warm:
        warm.drain(actor)
        pre_fills = len(risk.fills(warm.result()))
        pre_has_views = bool(actor.fill_views)
        checkpoint = warm.checkpoint(caller_schema=risk.CALLER, caller_state=actor.caller())
        warm.append(risk.END, expected_generation=0)
        warm.drain(actor)
        result = warm.result(finalize=True)
        expected_facts = risk.facts(result)
    packet = risk.Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
    cold, caller = risk.Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=risk.CALLER
    )
    with cold:
        restored = risk.RiskActor.restore(caller)
        cold.append(risk.END, expected_generation=0)
        cold.drain(restored)
        cold_result = cold.result(finalize=True)
        restore_ok = risk.facts(cold_result) == expected_facts and restored.caller() == actor.caller()

    (cancel,) = [r for r in risk.reports(result) if r["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL"]
    entry = risk.fills(result)[0]
    liq_rejects = [
        r for r in risk.reports(result)
        if r["order_id"] == risk.REDUCTION and r["report_kind"] == 7 and r["fill_delta_lots"] == 0
    ]
    liq_fills = [
        r for r in risk.reports(result)
        if r["order_id"] == risk.REDUCTION and r["report_kind"] == 3 and r["fill_delta_lots"] > 0
    ]
    assert len(liq_rejects) + len(liq_fills) == 1
    actual_rejection = liq_rejects[0]["reason"] if liq_rejects else None
    actual_remainder_reason = liq_fills[0]["reason"] if liq_fills else None
    liq = liq_rejects[0] if liq_rejects else liq_fills[0]
    (cash,) = [r for r in risk._rows(result, "account.terminal_balances") if r["currency"] == 1]

    # Actual risk_summary health check against independent oracle.
    nav_got, mm_got, sf_got = risk.actual_health(result)
    nav_exp = Decimal(2 * ((cash_after if closed else (capital - 2)) - 35 * (10 - closed)))
    mm_exp = Decimal("1.3") * (10 - closed)
    sf_exp = max(Decimal(0), mm_exp - nav_exp)

    got = {
        "pre_fill_count": pre_fills,
        "pre_has_views": pre_has_views,
        "fills": [[int(f["order_id"]), int(f["fill_delta_lots"]), int(f["fill_price_ticks"])] for f in risk.fills(result)],
        "cancel_unfilled": int(cancel["terminal_unfilled_count"]),
        "report_order_ok": bool(entry["report_id"] < cancel["report_id"] < liq["report_id"]),
        "cash_avail_res": [int(cash["available"]), int(cash["reserved"])],
        "terminal_lots": int(sum(p["lots"] for p in risk._rows(result, "account.terminal_positions"))),
        "fees": [int(f["count"]) for f in risk._rows(result, "account.fees")],
        "restore_ok": restore_ok,
        "rejection_kind": actual_rejection,
        "remainder_reason": actual_remainder_reason,
        "risk_nav": format(Decimal(str(nav_got)).normalize(), "f"),
        "risk_mm": format(Decimal(str(mm_got)).normalize(), "f"),
        "risk_shortfall": format(Decimal(str(sf_got)).normalize(), "f"),
    }
    exp = {
        "pre_fill_count": (1 + int(bool(closed))) if cut >= risk.C3 else 0,
        "pre_has_views": cut >= risk.RECEIPT,
        "fills": [[risk.ENTRY, 10, 100]] + ([[risk.REDUCTION, closed, 66]] if closed else []),
        "cancel_unfilled": 4,
        "report_order_ok": True,
        "cash_avail_res": [cash_after if closed else (capital - 2), 0],
        "terminal_lots": 10 - closed,
        "fees": [2, 2] if closed else [2],
        "restore_ok": True,
        "rejection_kind": rejection,
        "remainder_reason": ("IMMEDIATE_REMAINDER_CANCELED" if (closed and closed < 10) else None),
        "risk_nav": format(nav_exp.normalize(), "f"),
        "risk_mm": format(mm_exp.normalize(), "f"),
        "risk_shortfall": format(sf_exp.normalize(), "f"),
    }
    return got, exp


@pytest.mark.parametrize("feedback", risk.FEEDBACK_POLICIES)
@pytest.mark.parametrize("capital", [309, 310, 311])
@pytest.mark.parametrize("depth", [7, 8, 9])
def test_ag385_h1_non_ref_capital_ioc_depth_boundary(
    request, feedback: str, capital: int, depth: int
):
    got, exp = _run_reconnect(feedback, depth, capital, risk.RECEIPT - 1, "124")
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["terminal_lots"] += 1
    assert _first_diff(bad, exp) == "terminal_lots"

    _record(
        {
            "round": "AG385",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "capital": capital, "depth": depth, "cut": risk.RECEIPT - 1},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", risk.FEEDBACK_POLICIES)
@pytest.mark.parametrize("depth", [4, 6, 8])
def test_ag385_h1b_tp_fills_4_before_maintenance_ioc_caps_at_6(
    request, feedback: str, depth: int
):
    # Mutate ONLY FillProfitTarget.limit from distance_ticks 25 -> 9 (109, touched by bar-0 high=110)
    # with capital=205 (entry IM 200+2<=205) and first_mark="60" (after TP fills 4@109 leaving 6 lots,
    # cash=237, equity_quote=237+6*(60-100)=-3, equity_report=-6 < MM=7.2 triggers maintenance IOC!).
    req = risk.active_request()
    fin = req.financial
    (t0,) = fin.order_bundle.algorithm_bundle.tasks
    (tp0,) = t0.policy.take_profits
    tp1 = replace(tp0, limit=LevelSpecV1("distance_ticks", 9))
    t1 = replace(t0, policy=replace(t0.policy, take_profits=(tp1,)))
    req = replace(
        req,
        financial=replace(
            fin,
            opening_balances=((0, 1, (205, *risk.ZERO[1:])),),
            order_bundle=replace(
                fin.order_bundle,
                algorithm_bundle=replace(fin.order_bundle.algorithm_bundle, tasks=(t1,)),
            ),
        ),
    )
    inputs = risk.maintenance_inputs(depth=depth, first_mark="60", future_mark="60", future_high="124")
    prepared = risk.prepare_bar1m_close(req, inputs, feedback_policy=feedback)
    actor = risk.RiskActor()
    with risk.Bar1MCloseStreamV1(prepared, horizon=risk.RECEIPT - 1) as warm:
        warm.drain(actor)
        checkpoint = warm.checkpoint(caller_schema=risk.CALLER, caller_state=actor.caller())
        warm.append(risk.END, expected_generation=0)
        warm.drain(actor)
        result = warm.result(finalize=True)
        expected_facts = risk.facts(result)
    packet = risk.Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
    cold, caller = risk.Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=risk.CALLER
    )
    with cold:
        restored = risk.RiskActor.restore(caller)
        cold.append(risk.END, expected_generation=0)
        cold.drain(restored)
        cold_result = cold.result(finalize=True)
        restore_ok = risk.facts(cold_result) == expected_facts and restored.caller() == actor.caller()

    closed = min(6, depth)
    cash_after = 205 - 2 + 4 * 9 - 2 - 2 - 34 * closed
    rem = 6 - closed
    nav_got, mm_got, sf_got = risk.actual_health(result)
    nav_exp = Decimal(2 * (cash_after + rem * (60 - 100)))
    mm_exp = Decimal("1.2") * rem
    sf_exp = max(Decimal(0), mm_exp - nav_exp)
    (cash,) = [r for r in risk._rows(result, "account.terminal_balances") if r["currency"] == 1]
    actual_fills = risk.fills(result)

    got = {
        "fills_role_lots_px": [
            [
                "entry" if int(f["order_id"]) == risk.ENTRY else ("ioc" if int(f["order_id"]) == risk.REDUCTION else "tp"),
                int(f["fill_delta_lots"]),
                int(f["fill_price_ticks"]),
            ]
            for f in actual_fills
        ],
        "cash_avail_res": [int(cash["available"]), int(cash["reserved"])],
        "terminal_lots": int(sum(p["lots"] for p in risk._rows(result, "account.terminal_positions"))),
        "fees": [int(f["count"]) for f in risk._rows(result, "account.fees")],
        "restore_ok": restore_ok,
        "risk_nav": format(Decimal(str(nav_got)).normalize(), "f"),
        "risk_mm": format(Decimal(str(mm_got)).normalize(), "f"),
        "risk_shortfall": format(Decimal(str(sf_got)).normalize(), "f"),
    }
    exp = {
        "fills_role_lots_px": [["entry", 10, 100], ["tp", 4, 109], ["ioc", closed, 66]],
        "cash_avail_res": [cash_after, 0],
        "terminal_lots": rem,
        "fees": [2, 2, 2],
        "restore_ok": True,
        "risk_nav": format(nav_exp.normalize(), "f"),
        "risk_mm": format(mm_exp.normalize(), "f"),
        "risk_shortfall": format(sf_exp.normalize(), "f"),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["fills_role_lots_px"][-1][1] += 1
    assert _first_diff(bad, exp) == "fills_role_lots_px"

    _record(
        {
            "round": "AG385",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "depth": depth, "tp_limit_distance": 9, "capital": 205},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", risk.FEEDBACK_POLICIES)
@pytest.mark.parametrize("depth,capital", [(1, 300), (8, 300), (9, 300), (10, 350)])
def test_ag385_h2_reg_reconnect_baseline(request, feedback: str, depth: int, capital: int):
    got, exp = _run_reconnect(feedback, depth, capital, risk.RECEIPT, "124")
    assert _first_diff(got, exp) is None
    _record(
        {
            "round": "AG385",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "depth": depth, "capital": capital},
        }
    )


@pytest.mark.parametrize("feedback", risk.FEEDBACK_POLICIES)
def test_ag385_h3_capital309_depth9_rejected_no_double_exit(request, feedback: str):
    got, exp = _run_reconnect(feedback, 9, 309, risk.RECEIPT - 1, "124")
    assert _first_diff(got, exp) is None
    assert got["rejection_kind"] == "INSUFFICIENT_NATIVE_CURRENCY"
    assert got["fills"] == [[risk.ENTRY, 10, 100]]
    assert got["terminal_lots"] == 10
    _record(
        {
            "round": "AG385",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"feedback": feedback},
            "expected": "capital309_depth9_rejected_no_double_exit",
        }
    )
