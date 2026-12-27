"""AG453. Verify FOK replacement after an IOC reduced the live position by one lot."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt import OrderAction, OrderSide, OrderType, TimeInForce
from tests.q12116.test_r3_b_chronology import _command, _commands, _market, _run

SEED = 20261453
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
@pytest.mark.parametrize("fok_qty", [3, 4])
@pytest.mark.parametrize("budget", [2, 3, 4])
def test_ag453_h1_4lot_prior_ioc1_replace_fok_3_or_4_reduce_only(
    request, version: int, backend: str, sign: int, fok_qty: int, budget: int
):
    px = 100 + sign * 12
    data = _market(*[(v, v, v, v) for v in (100, 100, 100, 100, px, px)])
    opening, closing = (OrderSide.BUY, OrderSide.SELL) if sign > 0 else (OrderSide.SELL, OrderSide.BUY)
    common = dict(side=closing, qty=4.0, reduce_only=True, oco_group_id="protected")
    orders = [
        _command(data, 1, "entry", side=opening, qty=4.0),
        _command(data, 1, "tp", kind=OrderType.LIMIT, price=100 + sign * 10, **common),
        _command(data, 1, "sl", kind=OrderType.STOP_MARKET, trigger_price=100 - sign * 5, **common),
        # Bar 2: unrelated IOC reduces 1 lot -> live position becomes 3 lots!
        _command(data, 2, "pre_ioc", side=closing, qty=1.0, reduce_only=True, tif=TimeInForce.IOC),
        # Bar 3: REPLACE TP with FOK fok_qty (3 or 4), contending with peer IOC 1 lot!
        _command(data, 3, "new", action=OrderAction.REPLACE, target_order_id="tp",
                 tif=TimeInForce.FOK, side=closing, qty=float(fok_qty),
                 reduce_only=True, oco_group_id="protected"),
        _command(data, 3, "other", side=closing, qty=1.0, reduce_only=True, tif=TimeInForce.IOC),
    ]
    out = _run(data, orders, version, backend, capacity=(0, 4, 1, budget, 4, 4), fee=FEE_RATE)
    # Exact contract (identical across python/rust, V4/V5, sign=-1/+1):
    # - fok_qty == 3 (== live inventory after pre_ioc): fills 3 @ 100 iff budget >= 3!
    # - fok_qty == 4 (> live inventory 3): FOK is strictly REJECTED (NOT clamped to 3) even when
    #   budget in (3, 4), so peer "other" fills 1 @ 100 and resting "tp" closes remaining 2 @ px!
    if fok_qty == 3 and budget >= 3:
        exp_fills = [["entry", 4, 100.0], ["pre_ioc", 1, 100.0], ["new", 3, 100.0]]
        exp_new_fill = 3.0
    else:
        exp_fills = [["entry", 4, 100.0], ["pre_ioc", 1, 100.0], ["other", 1, 100.0], ["tp", 2, float(px)]]
        exp_new_fill = 0.0

    exp_fee = sum(q * p for _, q, p in exp_fills) * FEE_RATE
    exp_pnl = sign * sum(q * (p - 100.0) for _, q, p in exp_fills[1:])
    audit = _commands(out)
    got = {
        "fills": [[r.order_id, int(r.qty), float(r.price)] for r in out.fills],
        "final_pos": int(out.positions.iloc[-1, 0]),
        "working_any": bool(audit["working_qty"].any()),
        "new_fill_qty": float(audit.loc["new", "fill_qty"]),
        "fees": float(out.fees.sum()),
        "equity": float(out.equity.iloc[-1]),
    }
    exp = {
        "fills": exp_fills,
        "final_pos": 0,
        "working_any": False,
        "new_fill_qty": exp_new_fill,
        "fees": exp_fee,
        "equity": 1000.0 + exp_pnl - exp_fee,
    }
    assert _first_diff(got, exp) is None

    _record({
        "round": "AG453", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED,
        "params": {"version": version, "backend": backend, "sign": sign, "fok_qty": fok_qty, "budget": budget},
        "got": got, "exp": exp,
    })


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
def test_ag453_h2_reg_3lot_baseline(request, version: int, backend: str):
    data = _market(*[(v, v, v, v) for v in (100, 100, 100, 112, 112)])
    common = dict(side=OrderSide.SELL, qty=3.0, reduce_only=True, oco_group_id="protected")
    orders = [
        _command(data, 1, "entry", side=OrderSide.BUY, qty=3.0),
        _command(data, 1, "tp", kind=OrderType.LIMIT, price=110, **common),
        _command(data, 1, "sl", kind=OrderType.STOP_MARKET, trigger_price=95, **common),
        _command(data, 2, "new", action=OrderAction.REPLACE, target_order_id="tp", tif=TimeInForce.FOK, **common),
        _command(data, 2, "other", side=OrderSide.SELL, qty=1.0, reduce_only=True, tif=TimeInForce.IOC),
    ]
    out = _run(data, orders, version, backend, capacity=(0, 3, 3, 3, 3), fee=FEE_RATE)
    assert [(r.order_id, r.qty, r.price) for r in out.fills] == [("entry", 3, 100), ("new", 3, 100)]
    _record({
        "round": "AG453", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"version": version, "backend": backend},
    })


@pytest.mark.parametrize("mutation", ["overfill_4_lots", "leak_peer_after_fok"])
def test_ag453_h3_negative_oracle_mutations(request, mutation: str):
    exp = {"fills": [["entry", 4, 100.0], ["pre_ioc", 1, 100.0], ["new", 3, 100.0]]}
    bad = deepcopy(exp)
    if mutation == "overfill_4_lots":
        bad["fills"][2][1] = 4
    else:
        bad["fills"].append(["other", 1, 100.0])
    assert _first_diff(bad, exp) == "fills"
    _record({
        "round": "AG453", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"mutation": mutation},
        "expected": "mutation_detected",
    })
