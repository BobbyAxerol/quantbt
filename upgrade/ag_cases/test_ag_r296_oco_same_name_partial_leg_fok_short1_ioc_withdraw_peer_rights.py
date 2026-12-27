"""AG296 independent audit: Two owners sharing the same `oco_group_id` name
('shared_oco') where one leg (`tp1`) ALREADY fills partially (1 of 4 lots on
bar 2, retiring its sibling `sl1` via fill-OCO while leaving `tp1` working 3
lots and peer `o2`'s legs untouched), followed on bar 3 by a FOK `REPLACE`
(qty=3) short 1 lot (`budget=2`) vs exact fit (`budget=3`), with/without a
competing peer `IOC` (`with_ioc in (True, False)`), checking which old leg
and peer keep rights on bar 4 (`profit in (True, False)`).

Hypotheses:
  - H1 [ENGINE] (new, 64 cases): version in (4, 5), backend in ('python', 'rust'),
    sign in (1, -1), budget in (2, 3), profit in (True, False),
    with_ioc in (True, False).
    * Pure independent tape oracle verifying every fill (bar_idx, order_id,
      strategy_id, qty, price), terminal position, fees, equity, rep1 fill_qty,
      rep1 reject_code (`REJECT_FOK_INSUFFICIENT_QUANTITY` when budget=2 vs 0),
      sl1 working_qty, and peer OCO independence.
    * Note: `strategy_id` scopes OCO ownership on a shared net position (not
      separate cash wallets).
    * Single-field mutations on copy of real `got` (`rep1_fill_qty`,
      `rep1_reject_code`, `sl1_working`, `fills[-1] strategy_id`) pinpoint cleanly.
  - H2 [ENGINE] (regression, 4 cases): `test_atomic_replacement_contends_with_an_unrelated_ioc`
    subset (version in (4, 5), backend='rust', budget in (2, 3), profit=True, sign=1).
  - H3 [GUARD] (new, 2 cases): Targeting retired sibling `sl1` with `REPLACE`
    after bar-2 partial fill on `tp1` rejects with `REJECT_UNKNOWN_ORDER`
    without disturbing `tp1` or peer `o2`.

Seed: 20261296.
Route: `QuantBTEndpoint.event_driven_chronological` (`WT=True` helpers only).
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt import OrderAction, OrderSide, OrderType, TimeInForce
from quantbt.core.event import REJECT_FOK_INSUFFICIENT_QUANTITY, REJECT_UNKNOWN_ORDER
from tests.q12116.test_r3_b_chronology import FLAT, _command, _commands, _market, _run

SEED = 20261296
RATE = 1 / 128


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=int) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    if len(got["fills"]) != len(exp["fills"]):
        return ("fills_len", len(got["fills"]), len(exp["fills"]))
    for i, (gf, ef) in enumerate(zip(got["fills"], exp["fills"], strict=True)):
        for k in ("bar", "order_id", "strategy_id", "qty", "price"):
            if gf[k] != ef[k]:
                return (i, k)
    for k in ("terminal_pos", "fees", "equity", "rep1_fill_qty", "rep1_reject_code", "sl1_working"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize("budget", [2, 3])
@pytest.mark.parametrize("profit", [True, False])
@pytest.mark.parametrize("with_ioc", [True, False])
def test_ag296_h1_shared_oco_partial_fok_short1_ioc_withdraw_peer_rights(
    request, version: int, backend: str, sign: int, budget: int, profit: bool, with_ioc: bool
):
    o1, o2 = "alpha", "beta"
    tp_px = 100 + sign * 10
    sl_px = 100 - sign * 5
    px = 100 + sign * (12 if profit else -10)
    data = _market(FLAT, FLAT, (tp_px,) * 4, FLAT, (px,) * 4, (px,) * 4)
    opening, closing = (
        (OrderSide.BUY, OrderSide.SELL) if sign > 0 else (OrderSide.SELL, OrderSide.BUY)
    )
    c1 = dict(side=closing, qty=4.0, reduce_only=True, oco_group_id="shared_oco", strategy_id=o1)
    c2 = dict(side=closing, qty=2.0, reduce_only=True, oco_group_id="shared_oco", strategy_id=o2)
    orders = [
        _command(data, 1, "e1", side=opening, qty=4.0, strategy_id=o1),
        _command(data, 1, "tp1", kind=OrderType.LIMIT, price=tp_px, **c1),
        _command(data, 1, "sl1", kind=OrderType.STOP_MARKET, trigger_price=sl_px, **c1),
        _command(data, 1, "e2", side=opening, qty=2.0, strategy_id=o2),
        _command(data, 1, "tp2", kind=OrderType.LIMIT, price=tp_px, **c2),
        _command(data, 1, "sl2", kind=OrderType.STOP_MARKET, trigger_price=sl_px, **c2),
        _command(
            data, 3, "rep1", action=OrderAction.REPLACE, target_order_id="tp1",
            kind=OrderType.MARKET, tif=TimeInForce.FOK,
            side=closing, qty=3.0, reduce_only=True, oco_group_id="shared_oco", strategy_id=o1,
        ),
    ]
    if with_ioc:
        orders.append(
            _command(
                data, 3, "ioc2", side=closing, kind=OrderType.MARKET,
                qty=1.0, reduce_only=True, tif=TimeInForce.IOC, strategy_id=o2,
            )
        )
    out = _run(data, orders, version, backend, capacity=(0, 6, 1, budget, 6, 6), fee=RATE)
    audit = _commands(out)

    # Pure independent tape oracle (explicit bar index distinguishes t=3 from t=1 at price=100)
    exp_fills = [
        {"bar": 1, "order_id": "e1", "strategy_id": o1, "qty": 4.0, "price": 100.0},
        {"bar": 1, "order_id": "e2", "strategy_id": o2, "qty": 2.0, "price": 100.0},
        {"bar": 2, "order_id": "tp1", "strategy_id": o1, "qty": 1.0, "price": float(tp_px)},
    ]
    if budget == 3:
        exp_fills.append({"bar": 3, "order_id": "rep1", "strategy_id": o1, "qty": 3.0, "price": 100.0})
        exp_fills.append({"bar": 4, "order_id": "tp2" if profit else "sl2", "strategy_id": o2, "qty": 2.0, "price": float(px)})
        open_qty = 0
    else:
        if with_ioc:
            exp_fills.append({"bar": 3, "order_id": "ioc2", "strategy_id": o2, "qty": 1.0, "price": 100.0})
        o2_rem = 2 - int(with_ioc)
        if profit:
            exp_fills.append({"bar": 4, "order_id": "tp1", "strategy_id": o1, "qty": 3.0, "price": float(px)})
            exp_fills.append({"bar": 4, "order_id": "tp2", "strategy_id": o2, "qty": float(o2_rem), "price": float(px)})
            open_qty = 0
        else:
            exp_fills.append({"bar": 4, "order_id": "sl2", "strategy_id": o2, "qty": float(o2_rem), "price": float(px)})
            open_qty = 3

    exp_fees = sum(f["qty"] * f["price"] for f in exp_fills) * RATE
    exp_pnl = sign * (sum(f["qty"] * (f["price"] - 100.0) for f in exp_fills[2:]) + open_qty * (px - 100.0))
    exp = {
        "fills": exp_fills,
        "terminal_pos": float(open_qty * sign),
        "fees": exp_fees,
        "equity": 1000.0 + exp_pnl - exp_fees,
        "rep1_fill_qty": 3.0 if budget == 3 else 0.0,
        "rep1_reject_code": 0 if budget == 3 else REJECT_FOK_INSUFFICIENT_QUANTITY,
        "sl1_working": 0.0,
    }
    got = {
        "fills": [
            {
                "bar": int(data.index.get_loc(r.timestamp)),
                "order_id": r.order_id,
                "strategy_id": r.metadata["strategy_id"],
                "qty": float(r.qty),
                "price": float(r.price),
            }
            for r in out.fills
        ],
        "terminal_pos": float(out.positions.iloc[-1, 0]),
        "fees": float(out.fees.sum()),
        "equity": float(out.equity.iloc[-1]),
        "rep1_fill_qty": float(audit.loc["rep1", "fill_qty"]),
        "rep1_reject_code": int(audit.loc["rep1", "reject_code"]),
        "sl1_working": float(audit.loc["sl1", "working_qty"]),
    }
    assert _first_diff(got, exp) is None, (version, backend, sign, budget, profit, with_ioc, got, exp)
    assert got["rep1_reject_code"] != REJECT_UNKNOWN_ORDER
    if budget == 2 and not profit:
        assert float(audit.loc["tp1", "working_qty"]) == 3.0
    else:
        assert not audit["working_qty"].any()

    mut_pins = None
    if version == 4 and backend == "rust" and sign == 1 and budget == 2 and not profit and with_ioc:
        m1 = deepcopy(got)
        m1["rep1_fill_qty"] = 3.0
        assert _first_diff(m1, exp) == "rep1_fill_qty"
        m2 = deepcopy(got)
        m2["sl1_working"] = 4.0
        assert _first_diff(m2, exp) == "sl1_working"
        m3 = deepcopy(got)
        m3["fills"][-1]["strategy_id"] = o1
        assert _first_diff(m3, exp) == (len(exp_fills) - 1, "strategy_id")
        m4 = deepcopy(got)
        m4["rep1_reject_code"] = REJECT_UNKNOWN_ORDER
        assert _first_diff(m4, exp) == "rep1_reject_code"
        mut_pins = {
            "rep1_fill_qty": "rep1_fill_qty",
            "rep1_reject_code": "rep1_reject_code",
            "sl1_working": "sl1_working",
            "peer_owner": [len(exp_fills) - 1, "strategy_id"],
        }

    _record({
        "test_id": request.node.nodeid,
        "round": "AG296",
        "kind": "new",
        "tag": "ENGINE",
        "version": version,
        "backend": backend,
        "sign": sign,
        "budget": budget,
        "profit": profit,
        "with_ioc": with_ioc,
        "rep1_reject_code": got["rep1_reject_code"],
        "terminal_pos": got["terminal_pos"],
        "mut_pinpoints": mut_pins,
    })


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("budget", [2, 3])
def test_ag296_h2_single_owner_atomic_replacement_regression(request, version: int, budget: int):
    px = 112
    data = _market(*[(v, v, v, v) for v in (100, 100, 100, px, px)])
    common = dict(side=OrderSide.SELL, qty=3.0, reduce_only=True, oco_group_id="protected")
    orders = [
        _command(data, 1, "entry", side=OrderSide.BUY, qty=3.0),
        _command(data, 1, "tp", kind=OrderType.LIMIT, price=110, **common),
        _command(data, 1, "sl", kind=OrderType.STOP_MARKET, trigger_price=95, **common),
        _command(data, 2, "new", action=OrderAction.REPLACE, target_order_id="tp", tif=TimeInForce.FOK, **common),
        _command(data, 2, "other", side=OrderSide.SELL, qty=1.0, reduce_only=True, tif=TimeInForce.IOC),
    ]
    out = _run(data, orders, version, "rust", capacity=(0, 3, budget, 3, 3), fee=RATE)
    exp = [("entry", 3, 100), ("new", 3, 100)] if budget >= 3 else [("entry", 3, 100), ("other", 1, 100), ("tp", 2, px)]
    assert [(r.order_id, r.qty, r.price) for r in out.fills] == exp
    assert out.positions.iloc[-1, 0] == 0
    _record({"test_id": request.node.nodeid, "round": "AG296", "kind": "regression", "tag": "ENGINE", "version": version, "budget": budget})


@pytest.mark.parametrize("version", [4, 5])
def test_ag296_h3_replace_retired_sibling_guard(request, version: int):
    data = _market(FLAT, FLAT, (110,) * 4, FLAT, (112,) * 4, (112,) * 4)
    c1 = dict(side=OrderSide.SELL, qty=4.0, reduce_only=True, oco_group_id="shared_oco", strategy_id="alpha")
    c2 = dict(side=OrderSide.SELL, qty=2.0, reduce_only=True, oco_group_id="shared_oco", strategy_id="beta")
    orders = [
        _command(data, 1, "e1", side=OrderSide.BUY, qty=4.0, strategy_id="alpha"),
        _command(data, 1, "tp1", kind=OrderType.LIMIT, price=110, **c1),
        _command(data, 1, "sl1", kind=OrderType.STOP_MARKET, trigger_price=95, **c1),
        _command(data, 1, "e2", side=OrderSide.BUY, qty=2.0, strategy_id="beta"),
        _command(data, 1, "tp2", kind=OrderType.LIMIT, price=110, **c2),
        _command(data, 1, "sl2", kind=OrderType.STOP_MARKET, trigger_price=95, **c2),
        _command(data, 3, "rep_dead", action=OrderAction.REPLACE, target_order_id="sl1", kind=OrderType.MARKET, side=OrderSide.SELL, qty=3.0, reduce_only=True, oco_group_id="shared_oco", strategy_id="alpha"),
    ]
    out = _run(data, orders, version, "rust", capacity=(0, 6, 1, 0, 6, 6), fee=RATE)
    audit = _commands(out)
    assert int(audit.loc["rep_dead", "reject_code"]) == REJECT_UNKNOWN_ORDER
    assert float(audit.loc["sl1", "working_qty"]) == 0.0
    assert [(r.order_id, r.qty) for r in out.fills] == [("e1", 4), ("e2", 2), ("tp1", 1), ("tp1", 3), ("tp2", 2)]
    _record({"test_id": request.node.nodeid, "round": "AG296", "kind": "new", "tag": "GUARD", "version": version, "guard": "replace_retired_sibling"})
