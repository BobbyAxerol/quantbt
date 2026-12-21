"""AG396. IOC priority, reduce-only replacement and OCO capacity."""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt import OrderAction, OrderSide, OrderType, TimeInForce
from tests.q12116.test_r3_b_chronology import _command, _commands, _market, _run

SEED = 20261396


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


def _run_oco_order(version: int, backend: str, sign: int, budget: int, profit: bool, ioc_first: bool):
    px = 100 + sign * (12 if profit else -10)
    data = _market(*[(v, v, v, v) for v in (100, 100, 100, px, px)])
    opening, closing = (OrderSide.BUY, OrderSide.SELL) if sign > 0 else (OrderSide.SELL, OrderSide.BUY)
    common = dict(side=closing, qty=3.0, reduce_only=True, oco_group_id="protected")
    rep = _command(data, 2, "new", action=OrderAction.REPLACE, target_order_id="tp", tif=TimeInForce.FOK, **common)
    ioc = _command(data, 2, "other", side=closing, qty=1.0, reduce_only=True, tif=TimeInForce.IOC)
    pair = (ioc, rep) if ioc_first else (rep, ioc)
    orders = [
        _command(data, 1, "entry", side=opening, qty=3.0),
        _command(data, 1, "tp", kind=OrderType.LIMIT, price=100 + sign * 10, **common),
        _command(data, 1, "sl", kind=OrderType.STOP_MARKET, trigger_price=100 - sign * 5, **common),
        *pair,
    ]
    out = _run(data, orders, version, backend, capacity=(0, 3, budget, 3, 3), fee=1 / 128)
    # If ioc runs first, it takes min(1, budget), reducing position to 2 < 3 so reduce_only FOK(3) always fills 0!
    fok_wins = (not ioc_first) and (budget >= 3)
    exp_fills = [["entry", 3.0, 100.0]]
    if fok_wins:
        exp_fills.append(["new", 3.0, 100.0])
        exp_new_qty = 3.0
    else:
        if budget > 0:
            exp_fills.append(["other", 1.0, 100.0])
        exp_fills.append(["tp" if profit else "sl", float(3 - int(budget > 0)), float(px)])
        exp_new_qty = 0.0

    exp_fee = sum(Decimal(str(q)) * Decimal(str(p)) for _, q, p in exp_fills) / Decimal(128)
    exp_pnl = Decimal(sign) * sum(Decimal(str(q)) * (Decimal(str(p)) - Decimal(100)) for _, q, p in exp_fills[1:])
    exp_eq = Decimal(1000) + exp_pnl - exp_fee
    audit = _commands(out)

    got = {
        "fills": [[str(f.order_id), float(f.qty), float(f.price)] for f in out.fills],
        "terminal_pos": float(out.positions.iloc[-1, 0]),
        "new_fill_qty": float(audit.loc["new", "fill_qty"]),
        "any_working": bool(audit["working_qty"].any()),
        "fees_exact": format(Decimal(str(out.fees.sum())).normalize(), "f"),
        "equity_exact": format(Decimal(str(out.equity.iloc[-1])).normalize(), "f"),
    }
    exp = {
        "fills": exp_fills,
        "terminal_pos": 0.0,
        "new_fill_qty": exp_new_qty,
        "any_working": False,
        "fees_exact": format(exp_fee.normalize(), "f"),
        "equity_exact": format(exp_eq.normalize(), "f"),
    }
    return got, exp


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("ioc_first", [False, True])
@pytest.mark.parametrize("budget", [3, 4])
def test_ag396_h1_ioc_vs_replace_fok_submission_order(
    request, version: int, backend: str, sign: int, ioc_first: bool, budget: int
):
    got, exp = _run_oco_order(version, backend, sign, budget, True, ioc_first)
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["equity_exact"] = format((Decimal(bad["equity_exact"]) + Decimal("0.25")).normalize(), "f")
    assert _first_diff(bad, exp) == "equity_exact"

    _record(
        {
            "round": "AG396",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"version": version, "backend": backend, "sign": sign, "ioc_first": ioc_first, "budget": budget},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
def test_ag396_h2_reg_atomic_replacement_baseline(request, version: int, backend: str):
    got, exp = _run_oco_order(version, backend, 1, 2, False, False)
    assert _first_diff(got, exp) is None
    _record(
        {
            "round": "AG396",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"version": version, "backend": backend},
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
def test_ag396_h3_ioc_first_blocks_fok_even_at_exact_budget(request, backend: str):
    got, exp = _run_oco_order(4, backend, 1, 3, True, True)
    assert _first_diff(got, exp) is None
    assert got["new_fill_qty"] == 0.0
    assert got["fills"][1][0] == "other"
    _record(
        {
            "round": "AG396",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"backend": backend},
            "expected": "ioc_first_leaves_new_fok_zero_fill",
        }
    )
