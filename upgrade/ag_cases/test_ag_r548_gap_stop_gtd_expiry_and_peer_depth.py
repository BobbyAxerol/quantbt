"""AG548. Check stop-limit expiry against a competing order from the same owner."""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import json
import os
from pathlib import Path

import pytest

from quantbt import OrderSide, OrderType, TimeInForce

from tests.q12116.test_gap_stop_competition import candle
from tests.q12116.test_r3_b_chronology import FLAT, _command, _commands, _market, _run

SEED = 20261548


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
            "round": "AG548",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "USD_1000",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": rec["exits"],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("exp_kind", ["ioc", "gtd_bar2", "gtd_bar3"])
@pytest.mark.parametrize("budget", [1, 2])
def test_ag548_h1a_gap_stop_tif_expiry_and_peer_depth(
    request, backend: str, side: int, exp_kind: str, budget: int
):
    data = _market(
        FLAT,
        FLAT,
        candle(side, -10, -5, 0),
        candle(side, 4),
        FLAT,
    )
    enter, leave = (OrderSide.BUY, OrderSide.SELL) if side == 1 else (OrderSide.SELL, OrderSide.BUY)
    tif = TimeInForce.IOC if exp_kind == "ioc" else TimeInForce.GTD
    extra = {} if exp_kind == "ioc" else {"expires_at": data.index[2 if exp_kind == "gtd_bar2" else 3]}
    orders = [
        _command(data, 1, "entry", qty=3, side=enter, strategy_id="alpha"),
        _command(
            data, 1, "stop", qty=3, side=leave, reduce_only=True,
            kind=OrderType.STOP_LIMIT, price=100 - 5 * side, trigger_price=100 - 4 * side,
            tif=tif, strategy_id="alpha", **extra,
        ),
        _command(
            data, 1, "peer", qty=3, side=leave, reduce_only=True,
            kind=OrderType.LIMIT, price=100 + 4 * side, strategy_id="alpha",
        ),
    ]
    out = _run(data, orders, 4, backend, capacity=(0, 3, budget, 3, 3), fee=1 / 128)
    got_fills = [{"order_id": f.order_id, "qty": int(f.qty), "px": int(f.price)} for f in out.fills]
    got = {
        "fills": got_fills,
        "final_pos": int(out.positions.iloc[-1, 0]),
        "fees_num": round(float(out.fees.sum()), 10),
        "equity": round(float(out.equity.iloc[-1]), 10),
    }

    # Independent oracle:
    # Bar 2: open=-10, high/low hits -5 then 0.
    # - ioc: triggers at gap -10 (unfillable at limit -5 on open), immediately expires before rebound/bar3 -> peer fills 3 @ +4
    # - gtd_bar2: triggers at -10, recovers to -5 (fills budget @ -5), expires at end of bar 2 -> peer fills (3-budget) @ +4
    # - gtd_bar3: triggers at -10, fills budget @ -5, still active at bar 3 open (+4) -> stop fills remaining (3-budget) @ +4!
    exp_fills = [{"order_id": "entry", "qty": 3, "px": 100}]
    if exp_kind == "ioc":
        exp_fills.append({"order_id": "peer", "qty": 3, "px": 100 + 4 * side})
    elif exp_kind == "gtd_bar2":
        exp_fills.append({"order_id": "stop", "qty": budget, "px": 100 - 5 * side})
        exp_fills.append({"order_id": "peer", "qty": 3 - budget, "px": 100 + 4 * side})
    else:
        exp_fills.append({"order_id": "stop", "qty": budget, "px": 100 - 5 * side})
        exp_fills.append({"order_id": "stop", "qty": 3 - budget, "px": 100 + 4 * side})

    fee_f = sum(Fraction(r["qty"] * r["px"], 128) for r in exp_fills)
    pnl_f = sum(Fraction(side * r["qty"] * (r["px"] - 100)) for r in exp_fills[1:])
    exp = {
        "fills": exp_fills,
        "final_pos": 0,
        "fees_num": round(float(fee_f), 10),
        "equity": round(float(Fraction(1000) + pnl_f - fee_f), 10),
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"

    mut = deepcopy(got)
    mut["fills"][-1]["px"] += 1
    assert _first_diff(mut, exp) == f"root.fills[{len(exp_fills) - 1}].px"

    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"backend": backend, "side": side, "exp_kind": exp_kind, "budget": budget},
        "clock": {"gap_bar": 2, "rebound_bar": 3, "exp_kind": exp_kind},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "exits": got["fills"][1:],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": sum(r["qty"] for r in got["fills"]),
        "branch_evidence": {"mut_check": f"root.fills[{len(exp_fills) - 1}].px"},
    })


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", [1, -1])
def test_ag548_h1b_future_bar4_divergence_invariance(request, backend: str, side: int):
    d_lo = _market(FLAT, FLAT, candle(side, -10, -5, 0), candle(side, 4), FLAT)
    d_hi = _market(FLAT, FLAT, candle(side, -10, -5, 0), candle(side, 4), candle(side, 10))
    assert float(d_lo.iloc[4, 3]) != float(d_hi.iloc[4, 3])
    enter, leave = (OrderSide.BUY, OrderSide.SELL) if side == 1 else (OrderSide.SELL, OrderSide.BUY)
    cmds = [
        _command(d_lo, 1, "entry", qty=3, side=enter),
        _command(d_lo, 1, "stop", qty=3, side=leave, reduce_only=True, kind=OrderType.STOP_LIMIT, price=100 - 5 * side, trigger_price=100 - 4 * side, tif=TimeInForce.IOC),
        _command(d_lo, 1, "peer", qty=3, side=leave, reduce_only=True, kind=OrderType.LIMIT, price=100 + 4 * side),
    ]
    r_lo = _run(d_lo, cmds, 4, backend, capacity=(0, 3, 2, 3, 3), fee=1 / 128)
    r_hi = _run(d_hi, cmds, 4, backend, capacity=(0, 3, 2, 3, 3), fee=1 / 128)
    got_lo = {"fills": [(f.order_id, int(f.qty), int(f.price)) for f in r_lo.fills], "eq": round(float(r_lo.equity.iloc[-1]), 10)}
    got_hi = {"fills": [(f.order_id, int(f.qty), int(f.price)) for f in r_hi.fills], "eq": round(float(r_hi.equity.iloc[-1]), 10)}
    assert _first_diff(got_lo, got_hi) is None
    mut = deepcopy(got_lo)
    mut["eq"] += 1.0
    assert _first_diff(mut, got_hi) == "root.eq"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"backend": backend, "side": side},
        "clock": {"future_bar": 4},
        "got": got_lo,
        "exp": got_hi,
        "fills": [],
        "exits": [],
        "raw_row_count": len(r_lo.fills),
        "raw_total_lots": int(sum(f.qty for f in r_lo.fills)),
        "branch_evidence": {"future_input_diff": True},
    })


