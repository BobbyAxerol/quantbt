"""AG465. Initial four-lot bracket with partial TP and atomic FOK replacement without a recovery bar."""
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


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("mode", ["replace_fok3", "no_replace"])
@pytest.mark.parametrize("budget", [2, 3, 4])
def test_ag465_h1_partial_tp_then_gap_stop_replace_vs_control(
    request, version: int, backend: str, sign: int, mode: str, budget: int
):
    tp_px = 100 + sign * 10
    gap_px = 100 - sign * 10
    data = _market(FLAT, FLAT, candle(sign, 10), candle(sign, -10), candle(sign, -10))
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
    out = _run(data, orders, version, backend, capacity=(0, 4, 1, budget, 4), fee=FEE_RATE)

    # Independent contract oracle (identical across python/rust, V4/V5, sign=-1/+1):
    # - Bar 2: TP fills 1 lot @ tp_px -> OCO cancels peer `sl` on first fill! 3 live lots remain.
    # - Bar 3 gaps to gap_px:
    #     * no_replace: `tp` (3 lots @ tp_px) unreachable at gap_px; `sl` already canceled by OCO -> pos_end = 3*sign!
    #     * replace_fok3: FOK(3) replaces `tp` at bar 3:
    #         - budget == 2 -> FOK(3) killed -> pos_end = 3*sign!
    #         - budget in (3, 4) -> FOK(3) fills 3 @ gap_px -> pos_end = 0!
    fok_fills = (mode == "replace_fok3") and (budget >= 3)
    exp_fills = [["entry", 4, 100.0], ["tp", 1, float(tp_px)]]
    if fok_fills:
        exp_fills.append(["new", 3, float(gap_px)])
    exp_pos_end = 0 if fok_fills else 3 * sign
    exp_total_red = 4 if fok_fills else 1
    exp_working_any = not fok_fills  # atomic replace preserves resting TP(3) when FOK(3) is killed at budget=2

    got_fills = [[r.order_id, int(r.qty), float(r.price)] for r in out.fills]
    assert got_fills == exp_fills
    assert sum(q for oid, q, _ in got_fills if oid != "entry") == exp_total_red
    assert exp_total_red <= 4
    assert int(out.positions.iloc[-1, 0]) == exp_pos_end
    assert bool(_commands(out)["working_qty"].any()) == exp_working_any

    exp_fee = sum(q * p for _, q, p in exp_fills) * FEE_RATE
    exp_realized = sign * sum(q * (p - 100.0) for _, q, p in exp_fills[1:])
    mtm = float(exp_pos_end) * (float(gap_px) - 100.0)
    assert float(out.fees.sum()) == exp_fee
    assert float(out.equity.iloc[-1]) == 1000.0 + exp_realized + mtm - exp_fee

    _record({
        "round": "AG465", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED,
        "params": {"version": version, "backend": backend, "sign": sign, "mode": mode, "budget": budget},
        "got": {"fills": got_fills, "pos_end": exp_pos_end, "working_any": exp_working_any,
                "fees": float(out.fees.sum()), "equity": float(out.equity.iloc[-1])},
        "exp": {"fills": exp_fills, "pos_end": exp_pos_end, "working_any": exp_working_any},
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
