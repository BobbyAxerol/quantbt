"""AG229 independent audit: Exact initial-margin admission boundary (-1, 0, +1
quantum) AND maintenance-margin boundary (MM - 1, MM, MM + 1 quantum) after
partial fill fee pushes equity to threshold! Holding existing position remains
valid while risk-increasing order is REJECTED (separating admission, liquidation,
and report). Mutate post-cutoff mark to verify strict prefix invariance!

Tags: H1 [ENGINE], H2 [GUARD], H3 [ENGINE].
Seed: 20261229.
Route: QuantBTEndpoint.event_driven (gross margin initial=0.2, maintenance=0.05).
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import balances, fills, reports
from tests.q12116.test_modeled_immediate_match_frontier import _command, _quote
from tests.q12116.test_oma_ordinary_margin import gross

SEED = 20261229


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _compare_im(got_admitted: bool, got_lots: int, got_cash: int, exp_admitted: bool, exp_lots: int, exp_cash: int):
    assert got_admitted is exp_admitted, (got_admitted, exp_admitted)
    assert got_lots == exp_lots, (got_lots, exp_lots)
    assert got_cash == exp_cash, (got_cash, exp_cash)


def _compare_mm(
    got_admitted: bool,
    got_lots: int,
    got_nav: float,
    got_mm: float,
    got_shortfall: float,
    exp_admitted: bool,
    exp_lots: int,
    exp_nav: float,
    exp_mm: float,
    exp_shortfall: float,
):
    assert got_admitted is exp_admitted, (got_admitted, exp_admitted)
    assert got_lots == exp_lots, (got_lots, exp_lots)
    assert got_nav == pytest.approx(exp_nav, abs=1e-9), (got_nav, exp_nav)
    assert got_mm == pytest.approx(exp_mm, abs=1e-9), (got_mm, exp_mm)
    assert got_shortfall == pytest.approx(exp_shortfall, abs=1e-9), (got_shortfall, exp_shortfall)


def _run_im(opening: int, *, post_mark: str | None = None, horizon: int = 12):
    # gross() has submit_latency_ns=2:
    # order 10 (at=2 -> arrives t=4) matches quote 1 (at=5, lots=1, px=100, fee=2).
    # order 20 (at=6 -> arrives t=8) matches quote 2 (at=10, lots=1, px=100, fee=2).
    orders = (
        _command(10, 2, 0, 1, 1, 100),
        _command(20, 6, 0, 1, 1, 100),
    )
    quotes = (
        _quote(1, 5, 1, 1, 100),
        _quote(2, 10, 1, 1, 100),
    )
    fee = OrderExecutionFee(currency=1, basis="quote_notional", rate="0", minimum_count=2)
    base = gross(orders, quotes, horizon=horizon, fees=(fee,)).financial
    b = base.order_bundle
    carry = ()
    if post_mark is not None:
        carry = (CarryEvent(501, "mark", (0, 1000), 15, 15, 501, 0, reference=post_mark, received_at=15),)
    req = replace(
        base,
        opening_balances=((0, 1, (opening, 0, 0, 0, 0, 0, 0)),),
        carry_bundle=CarryBundle(carry),
        order_bundle=replace(b, instruments=(replace(b.instruments[0], upper_price_ticks=100),)),
    )
    return QuantBTEndpoint.event_driven(
        input_mode="orders", profile="audit", backend="rust", accounting_backend="native_currency_v1"
    ).simulate(financial_request=req)


@pytest.mark.parametrize("opening,exp_admitted,exp_lots", [
    # order 10 (1@100): IM=20, fee=2 -> after fill equity=opening-2.
    # order 20 needs IM=20 + fee=2 = 22 -> free = equity - 20 = opening - 22.
    # Threshold is opening=44 (44 - 22 == 22 exact!).
    (43, False, 1),
    (44, True, 2),
    (45, True, 2),
])
def test_ag229_h1_h2_fee_pushes_equity_to_im_admission_pm1_and_prefix(opening: int, exp_admitted: bool, exp_lots: int):
    out_a = _run_im(opening, post_mark="60", horizon=12)
    out_b = _run_im(opening, post_mark="100", horizon=12)

    got_f_a = [(int(r["order_id"]), int(r["fill_delta_lots"]), int(r["economic_at"])) for r in fills(out_a)]
    got_f_b = [(int(r["order_id"]), int(r["fill_delta_lots"]), int(r["economic_at"])) for r in fills(out_b)]
    assert got_f_a == got_f_b
    assert balances(out_a) == balances(out_b)
    rep_a = [(int(r["order_id"]), int(r["report_kind"]), r["reason"]) for r in reports(out_a)]
    rep_b = [(int(r["order_id"]), int(r["report_kind"]), r["reason"]) for r in reports(out_b)]
    assert rep_a == rep_b

    got_lots = sum(q for _, q, _ in got_f_a)
    got_admitted = any(o == 20 for o, _, _ in got_f_a)
    got_cash = int(balances(out_a)[(0, 1)][0])
    exp_cash = opening - 2 * exp_lots
    _compare_im(got_admitted, got_lots, got_cash, exp_admitted, exp_lots, exp_cash)
    if not exp_admitted:
        rejs = [r for r in reports(out_a) if r["order_id"] == 20 and r["report_kind"] == 2]
        assert rejs, rep_a
        assert any("initial deficit" in str(r["reason"]) for r in rejs), rejs

    with pytest.raises(AssertionError):
        _compare_im(got_admitted, got_lots + 1, got_cash, exp_admitted, exp_lots, exp_cash)
    with pytest.raises(AssertionError):
        _compare_im(got_admitted, got_lots, got_cash + 1, exp_admitted, exp_lots, exp_cash)

    _record({
        "round": "AG229",
        "tag": "ENGINE+GUARD",
        "case": "im_boundary",
        "opening": opening,
        "admitted": got_admitted,
        "lots": got_lots,
        "cash": got_cash,
        "fills": got_f_a,
    })


def _run_mm(opening: int, *, post_mark: str, horizon: int = 12):
    # Start holding 11 lots @ 100; order 10 sells 1 lot @ 100 (reduce_only=True, fee=2)
    # -> cash = opening - 2, remaining = 10 lots @ 100.
    # At mark=90: UPL = -100, MM = 5% * 900 = 45.0,
    # NAV = opening - 2 - 100 = 44, 45, 46 for opening in (146, 147, 148).
    # At t=8 (arrives t=10) submit risk-increasing order 20 (buy 1@90) -> REJECTED
    # ('order risk worsens maintenance deficit') while existing 10 lots stay intact
    # (separating admission, liquidation, and report).
    orders = (
        _command(10, 1, 0, -1, 1, 100, reduce_only=True),
        _command(20, 8, 0, 1, 1, 90),
    )
    quotes = (
        _quote(1, 4, -1, 1, 100),
        _quote(2, 11, 1, 1, 90),
    )
    fee = OrderExecutionFee(currency=1, basis="quote_notional", rate="0", minimum_count=2)
    base = gross(orders, quotes, opening_lots=11, horizon=horizon, mark=90.0, fees=(fee,)).financial
    b = base.order_bundle
    carry = (
        CarryEvent(503, "mark", (0, 1000), 15, 15, 503, 0, reference=post_mark, received_at=15),
    )
    req = replace(
        base,
        opening_balances=((0, 1, (opening, 0, 0, 0, 0, 0, 0)),),
        carry_bundle=CarryBundle(carry),
        order_bundle=replace(b, instruments=(replace(b.instruments[0], upper_price_ticks=100),)),
    )
    return QuantBTEndpoint.event_driven(
        input_mode="orders", profile="audit", backend="rust", accounting_backend="native_currency_v1"
    ).simulate(financial_request=req)


@pytest.mark.parametrize("opening", [146, 147, 148])
def test_ag229_h3_partial_fee_pushes_nav_to_mm_pm1_quantum_and_risk_separation(opening: int):
    out_a = _run_mm(opening, post_mark="50", horizon=12)
    out_b = _run_mm(opening, post_mark="90", horizon=12)

    got_f_a = [(int(r["order_id"]), int(r["side"]) * int(r["fill_delta_lots"]), int(r["economic_at"])) for r in fills(out_a)]
    got_f_b = [(int(r["order_id"]), int(r["side"]) * int(r["fill_delta_lots"]), int(r["economic_at"])) for r in fills(out_b)]
    assert got_f_a == got_f_b == [(10, -1, 4)]
    assert balances(out_a) == balances(out_b)
    assert out_a.native.risk_summary()["actual"]["units"][0] == out_b.native.risk_summary()["actual"]["units"][0]

    got_lots = 11 + sum(q for _, q, _ in got_f_a)
    got_admitted = any(o == 20 for o, _, _ in got_f_a)
    unit = out_a.native.risk_summary()["actual"]["units"][0]
    got_nav = float(unit["nav"])
    got_mm = float(unit["maintenance_margin"])
    got_shortfall = float(unit["maintenance_shortfall"])

    exp_nav = float(opening - 102)
    exp_mm = 45.0
    exp_shortfall = float(max(0, 147 - opening))
    _compare_mm(got_admitted, got_lots, got_nav, got_mm, got_shortfall, False, 10, exp_nav, exp_mm, exp_shortfall)
    rejs = [r for r in reports(out_a) if r["order_id"] == 20 and r["report_kind"] == 2]
    assert rejs and any("maintenance deficit" in str(r["reason"]) for r in rejs), reports(out_a)

    with pytest.raises(AssertionError):
        _compare_mm(got_admitted, got_lots, got_nav + 1.0, got_mm, got_shortfall, False, 10, exp_nav, exp_mm, exp_shortfall)

    _record({
        "round": "AG229",
        "tag": "ENGINE+GUARD",
        "case": "mm_boundary",
        "opening": opening,
        "admitted": got_admitted,
        "lots": got_lots,
        "nav": got_nav,
        "mm": got_mm,
        "shortfall": got_shortfall,
    })
