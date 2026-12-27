"""AG600. gap owner liquidation."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt import (
    AccountConfig,
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    LiquidationCloseoutV2,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
)
from quantbt.core.accounting_contracts import build_native_accounting_audit
from quantbt.core.candle_capacity import CandleFillCapacityV1

from tests.q12116.test_gap_stop_competition import candle
from tests.q12116.test_r3_b_chronology import FLAT, _command, _market

SEED = 20261600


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
            "round": "AG600",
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


def _run_gap(backend: str, clock, side: int, gap: int, depth: int, bar4=FLAT):
    frame = _market(FLAT, FLAT, candle(side, -20), candle(side, 5), bar4)
    at = 100 - side * 20
    cash = 200 + at + 1000 / 256 + gap
    cap = CandleFillCapacityV1(tuple((float(q),) for q in (0, 10, depth, 10, 10)))
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=clock(tuple((frame.index - (frame.index[1] - frame.index[0])).asi8.tolist()), "OHLC", fill_capacity=cap),
        input_mode="orders", profile="audit", backend=backend,
        account=AccountConfig(cash, leverage=8.0, maintenance_ratio=0.1, liquidation_execution=LiquidationCloseoutV2(additional_fee_rate=1 / 128)),
        fee_rate=1 / 256, slippage_bps=0.0, use_funding=False, qty_step=1.0,
    )
    enter, leave = (OrderSide.BUY, OrderSide.SELL) if side == 1 else (OrderSide.SELL, OrderSide.BUY)
    orders = [_command(frame, 1, k, side=enter, qty=n, strategy_id=k) for k, n in [("z", 4), ("a", 6)]]
    orders += [_command(frame, 1, "sl" + k, side=leave, qty=n, strategy_id=k, reduce_only=True, kind=OrderType.STOP_MARKET, trigger_price=100 - 5 * side) for k, n in [("a", 6), ("z", 4)]]
    return frame, ep.simulate(data=frame, symbols=["X"], order_commands=orders), cash, at


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("gap", [-1, 0, 1])
def test_ag600_h1a_gap_owner_liquidation_threshold(
    request, backend: str, clock, side: int, gap: int
):
    depth = 4
    _, out, cash, at = _run_gap(backend, clock, side, gap, depth)
    rebound = 100 + side * 5
    liquid = gap <= 0
    lots = [4, 6] if liquid else [6, 4]
    first = min(depth, lots[0])
    other = depth - first
    owners = ["z", "a"] if liquid else ["a", "z"]
    exp_fills = [[4 * side, 100.0], [6 * side, 100.0]]
    exp_owners = ["z", "a"]
    for p, ns in [(at, (first, other)), (rebound, (lots[0] - first, lots[1] - other))]:
        for who, n in zip(owners, ns, strict=True):
            if n:
                exp_fills.append([-side * n, float(p)])
                exp_owners.append(who)
    fees = 1000 / 256 + (depth * at + (10 - depth) * rebound) * (3 if liquid else 1) / 256
    eq = cash - 20 * depth + 5 * (10 - depth) - fees
    actual_fills = [[int(f.signed_qty), float(f.price)] for f in out.fills]
    got = {
        "fills": actual_fills,
        "owners": [str(f.metadata["strategy_id"]) for f in out.fills],
        "liquidated": bool(out.liquidated),
        "fees": round(float(out.fees.sum()), 10),
        "equity": round(float(out.equity.iloc[-1]), 10),
    }
    exp = {
        "fills": exp_fills,
        "owners": exp_owners,
        "liquidated": liquid,
        "fees": round(fees, 10),
        "equity": round(eq, 10),
    }
    assert _first_diff(got, exp) is None
    assert build_native_accounting_audit(out).invariants["passed"]
    mut = deepcopy(got)
    mut["liquidated"] = not mut["liquidated"]
    assert _first_diff(mut, exp) == "root.liquidated"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"backend": backend, "clock": clock.__name__, "side": side, "gap": gap},
        "clock": {"depth": depth, "gap": gap},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[0]) for r in actual_fills),
        "branch_evidence": {"liquidated": liquid, "mut_check": "root.liquidated"},
    })


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", [-1, 1])
def test_ag600_h1b_future_bar4_invariance(request, backend: str, side: int):
    f0, o0, _, _ = _run_gap(backend, ChronologicalOHLCV1, side, 0, 4, bar4=FLAT)
    f1, o1, _, _ = _run_gap(backend, ChronologicalOHLCV1, side, 0, 4, bar4=candle(side, 10))
    assert not f0.equals(f1)
    g0 = {"fills": [[int(f.signed_qty), float(f.price)] for f in o0.fills], "eq": round(float(o0.equity.iloc[-1]), 10)}
    g1 = {"fills": [[int(f.signed_qty), float(f.price)] for f in o1.fills], "eq": round(float(o1.equity.iloc[-1]), 10)}
    assert _first_diff(g0, g1) is None
    mut = deepcopy(g0)
    mut["eq"] += 1.0
    assert _first_diff(mut, g1) == "root.eq"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"backend": backend, "side": side},
        "clock": {"future_bar4": True},
        "got": g0,
        "exp": g1,
        "fills": g0["fills"],
        "raw_row_count": len(g0["fills"]),
        "raw_total_lots": sum(abs(r[0]) for r in g0["fills"]),
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.eq"},
    })


@pytest.mark.parametrize("gap", [-1, 1])
def test_ag600_h2_regression_depth0_gap(request, gap: int):
    _, out, _, _ = _run_gap("rust", ChronologicalOHLCV1, 1, gap, 0)
    actual_fills = [[int(f.signed_qty), float(f.price)] for f in out.fills]
    assert bool(out.liquidated) == (gap <= 0)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"gap": gap},
        "clock": {"regression": "depth0_gap"},
        "got": {"liquidated": bool(out.liquidated)},
        "exp": {"liquidated": gap <= 0},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[0]) for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("gap", [0, 1])
def test_ag600_h3_depth10_exact_threshold_guard(request, gap: int):
    _, out, _, _ = _run_gap("rust", CloseIngressOHLCV1, -1, gap, 10)
    actual_fills = [[int(f.signed_qty), float(f.price)] for f in out.fills]
    assert bool(out.liquidated) == (gap == 0)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"gap": gap},
        "clock": {"guard": "gap_0_vs_1_depth10"},
        "got": {"liquidated": bool(out.liquidated)},
        "exp": {"liquidated": gap == 0},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[0]) for r in actual_fills),
        "branch_evidence": {"guard": f"gap:{gap}"},
    })
