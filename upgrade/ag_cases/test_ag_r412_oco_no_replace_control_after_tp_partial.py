"""AG412 independent audit: OCO capacity replacement control (GOAL_AG411_415_VI.md)
— after a 1-lot TP partial on bar 2, compares **NO REPLACE** (`do_replace=False`)
vs **REPLACE FOK qty=2** (`do_replace=True`) when bar-3 capacity is `1` vs `2`
(`budget in (1, 2)`), with an independent 1-lot reduce-only `IOC` afterward and
bar 4 crossing `SL` (`90` long / `110` short)! Records `working_qty` per ID,
actual fills, fees, remaining reducible lots, and exact `Decimal` equity —
distinguishing plain fill-OCO retirement of `SL`!

Hypotheses:
  - H1 [new, ENGINE] (32 cases): version in (4, 5), backend in ("python", "rust"),
    sign in (-1, 1), do_replace in (False, True), budget in (1, 2).
  - H2 [regression, ENGINE] (4 cases): reference `test_atomic_replacement_contends_with_an_unrelated_ioc`
    subset (version in (4, 5), backend in ("python", "rust"), sign=1, budget=3, profit=True).
  - H3 [new, GUARD] (2 cases): NO-REPLACE control (`do_replace=False, budget=1,
    sign=1`) proves `sl.working_qty == 0` and `sl.fill_qty == 0` even when bar 4
    falls to `90` (fill-OCO already retired `sl` on bar-2 partial TP fill!).

Seed: 20261412.
Route: QuantBTEndpoint.event_driven_chronological (V4/V5, python/rust).
"""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt import OrderAction, OrderSide, OrderType, TimeInForce
from tests.q12116.test_r3_b_chronology import _command, _commands, _market, _run

SEED = 20261412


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


def _run_control(version: int, backend: str, sign: int, do_replace: bool, budget: int):
    tp_px = 100 + sign * 10
    sl_px = 100 - sign * 5
    bar4_px = 100 - sign * 10  # crosses SL on bar 4
    data = _market(
        (100, 100, 100, 100),
        (100, 100, 100, 100),
        (100, max(100, tp_px), min(100, tp_px), 100),
        (100, 100, 100, 100),
        (bar4_px, bar4_px, bar4_px, bar4_px),
    )
    opening, closing = (OrderSide.BUY, OrderSide.SELL) if sign > 0 else (OrderSide.SELL, OrderSide.BUY)
    common = dict(side=closing, qty=3.0, reduce_only=True, oco_group_id="protected")
    orders = [
        _command(data, 1, "entry", side=opening, qty=3.0),
        _command(data, 1, "tp", kind=OrderType.LIMIT, price=tp_px, **common),
        _command(data, 1, "sl", kind=OrderType.STOP_MARKET, trigger_price=sl_px, **common),
    ]
    if do_replace:
        orders.append(
            _command(
                data, 3, "new", action=OrderAction.REPLACE, target_order_id="tp",
                tif=TimeInForce.FOK, side=closing, qty=2.0, reduce_only=True, oco_group_id="protected",
            )
        )
    orders.append(_command(data, 3, "other", side=closing, qty=1.0, reduce_only=True, tif=TimeInForce.IOC))
    out = _run(data, orders, version, backend, capacity=(0, 3, 1, budget, 3), fee=1 / 128)

    # Bar 2: tp fills 1 -> fill-OCO cancels sl immediately (sl.working=0, sl.fill=0).
    # Bar 3: if do_replace and budget==2 -> new FOK fills 2 @ 100 (flat!);
    #        otherwise other IOC fills 1 @ 100, leaving 1 lot open & tp working=2.
    exp_fills = [["entry", 3.0, 100.0], ["tp", 1.0, float(tp_px)]]
    if do_replace and budget >= 2:
        exp_fills.append(["new", 2.0, 100.0])
        exp_pos = 0.0
        exp_tp_w = 0.0
    else:
        exp_fills.append(["other", 1.0, 100.0])
        exp_pos = float(sign)
        exp_tp_w = 2.0

    exp_fee = sum(Decimal(str(q)) * Decimal(str(p)) for _, q, p in exp_fills) / Decimal(128)
    exp_realized = Decimal(sign) * sum(Decimal(str(q)) * (Decimal(str(p)) - Decimal(100)) for _, q, p in exp_fills[1:])
    exp_unreal = Decimal(str(exp_pos)) * Decimal(str(bar4_px - 100))
    exp_eq = Decimal(1000) + exp_realized + exp_unreal - exp_fee
    audit = _commands(out)

    got = {
        "fills": [[str(f.order_id), float(f.qty), float(f.price)] for f in out.fills],
        "sl_working": float(audit.loc["sl", "working_qty"]),
        "sl_fill": float(audit.loc["sl", "fill_qty"]),
        "tp_working": float(audit.loc["tp", "working_qty"]),
        "terminal_pos": float(out.positions.iloc[-1, 0]),
        "fees_exact": format(Decimal(str(out.fees.sum())).normalize(), "f"),
        "equity_exact": format(Decimal(str(out.equity.iloc[-1])).normalize(), "f"),
    }
    exp = {
        "fills": exp_fills,
        "sl_working": 0.0,
        "sl_fill": 0.0,
        "tp_working": exp_tp_w,
        "terminal_pos": exp_pos,
        "fees_exact": format(exp_fee.normalize(), "f"),
        "equity_exact": format(exp_eq.normalize(), "f"),
    }
    return got, exp


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("do_replace", [False, True])
@pytest.mark.parametrize("budget", [1, 2])
def test_ag412_h1_no_replace_vs_fok_replace_after_tp_partial(
    request, version: int, backend: str, sign: int, do_replace: bool, budget: int
):
    got, exp = _run_control(version, backend, sign, do_replace, budget)
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["sl_working"] = 1.0
    assert _first_diff(bad, exp) == "sl_working"

    _record(
        {
            "round": "AG412",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"version": version, "backend": backend, "sign": sign, "do_replace": do_replace, "budget": budget},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
def test_ag412_h2_reg_atomic_replace_baseline(request, version: int, backend: str):
    data = _market(*[(v, v, v, v) for v in (100, 100, 100, 112, 112)])
    common = dict(side=OrderSide.SELL, qty=3.0, reduce_only=True, oco_group_id="protected")
    orders = [
        _command(data, 1, "entry", side=OrderSide.BUY, qty=3.0),
        _command(data, 1, "tp", kind=OrderType.LIMIT, price=110, **common),
        _command(data, 1, "sl", kind=OrderType.STOP_MARKET, trigger_price=95, **common),
        _command(data, 2, "new", action=OrderAction.REPLACE, target_order_id="tp", tif=TimeInForce.FOK, **common),
        _command(data, 2, "other", side=OrderSide.SELL, qty=1.0, reduce_only=True, tif=TimeInForce.IOC),
    ]
    out = _run(data, orders, version, backend, capacity=(0, 3, 3, 3, 3), fee=1 / 128)
    assert [(r.order_id, r.qty, r.price) for r in out.fills] == [("entry", 3, 100), ("new", 3, 100)]
    _record(
        {
            "round": "AG412",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"version": version, "backend": backend},
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
def test_ag412_h3_no_replace_control_proves_fill_oco_retired_sl(request, backend: str):
    got, exp = _run_control(4, backend, 1, False, 1)
    assert _first_diff(got, exp) is None
    assert got["sl_working"] == 0.0 and got["sl_fill"] == 0.0 and got["tp_working"] == 2.0
    _record(
        {
            "round": "AG412",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"backend": backend},
            "expected": "fill_oco_retired_sl_without_replace",
        }
    )
