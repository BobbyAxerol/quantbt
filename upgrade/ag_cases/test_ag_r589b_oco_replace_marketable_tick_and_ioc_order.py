"""AG589b. oco replace marketable tick and ioc order."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt import OrderAction, OrderSide, OrderType, TimeInForce

from tests.q12116.test_r3_b_chronology import _command, _commands, _market, _run

SEED = 2026158902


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
            "round": "AG589-B",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "USD",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": [],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _build_and_run(version: int, backend: str, sign: int, *, marketable: bool, ioc_first: bool, budget: int = 3):
    px = 100 + sign * 12
    data = _market(*[(v, v, v, v) for v in (100, 100, 100, px, px)])
    opening, closing = (
        (OrderSide.BUY, OrderSide.SELL) if sign > 0 else (OrderSide.SELL, OrderSide.BUY)
    )
    common = dict(side=closing, qty=3.0, reduce_only=True, oco_group_id="protected")
    rep_px = 100.0 if marketable else float(100 + sign)
    rep_cmd = _command(
        data, 2, "new", action=OrderAction.REPLACE, target_order_id="tp",
        kind=OrderType.LIMIT, price=rep_px, tif=TimeInForce.FOK, **common,
    )
    ioc_cmd = _command(
        data, 2, "other", side=closing, qty=1.0, reduce_only=True, tif=TimeInForce.IOC,
    )
    bar2 = [ioc_cmd, rep_cmd] if ioc_first else [rep_cmd, ioc_cmd]
    orders = [
        _command(data, 1, "entry", side=opening, qty=3.0),
        _command(data, 1, "tp", kind=OrderType.LIMIT, price=100 + sign * 10, **common),
        _command(data, 1, "sl", kind=OrderType.STOP_MARKET, trigger_price=100 - sign * 5, **common),
        *bar2,
    ]
    out = _run(data, orders, version, backend, capacity=(0, 3, budget, 3, 3), fee=1 / 128)
    return out, px


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("marketable", [True, False])
@pytest.mark.parametrize("ioc_first", [False, True])
def test_ag589b_h1a_marketable_tick_and_ioc_order(
    request, version: int, backend: str, sign: int, marketable: bool, ioc_first: bool,
):
    out, px = _build_and_run(version, backend, sign, marketable=marketable, ioc_first=ioc_first, budget=3)
    new_fills = marketable and (not ioc_first)
    exp_rows = [["entry", 3.0, 100.0]]
    if new_fills:
        exp_rows.append(["new", 3.0, 100.0])
    else:
        exp_rows.append(["other", 1.0, 100.0])
        exp_rows.append(["tp", 2.0, float(px)])
    exp_fee = sum(q * p for _, q, p in exp_rows) / 128
    exp_pnl = sign * sum(q * (p - 100.0) for _, q, p in exp_rows[1:])
    got_rows = [[str(r.order_id), float(r.qty), float(r.price)] for r in out.fills]
    audit = _commands(out)
    got = {
        "fills": got_rows,
        "pos_end": float(out.positions.iloc[-1, 0]),
        "fees": float(out.fees.sum()),
        "equity": float(out.equity.iloc[-1]),
        "new_fill_qty": float(audit.loc["new", "fill_qty"]),
    }
    exp = {
        "fills": exp_rows,
        "pos_end": 0.0,
        "fees": float(exp_fee),
        "equity": float(1000.0 + exp_pnl - exp_fee),
        "new_fill_qty": 3.0 if new_fills else 0.0,
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    assert not audit["working_qty"].any()
    mut = deepcopy(got)
    mut["new_fill_qty"] += 1.0
    assert _first_diff(mut, exp) == "root.new_fill_qty"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"version": version, "backend": backend, "sign": sign, "marketable": marketable, "ioc_first": ioc_first},
        "clock": {"version": version, "bar2_order": "ioc_first" if ioc_first else "replace_first"},
        "got": got,
        "exp": exp,
        "fills": got_rows,
        "raw_row_count": len(got_rows),
        "raw_total_lots": sum(r[1] for r in got_rows),
        "branch_evidence": {"new_fills": new_fills, "mut_check": "root.new_fill_qty"},
    })


@pytest.mark.parametrize("budget", [2, 3])
def test_ag589b_h2_regression_market_replace_baseline(request, budget: int):
    px = 112.0
    data = _market(*[(v, v, v, v) for v in (100, 100, 100, px, px)])
    common = dict(side=OrderSide.SELL, qty=3.0, reduce_only=True, oco_group_id="protected")
    orders = [
        _command(data, 1, "entry", side=OrderSide.BUY, qty=3.0),
        _command(data, 1, "tp", kind=OrderType.LIMIT, price=110.0, **common),
        _command(data, 1, "sl", kind=OrderType.STOP_MARKET, trigger_price=95.0, **common),
        _command(data, 2, "new", action=OrderAction.REPLACE, target_order_id="tp", tif=TimeInForce.FOK, **common),
        _command(data, 2, "other", side=OrderSide.SELL, qty=1.0, reduce_only=True, tif=TimeInForce.IOC),
    ]
    out = _run(data, orders, 4, "rust", capacity=(0, 3, budget, 3, 3), fee=1 / 128)
    got_rows = [[str(r.order_id), float(r.qty), float(r.price)] for r in out.fills]
    exp_rows = [["entry", 3.0, 100.0], ["new", 3.0, 100.0]] if budget >= 3 else [["entry", 3.0, 100.0], ["other", 1.0, 100.0], ["tp", 2.0, px]]
    assert got_rows == exp_rows
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"budget": budget, "inherited_from": "test_oco_capacity_replacement.py"},
        "clock": {"version": 4},
        "got": {"fills": got_rows},
        "exp": {"fills": exp_rows},
        "fills": got_rows,
        "raw_row_count": len(got_rows),
        "raw_total_lots": sum(r[1] for r in got_rows),
        "branch_evidence": {"inherited": True},
    })


@pytest.mark.parametrize("marketable", [True, False])
def test_ag589b_h3_budget0_guard(request, marketable: bool):
    out, px = _build_and_run(5, "rust", 1, marketable=marketable, ioc_first=False, budget=0)
    got_rows = [[str(r.order_id), float(r.qty), float(r.price)] for r in out.fills]
    exp_rows = [["entry", 3.0, 100.0], ["tp", 3.0, float(px)]]
    assert got_rows == exp_rows and float(_commands(out).loc["new", "fill_qty"]) == 0.0
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"marketable": marketable, "budget": 0},
        "clock": {"guard": "budget0"},
        "got": {"fills": got_rows},
        "exp": {"fills": exp_rows},
        "fills": got_rows,
        "raw_row_count": len(got_rows),
        "raw_total_lots": sum(r[1] for r in got_rows),
        "branch_evidence": {"guard": True},
    })