@pytest.mark.parametrize("tif", [TimeInForce.IOC, TimeInForce.FOK])
def test_ag548_h2_regression_conditional_tif_never_steals_retouch(request, tif):
    data = _market(FLAT, FLAT, candle(1, -10, -5, 0), candle(1, 4), FLAT)
    orders = [
        _command(data, 1, "entry", qty=3, side=OrderSide.BUY),
        _command(data, 1, "stop", qty=3, side=OrderSide.SELL, reduce_only=True, kind=OrderType.STOP_LIMIT, price=95, trigger_price=96, tif=tif),
        _command(data, 1, "peer", qty=3, side=OrderSide.SELL, reduce_only=True, kind=OrderType.LIMIT, price=104),
    ]
    out = _run(data, orders, 4, "rust", capacity=(0, 3, 2, 3, 3), fee=1 / 128)
    assert [(f.order_id, int(f.qty), int(f.price)) for f in out.fills] == [("entry", 3, 100), ("peer", 3, 104)]
    got_fills = [{"order_id": f.order_id, "qty": int(f.qty), "px": int(f.price)} for f in out.fills]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"tif": tif.name},
        "clock": {"regression": "test_conditional_tif_at_gap_never_steals_a_later_retouch"},
        "got": {"fills": [(f.order_id, int(f.qty), int(f.price)) for f in out.fills]},
        "exp": {"fills": [("entry", 3, 100), ("peer", 3, 104)]},
        "fills": got_fills,
        "exits": [r for r in got_fills if r["order_id"] != "entry"],
        "raw_row_count": len(got_fills),
        "raw_total_lots": sum(r["qty"] for r in got_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("budget", [0, 3])
def test_ag548_h3_zero_volume_latches_stop_activation(request, budget: int):
    data = _market(FLAT, FLAT, candle(1, -10, -13, -3, -6), candle(1, 3, 5, -2, 0), FLAT)
    orders = [
        _command(data, 1, "entry", qty=3, side=OrderSide.BUY),
        _command(data, 1, "exit", qty=3, side=OrderSide.SELL, reduce_only=True, trigger_price=96, kind=OrderType.STOP_LIMIT, price=97),
    ]
    out = _run(data, orders, 4, "rust", capacity=(0, 3, budget, 3, 3), fee=1 / 128)
    assert _commands(out).loc["exit", "working_qty"] == 0
    assert int(out.positions.iloc[-1, 0]) == 0
    got_work = int(_commands(out).loc["exit", "working_qty"])
    got_pos = int(out.positions.iloc[-1, 0])
    got_fills = [{"order_id": f.order_id, "qty": int(f.qty), "px": int(f.price)} for f in out.fills]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"budget": budget},
        "clock": {"guard": "zero_volume_latch"},
        "got": {"working_qty": got_work, "final_pos": got_pos},
        "exp": {"working_qty": 0, "final_pos": 0},
        "fills": got_fills,
        "exits": [r for r in got_fills if r["order_id"] != "entry"],
        "raw_row_count": len(got_fills),
        "raw_total_lots": sum(r["qty"] for r in got_fills),
        "branch_evidence": {"budget": budget},
    })
