"""AG589. oco capacity replacement."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt import OrderAction, OrderSide, OrderType, TimeInForce

from tests.q12116.test_r3_b_chronology import _command, _commands, _market, _run

SEED = 20261589


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return f"{path}(type:{type(a).__name__}!={type(b).__name__})"
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()):
            return f"{path}.keys"
        for k in a:
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d is not None:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}.len"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d is not None:
                return d
        return None
    if a != b:
        return path
    return None


def _emit(rec: dict) -> None:
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=False) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG589",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "usd",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": [],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _run_oco(version: int, backend: str, sign: int, budget: int, profit: bool):
    px = 100 + sign * (12 if profit else -10)
    data = _market(*[(v, v, v, v) for v in (100, 100, 100, px, px)])
    opening, closing = (OrderSide.BUY, OrderSide.SELL) if sign > 0 else (OrderSide.SELL, OrderSide.BUY)
    common = dict(side=closing, qty=3.0, reduce_only=True, oco_group_id="protected")
    orders = [
        _command(data, 1, "entry", side=opening, qty=3.0),
        _command(data, 1, "tp", kind=OrderType.LIMIT, price=100 + sign * 10, **common),
        _command(data, 1, "sl", kind=OrderType.STOP_MARKET, trigger_price=100 - sign * 5, **common),
        _command(data, 2, "new", action=OrderAction.REPLACE, target_order_id="tp", tif=TimeInForce.FOK, **common),
        _command(data, 2, "other", side=closing, qty=1.0, reduce_only=True, tif=TimeInForce.IOC),
    ]
    return _run(data, orders, version, backend, capacity=(0, 3, budget, 3, 3), fee=1 / 128), px


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("budget", [2, 3])
def test_ag589_h1a_atomic_replace_vs_ioc(request, version: int, backend: str, sign: int, budget: int):
    out, px = _run_oco(version, backend, sign, budget, True)
    exp_fills = [["entry", 3, 100.0]]
    if budget >= 3:
        exp_fills.append(["new", 3, 100.0])
    else:
        exp_fills.append(["other", 1, 100.0])
        exp_fills.append(["tp", 2, float(px)])
    fee = sum(q * p for _, q, p in exp_fills) / 128
    pnl = sign * sum(q * (p - 100.0) for _, q, p in exp_fills[1:])
    audit = _commands(out)
    actual_fills = [[r.order_id, int(r.qty), float(r.price)] for r in out.fills]
    got = {
        "fills": actual_fills,
        "end_pos": int(out.positions.iloc[-1, 0]),
        "fees": round(float(out.fees.sum()), 10),
        "equity": round(float(out.equity.iloc[-1]), 10),
        "new_fill_qty": int(audit.loc["new", "fill_qty"]),
    }
    exp = {
        "fills": exp_fills,
        "end_pos": 0,
        "fees": round(fee, 10),
        "equity": round(1000.0 + pnl - fee, 10),
        "new_fill_qty": 3 if budget >= 3 else 0,
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    assert not audit["working_qty"].any()
    mut = deepcopy(got)
    mut["new_fill_qty"] += 1
    assert _first_diff(mut, exp) == "root.new_fill_qty"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"version": version, "backend": backend, "sign": sign, "budget": budget},
        "clock": {"version": version},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"mut_check": "root.new_fill_qty"},
    })


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("sign", [-1, 1])
def test_ag589_h1b_budget_3_vs_4_invariance(request, version: int, sign: int):
    o3, _ = _run_oco(version, "rust", sign, 3, True)
    o4, _ = _run_oco(version, "rust", sign, 4, True)
    g3 = {"fills": [[r.order_id, int(r.qty), float(r.price)] for r in o3.fills], "eq": round(float(o3.equity.iloc[-1]), 10)}
    g4 = {"fills": [[r.order_id, int(r.qty), float(r.price)] for r in o4.fills], "eq": round(float(o4.equity.iloc[-1]), 10)}
    assert _first_diff(g3, g4) is None
    mut = deepcopy(g3)
    mut["eq"] += 1.0
    assert _first_diff(mut, g4) == "root.eq"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"version": version, "sign": sign},
        "clock": {"budgets": [3, 4]},
        "got": g3,
        "exp": g4,
        "fills": g3["fills"],
        "raw_row_count": len(g3["fills"]),
        "raw_total_lots": sum(r[1] for r in g3["fills"]),
        "branch_evidence": {"mut_check": "root.eq"},
    })


@pytest.mark.parametrize("sign", [-1, 1])
def test_ag589_h2_regression_sl_after_failed_replace(request, sign: int):
    out, px = _run_oco(4, "rust", sign, 1, False)
    actual_fills = [[r.order_id, int(r.qty), float(r.price)] for r in out.fills]
    exp_fills = [["entry", 3, 100.0], ["other", 1, 100.0], ["sl", 2, float(px)]]
    assert actual_fills == exp_fills
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"sign": sign},
        "clock": {"regression": "sl_budget1"},
        "got": {"fills": actual_fills},
        "exp": {"fills": exp_fills},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("profit", [True, False])
def test_ag589_h3_budget0_keeps_sibling_alive(request, profit: bool):
    out, px = _run_oco(5, "rust", 1, 0, profit)
    actual_fills = [[r.order_id, int(r.qty), float(r.price)] for r in out.fills]
    exp_leg = "tp" if profit else "sl"
    assert actual_fills == [["entry", 3, 100.0], [exp_leg, 3, float(px)]]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"profit": profit},
        "clock": {"guard": "budget0_sibling_alive"},
        "got": {"survivor": actual_fills[-1][0]},
        "exp": {"survivor": exp_leg},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"guard": f"survivor:{exp_leg}"},
    })
