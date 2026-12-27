"""AG355 independent audit: Working venue funding — after partial fill (`2` of
`4` lots at `t=10`) and asset-index change (`0.98` vs `1.02` at `t=14`) straddling
a risk tier (`binance` `2998` vs `2999`, `okx` `8` vs `9`), cancels the remaining
`2` working lots at `t=16`. Verifies `working==0`, exact `position_lots`,
`eligible_collateral`, `notional_usd`, `maintenance_rate`, `maintenance_margin`,
funding lot count, cold restore parity, and real-`got` mutation.

Hypotheses:
  - H1a [new, ENGINE] (16 cases): (venue, start) in (("binance", 2998), ("binance", 2999), ("okx", 8), ("okx", 9)),
    side in (-1, 1), index in ("0.98", "1.02").
  - H1b [new, ENGINE] (8 cases): side in (-1, 1), fix in (9, 11), frozen initial_cash in (300, 320)
    on `funded(...)` with working remainder canceled at `t=16`.
  - H2 [regression, ENGINE] (4 cases): `test_asset_index_after_partial_fill_across_tier`
    subset (binance, start in (2998, 2999), side in (-1, 1), index="1.02").
  - H3 [new, GUARD] (2 cases): `test_venue_linear_rejects_implicit_funding_scope`
    (venue in ("binance", "okx")).

Seed: 20261355.
Route: native Q121 venue linear margin + funding + cold restore (WT=True).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import fills, place
from tests.q12116.test_fee_tier_working_cash import restore
from tests.q12116.test_modeled_immediate_match_frontier import _command, _event, _quote
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_working_venue_funding import funded, tape
from tests.risk_q12107.test_venue_linear_admission import actual, root

SEED = 20261355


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


def _tape_cancel(venue: str, side: int, start: int, index: str, horizon: int):
    events = (_event(503, 14, "fx", (1, 1000), reference=index, received=22),)
    cmds = (_command(10, 1, 0, side, 4, 100), place(12, 16, action="cancel", order_id=10))
    return root(
        venue,
        tuple(c for c in cmds if c.available_at <= horizon),
        (_quote(1, 10, side, 2, 100),),
        cash=50000, lots=start * side, horizon=horizon, fee=False,
        events=tuple(e for e in events if e.available_at <= horizon),
    )


@pytest.mark.parametrize("venue,start", [("binance", 2998), ("binance", 2999), ("okx", 8), ("okx", 9)])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("index", ["0.98", "1.02"])
def test_ag355_h1a_venue_index_tier_cancel_unfilled_remainder(
    request, venue: str, start: int, side: int, index: str
):
    full = _tape_cancel(venue, side, start, index, 30)
    assert full.financial.opening_positions[0][2] == start * side
    assert full.financial.opening_balances[0][2][0] == 50000
    assert full.financial.carry_bundle.events[0].reference == index
    assert [(c.command.order_id, c.command.action, c.available_at) for c in full.financial.order_bundle.scheduled_commands] == [(10, "place", 1), (10, "cancel", 16)]
    direct = _simulate(full)
    cold = restore(_tape_cancel(venue, side, start, index, 15), full)
    qty = start + 2
    cash = 50000
    fx = Decimal(index)
    for out in (direct, cold):
        assert fills(out) == [(10, 100, 2)]
        row, = orders(out)
        assert row["working"] == 0
        risk = actual(out)
        assert risk["position_lots"] == [[0, side * qty]]
        assert risk["eligible_collateral"] == pytest.approx(
            float(cash * fx * (Decimal(".99") if venue == "binance" else 1))
        )
        v = risk["venue_components"]
        assert v["notional_usd"] == pytest.approx(float(qty * 100 * fx))
    risk_d = actual(direct)
    risk = actual(cold)
    assert round(float(risk_d["maintenance_margin"]), 8) == round(float(risk["maintenance_margin"]), 8)
    assert round(float(risk_d["initial_margin"]), 8) == round(float(risk["initial_margin"]), 8)
    v = risk["venue_components"]
    if venue == "binance":
        rate, deduction = (Decimal(".004"), 0) if qty <= 3000 else (Decimal(".005"), 300)
        exp_rate = float(rate)
        exp_mm = round(float((qty * 100 * rate - deduction) * fx), 8)
        exp_im = round(float(qty * 100 * Decimal("0.1") * fx), 8)
    else:
        # OKX portfolio formula: mm = mr1(0.12) + mr4(0.01) = 0.13 * notional_usd; im = 0.169 * notional_usd.
        notional = Decimal(qty * 100) * fx
        exp_rate = 0.13
        exp_mm = round(float(notional * Decimal("0.13")), 8)
        exp_im = round(float(notional * Decimal("0.169")), 8)

    got = {
        "working": int(orders(cold)[0]["working"]),
        "pos": int(risk["position_lots"][0][1]),
        "mm": round(float(risk["maintenance_margin"]), 8),
        "im": round(float(risk["initial_margin"]), 8),
        "rate": float(v["maintenance_rate"]) if venue == "binance" else round(float(risk["maintenance_margin"]) / float(v["notional_usd"]), 8),
    }
    exp = {
        "working": 0,
        "pos": side * qty,
        "mm": exp_mm,
        "im": exp_im,
        "rate": exp_rate,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["working"] = 2
    assert _first_diff(bad, exp) == "working"

    _record(
        {
            "round": "AG355",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"venue": venue, "start": start, "side": side, "index": index},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("fix", [9, 11])
@pytest.mark.parametrize("initial_cash", [300, 320])
def test_ag355_h1b_funding_lots_and_im_after_cancel_remainder(
    request, side: int, fix: int, initial_cash: int
):
    def build(horizon: int):
        events = (
            _event(501, fix, "funding_entitlement", (0, 0, 97), reference="100"),
            _event(502, 13, "funding_payment", (501,), rate="0.01", received=21, causes=(501,)),
        )
        cmds = (_command(10, 1, 0, side, 4, 100), place(12, 16, action="cancel", order_id=10))
        data = gross(
            tuple(c for c in cmds if c.available_at <= horizon),
            (_quote(1, 10, side, 2, 100),),
            opening_lots=side * 10, horizon=horizon,
        ).financial
        return FinancialExecutionRequestV1(
            financial=replace(
                data,
                opening_balances=((0, 1, (initial_cash, 0, 0, 0, 0, 0, 0)),),
                carry_bundle=CarryBundle(tuple(e for e in events if e.available_at <= horizon)),
            )
        )

    full = build(30)
    assert full.financial.opening_positions[0][2] == side * 10
    assert full.financial.opening_balances[0][2][0] == initial_cash
    assert full.financial.carry_bundle.events[0].economic_at == fix
    assert [(c.command.order_id, c.command.action, c.available_at) for c in full.financial.order_bundle.scheduled_commands] == [(10, "place", 1), (10, "cancel", 16)]
    assert full.financial.order_bundle.profile.cancel_latency_ns == 2
    assert full.financial.order_bundle.profile.feedback_latency_ns == 3
    direct = _simulate(full)
    cold = restore(build(14), full)
    exp_cash = initial_cash - side * (10 + 2 * int(fix > 10))
    for out in (direct, cold):
        cxl, = [r for r in reports(out) if r["command_id"] == 12]
        assert cxl["report_kind"] == 7 and cxl["economic_at"] == 18 and cxl["received_at"] == 21 and cxl["working_count"] == 0
        assert int(orders(out)[0]["working"]) == 0
        assert int(balances(out)[0, 1][0]) == exp_cash
        assert int(out.nav) == exp_cash
        unit_o, = out.native.risk_summary()["actual"]["units"]
        assert int(unit_o["initial_margin"]) == 240 and int(unit_o["maintenance_margin"]) == 60
    cxl, = [r for r in reports(cold) if r["command_id"] == 12]
    unit, = cold.native.risk_summary()["actual"]["units"]
    got = {
        "working": int(orders(cold)[0]["working"]),
        "cash": int(balances(cold)[0, 1][0]),
        "nav": int(cold.nav),
        "im": int(unit["initial_margin"]),
        "mm": int(unit["maintenance_margin"]),
        "cancel_econ": int(cxl["economic_at"]),
        "cancel_rx": int(cxl["received_at"]),
    }
    exp = {
        "working": 0,
        "cash": exp_cash,
        "nav": exp_cash,
        "im": 240,
        "mm": 60,
        "cancel_econ": 18,
        "cancel_rx": 21,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["im"] += 20
    assert _first_diff(bad, exp) == "im"

    _record(
        {
            "round": "AG355",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"side": side, "fix": fix, "initial_cash": initial_cash},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("start", [2998, 2999])
@pytest.mark.parametrize("side", [-1, 1])
def test_ag355_h2_reg_binance_index_tier(request, start: int, side: int):
    out = _simulate(tape("binance", side, start, "1.02", 30))
    qty = start + 2
    rate = Decimal(".004") if qty <= 3000 else Decimal(".005")
    assert actual(out)["venue_components"]["maintenance_rate"] == float(rate)
    _record(
        {
            "round": "AG355",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"start": start, "side": side},
        }
    )


@pytest.mark.parametrize("venue", ["binance", "okx"])
def test_ag355_h3_venue_linear_rejects_implicit_funding(request, venue: str):
    with pytest.raises(ValueError, match="venue linear margin requires"):
        root(venue, lots=5, events=(_event(501, 9, "funding_entitlement", (0, 0, 97), reference="100"),))
    _record(
        {
            "round": "AG355",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"venue": venue},
            "expected": "ValueError",
        }
    )
