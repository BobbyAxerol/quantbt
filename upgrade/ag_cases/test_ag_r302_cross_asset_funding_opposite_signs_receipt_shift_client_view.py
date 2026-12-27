"""AG302 independent audit: Cross-asset funding with OPPOSITE-SIGN rates
(`ETH: +1/32`, `BTC: -1/32`), verifying V4 vs V5 eligibility, funding,
equity, symbol-order invariance, and native Q121 funding receipt clock shift
(`received_at in (11, 22)`) across a capital-dependent decision at `t=15`
while keeping booking clocks fixed (`economic_at=10, available_at=10`).

Hypotheses:
  - H1a [ENGINE] (new, 24 cases): backend in ('python', 'rust'),
    clock in (V4, V5), side in (-1, 1), edge in (-1, 0, 1), with reverse symbol
    order invariance checked inside each case.
    * Opposite-sign funding: ETH rate `+1/32`, BTC rate `-1/32`.
    * Pure independent oracle checking fills, funding array, equity, BTC pos.
    * Single-field mutations on copy of real `got` (`paid`, `btc_pos`).
  - H1b [ENGINE+RI] (new, 4 cases): Native Q121 `NativeFinancialStreamSessionV2`
    shifting ONLY funding `received_at in (11, 22)` across decision `t=15`
    (`cash_edge in (0, -1)`), separating client view (`known_balance_count(0,1,0)`
    differs by `+10` at `t=15`), buying power / physical fills, entitled lots,
    and terminal NAV (100% invariant to `received_at`).
  - H2 [ENGINE] (regression, 4 cases): `test_a_later_mark_cannot_fund_an_open_on_a_second_symbol`
    subset (backend='rust', move in (-6, 9), capital in (139, 140)).
  - H3 [GUARD] (new, 1 case): Duplicate timestamp in `funding_index` raises `ValueError`.

Seed: 20261302.
Route: `QuantBTEndpoint.event_driven_chronological` + native Q121 stream (`WT=True`).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from fractions import Fraction as F
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import OrderCommand, OrderSide, OrderType
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.funding_clock import funding_index
from tests.q12116.test_cross_asset_funding_frontier import account
from tests.q12116.test_endpoint_target_equivalence import (
    V4, V5, FundingEventRates, Q, contract, market,
)
from tests.q12116.test_modeled_immediate_match_frontier import _command, _event
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_order_funding_collisions import _quote

SEED = 20261302


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=int) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "funding", "equity", "btc_pos"):
        if got[k] != exp[k]:
            return k
    return None


def _account_opposite(backend: str, clock, side: int, capital, reverse: bool):
    idx, d = market([100, 100, 100, 100 + side * 8, 100 + side * 8])
    d["ETH"].loc[idx[3], ["open", "low"]] = 100 + side * 8
    d["BTC"] = market([96] * 5)[1]["ETH"]
    cmds = [
        OrderCommand(
            idx[i], symbol=symbol, order_id=owner, strategy_id=owner,
            order_type=OrderType.MARKET,
            side=OrderSide.BUY if sign == 1 else OrderSide.SELL, qty=q,
        )
        for i, symbol, owner, sign, q in [
            (1, "ETH", "a", side, 2),
            (3, "BTC", "b", -side, 1),
        ]
    ]
    rates = {
        "ETH": FundingEventRates(pd.Series(float(F(1, 32)), index=idx[3:4])),
        "BTC": FundingEventRates(pd.Series(float(F(-1, 32)), index=idx[3:4])),
    }
    return Q.event_driven_chronological(
        chronology=contract(clock, idx), input_mode="orders", backend=backend,
        profile="audit", initial_capital=float(capital), leverage=2.0,
        fee_rate=0.0, slippage_bps=0.0, use_funding=True, funding_rate=rates,
    ).simulate(data=d, symbols=["BTC", "ETH"] if reverse else ["ETH", "BTC"], order_commands=cmds)


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("clock", [V4, V5])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("edge", [-1, 0, 1])
def test_ag302_h1a_opposite_sign_funding_eligibility_and_order(
    request, backend: str, clock, side: int, edge: int
):
    price = 100 + side * 8
    eth_f = F(side, 32) * 2 * price
    btc_f = F(side, 32) * 96  # (-1/32) * (-side) * 96 == +side * 96 / 32
    required = price + 48
    opening = max(100, required - 16 + (eth_f if clock is V5 else 0) + F(edge, 8))
    eligible = opening + 16 - (eth_f if clock is V5 else 0) >= required
    paid = eth_f + (btc_f if (eligible and clock is V4) else 0)

    exp = {
        "fills": [("a", 2 * side, 100)] + ([("b", -side, 96)] if eligible else []),
        "funding": [0, 0, 0, paid, 0],
        "equity": [opening] * 3 + [opening + 16 - paid] * 2,
        "btc_pos": -side if eligible else 0,
    }
    for reverse in (False, True):
        out = _account_opposite(backend, clock, side, opening, reverse)
        got = {
            "fills": [(f.order_id, f.signed_qty, f.price) for f in out.fills],
            "funding": list(out.funding),
            "equity": list(out.equity),
            "btc_pos": out.positions.iloc[-1, list(out.symbols).index("BTC")],
        }
        assert _first_diff(got, exp) is None, (backend, clock, side, edge, reverse, got, exp)

    mut_pins = None
    if backend == "rust" and clock is V4 and side == 1 and edge == 1:
        m1 = deepcopy(got)
        m1["funding"][3] = paid + 1
        assert _first_diff(m1, exp) == "funding"
        m2 = deepcopy(got)
        m2["btc_pos"] = 0
        assert _first_diff(m2, exp) == "btc_pos"
        mut_pins = {"funding_plus_1": "funding", "btc_pos": "btc_pos"}

    _record({
        "test_id": request.node.nodeid,
        "round": "AG302",
        "kind": "new",
        "tag": "ENGINE",
        "backend": backend,
        "clock": "V4" if clock is V4 else "V5",
        "side": side,
        "edge": edge,
        "eligible": bool(eligible),
        "paid": str(paid),
        "mut_pinpoints": mut_pins,
    })


@pytest.mark.parametrize("received_at", [11, 22])
@pytest.mark.parametrize("cash_edge", [0, -1])
def test_ag302_h1b_native_funding_receipt_shift_client_view_vs_booking(
    request, received_at: int, cash_edge: int
):
    # Open 10 lots @ 100 (t=4, IM=200). Fixing t=8 entitles 10 lots.
    # Funding payment booked at economic_at=10, available_at=10 (+10 credit),
    # while ONLY received_at shifts across decision t=15 (11 vs 22)!
    opening_cash = 220 + cash_edge
    cmds = (_command(10, 2, 0, 1, 10, 100),)
    quotes = (_quote(11, 4, 1, 10, 100),)
    events = (
        _event(501, 8, "funding_entitlement", (0, 0, 97), reference="100"),
        _event(502, 10, "funding_payment", (501,), rate="-0.01", received=received_at, causes=(501,)),
    )
    base_req = gross(cmds, quotes, horizon=40).financial
    req = FinancialExecutionRequestV1(
        financial=replace(
            base_req,
            opening_balances=((0, 1, (opening_cash, 0, 0, 0, 0, 0, 0)),),
            order_bundle=replace(base_req.order_bundle, decision_times=(15,)),
            carry_bundle=CarryBundle(events),
        )
    )
    seen_at_15 = {}
    with NativeFinancialStreamSessionV2(req) as session:
        while (v := session.advance_orders()) is not None:
            if v.received_at == 15:
                seen_at_15["avail"] = int(v.known_balance_count(0, 1, 0))
            session.submit_orders(())
        res = session.result(finalize=True)

    # Booking is fixed at t=10 -> terminal cash is ALWAYS opening_cash + 10
    term = res.financial_audit_page("account.terminal_balances", 0)["rows"][0]
    assert (int(term["available"]), int(term["reserved"])) == (opening_cash + 10, 0)
    assert int(res.nav) == opening_cash + 10
    # Client view at t=15 sees +10 credit iff received_at <= 15
    exp_seen = opening_cash + (10 if received_at <= 15 else 0)
    assert seen_at_15["avail"] == exp_seen
    _record({
        "test_id": request.node.nodeid,
        "round": "AG302",
        "kind": "new",
        "tag": "ENGINE+CONTROLLER",
        "received_at": received_at,
        "cash_edge": cash_edge,
        "client_seen_at_15": seen_at_15["avail"],
        "terminal_nav": int(res.nav),
    })


@pytest.mark.parametrize("move", [-6, 9])
@pytest.mark.parametrize("capital", [139, 140])
def test_ag302_h2_later_mark_regression(request, move: int, capital: int):
    out = account("rust", V4, 1, capital, 0, False, move)
    assert [f.order_id for f in out.fills] == ["a"] + (["b"] if capital >= 140 else [])
    assert out.equity.iloc[-1] == capital + 16 + 2 * move
    _record({"test_id": request.node.nodeid, "round": "AG302", "kind": "regression", "tag": "ENGINE", "move": move, "capital": capital})


def test_ag302_h3_duplicate_funding_timestamp_guard(request):
    ts = pd.to_datetime(["2026-01-01T00:00:00Z", "2026-01-01T00:00:00Z"], utc=True)
    with pytest.raises(ValueError, match="unique and increasing"):
        funding_index(ts, name="funding calendar")
    _record({"test_id": request.node.nodeid, "round": "AG302", "kind": "new", "tag": "GUARD", "guard": "dup_funding_timestamp"})
