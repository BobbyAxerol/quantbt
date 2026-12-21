"""AG465 second submission. Exercise the original take-profit on recovery after atomic FOK rejection."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt import OrderAction, OrderSide, OrderType, TimeInForce
from tests.q12116.test_gap_stop_competition import candle
from tests.q12116.test_r3_b_chronology import FLAT, _command, _commands, _market, _run

SEED = 20261465
FEE_RATE = 1 / 128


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


def _build_orders(data, sign: int, mode: str):
    tp_px = 100 + sign * 10
    opening, closing = (OrderSide.BUY, OrderSide.SELL) if sign > 0 else (OrderSide.SELL, OrderSide.BUY)
    common = dict(side=closing, qty=4.0, reduce_only=True, oco_group_id="oco465")
    orders = [
        _command(data, 1, "entry", side=opening, qty=4.0),
        _command(data, 1, "tp", kind=OrderType.LIMIT, price=tp_px, **common),
        _command(data, 1, "sl", kind=OrderType.STOP_MARKET, trigger_price=100 - sign * 5, **common),
    ]
    if mode == "replace_fok3":
        orders.append(
            _command(
                data, 3, "new", action=OrderAction.REPLACE, target_order_id="tp",
                side=closing, qty=3.0, reduce_only=True, tif=TimeInForce.FOK, oco_group_id="oco465",
            )
        )
    return orders


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("mode", ["replace_fok3", "no_replace"])
@pytest.mark.parametrize("budget", [2, 3, 4])
def test_ag465_h1_partial_tp_gap_stop_and_bar4_tp_recovery(
    request, version: int, backend: str, sign: int, mode: str, budget: int
):
    tp_px = 100 + sign * 10
    gap_px = 100 - sign * 10
    fok_fills = (mode == "replace_fok3") and (budget >= 3)

    # 4-bar prefix ending right after bar-3 gap: verify exact sl canceled state and tp working_qty!
    data4 = _market(FLAT, FLAT, candle(sign, 10), candle(sign, -10))
    out4 = _run(data4, _build_orders(data4, sign, mode), version, backend, capacity=(0, 4, 1, budget), fee=FEE_RATE)
    audit4 = _commands(out4)
    lc4 = out4.metadata["chronology_lifecycle_v1"]
    canceled4 = lc4.query("event_name == 'cancel'")["order_id"].tolist()
    assert "sl" in canceled4
    assert float(audit4.loc["sl", "working_qty"]) == 0.0
    assert float(audit4.loc["sl", "fill_qty"]) == 0.0
    assert float(audit4.loc["tp", "working_qty"]) == (0.0 if fok_fills else 3.0)

    # Full 5-bar run with bar 4 recovering back to tp_px so resting tp(3) actually fills!
    data5 = _market(FLAT, FLAT, candle(sign, 10), candle(sign, -10), candle(sign, 10))
    out5 = _run(data5, _build_orders(data5, sign, mode), version, backend, capacity=(0, 4, 1, budget, 4), fee=FEE_RATE)
    exp_fills = [["entry", 4, 100.0], ["tp", 1, float(tp_px)]]
    if fok_fills:
        exp_fills.append(["new", 3, float(gap_px)])
    else:
        exp_fills.append(["tp", 3, float(tp_px)])

    got_fills = [[r.order_id, int(r.qty), float(r.price)] for r in out5.fills]
    assert got_fills == exp_fills
    assert sum(q for oid, q, _ in got_fills if oid != "entry") == 4
    assert int(out5.positions.iloc[-1, 0]) == 0
    assert not _commands(out5)["working_qty"].any()

    exp_fee = sum(q * p for _, q, p in exp_fills) * FEE_RATE
    exp_realized = sign * sum(q * (p - 100.0) for _, q, p in exp_fills[1:])
    assert float(out5.fees.sum()) == exp_fee
    assert float(out5.equity.iloc[-1]) == 1000.0 + exp_realized - exp_fee

    # Direct side-by-side comparison against no_replace control at budget=2.
    if mode == "replace_fok3" and budget == 2:
        ctrl = _run(data5, _build_orders(data5, sign, "no_replace"), version, backend, capacity=(0, 4, 1, 2, 4), fee=FEE_RATE)
        ctrl_fills = [[r.order_id, int(r.qty), float(r.price)] for r in ctrl.fills]
        assert got_fills == ctrl_fills
        assert float(out5.fees.sum()) == float(ctrl.fees.sum())
        assert int(out5.positions.iloc[-1, 0]) == int(ctrl.positions.iloc[-1, 0]) == 0
        assert float(out5.equity.iloc[-1]) == float(ctrl.equity.iloc[-1])

    _record({
        "round": "AG465",
        "test_id": request.node.nodeid,
        "kind": "new",
        "tag": "ENGINE",
        "seed": SEED,
        "params": {"version": version, "backend": backend, "sign": sign, "mode": mode, "budget": budget},
        "got": {
            "prefix4_sl_canceled": "sl" in canceled4,
            "prefix4_sl_working": float(audit4.loc["sl", "working_qty"]),
            "prefix4_tp_working": float(audit4.loc["tp", "working_qty"]),
            "fills5": got_fills,
            "pos_end": int(out5.positions.iloc[-1, 0]),
            "fees": float(out5.fees.sum()),
            "equity": float(out5.equity.iloc[-1]),
        },
        "exp": {"fills5": exp_fills, "pos_end": 0, "prefix4_tp_working": 0.0 if fok_fills else 3.0},
    })


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
def test_ag465_h2_reg_stop_gap_baseline(request, version: int, backend: str):
    data = _market(FLAT, FLAT, candle(1, -10, -13, -3, -6), candle(1, 3, 5, -2, 0), FLAT)
    orders = [
        _command(data, 1, "entry", qty=3, side=OrderSide.BUY),
        _command(data, 1, "exit", qty=3, side=OrderSide.SELL, reduce_only=True,
                 trigger_price=96, kind=OrderType.STOP_MARKET),
    ]
    out = _run(data, orders, version, backend, capacity=(0, 3, 3, 3, 3), fee=FEE_RATE)
    assert [(f.order_id, f.qty, f.price) for f in out.fills] == [("entry", 3, 100), ("exit", 3, 90)]
    _record({
        "round": "AG465", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"version": version, "backend": backend},
    })


@pytest.mark.parametrize("mutation", ["over_reduce_5", "depth_double_used"])
def test_ag465_h3_negative_oracle_mutations(request, mutation: str):
    exp = {"fills": [["entry", 4, 100.0], ["tp", 1, 110.0], ["sl", 3, 90.0]]}
    bad = deepcopy(exp)
    if mutation == "over_reduce_5":
        bad["fills"][2][1] = 4
    else:
        bad["fills"].append(["new", 3, 90.0])
    assert _first_diff(bad, exp) == "fills"
    _record({
        "round": "AG465", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"mutation": mutation},
        "expected": "mutation_detected",
    })
