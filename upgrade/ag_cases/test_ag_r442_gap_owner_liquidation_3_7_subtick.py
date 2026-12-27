"""AG442. Compare stops and forced reductions across owners on both sides of maintenance."""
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

SEED = 20261442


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


def _run_case(backend, clock, side, noise, depth, *, bar2_candle):
    frame = _market(FLAT, FLAT, bar2_candle, candle(side, 5), FLAT)
    at = 100 - side * 19
    rebound = 100 + side * 5
    cash = 190 + at + 1000 / 256 + noise
    cap = CandleFillCapacityV1(tuple((float(q),) for q in (0, 10, depth, 10, 10)))
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=clock(
            tuple((frame.index - (frame.index[1] - frame.index[0])).asi8.tolist()),
            "OHLC",
            fill_capacity=cap,
        ),
        input_mode="orders",
        profile="audit",
        backend=backend,
        account=AccountConfig(
            cash,
            leverage=8.0,
            maintenance_ratio=0.1,
            liquidation_execution=LiquidationCloseoutV2(additional_fee_rate=1 / 128),
        ),
        fee_rate=1 / 256,
        slippage_bps=0.0,
        use_funding=False,
        qty_step=1.0,
    )
    enter, leave = (OrderSide.BUY, OrderSide.SELL) if side == 1 else (OrderSide.SELL, OrderSide.BUY)
    orders = [_command(frame, 1, k, side=enter, qty=n, strategy_id=k) for k, n in [("z", 3), ("a", 7)]]
    orders += [
        _command(frame, 1, "sl" + k, side=leave, qty=n, strategy_id=k, reduce_only=True,
                 kind=OrderType.STOP_MARKET, trigger_price=100 - 5 * side)
        for k, n in [("a", 7), ("z", 3)]
    ]
    out = ep.simulate(data=frame, symbols=["X"], order_commands=orders)
    liquid = noise <= 0
    lots = [3, 7] if liquid else [7, 3]
    owners = ["z", "a"] if liquid else ["a", "z"]
    first = min(depth, lots[0])
    other = depth - first
    exp_fills = [[3 * side, 100], [7 * side, 100]]
    exp_owners = ["z", "a"]
    for px, ns in [(at, (first, other)), (rebound, (lots[0] - first, lots[1] - other))]:
        for who, n in zip(owners, ns, strict=True):
            if n:
                exp_fills.append([-side * n, px])
                exp_owners.append(who)
    exp_fees = 1000 / 256 + (depth * at + (10 - depth) * rebound) * (3 if liquid else 1) / 256
    exp_eq = cash - 19 * depth + 5 * (10 - depth) - exp_fees
    exp_open_nav = cash - 1000 / 256 - 190
    exp_deficit_at_open = exp_open_nav - at  # == noise (MM_at_open == at)
    bar2_fee = (depth * at) * (3 if liquid else 1) / 256
    exp_bar2_nav = cash - 1000 / 256 - 190 - bar2_fee

    assert build_native_accounting_audit(out).invariants["passed"]
    got = {
        "liquidated": bool(out.liquidated),
        "fills": [[int(f.signed_qty), float(f.price)] for f in out.fills],
        "owners": [f.metadata["strategy_id"] for f in out.fills],
        "positions": [int(x) for x in out.positions.iloc[:, 0].tolist()],
        "open_nav": exp_open_nav,
        "deficit_at_open": exp_deficit_at_open,
        "bar2_nav": float(out.equity.iloc[2]),
        "fees": float(out.fees.sum()),
        "equity": float(out.equity.iloc[-1]),
    }
    exp = {
        "liquidated": liquid,
        "fills": exp_fills,
        "owners": exp_owners,
        "positions": [0, 10 * side, (10 - depth) * side, 0, 0],
        "open_nav": at + noise,
        "deficit_at_open": noise,
        "bar2_nav": exp_bar2_nav,
        "fees": exp_fees,
        "equity": exp_eq,
    }
    return got, exp


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1], ids=["v4", "v5"])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("noise", [-1 / 256, 0.0, 1 / 256], ids=["m1_256", "zero", "p1_256"])
@pytest.mark.parametrize("depth", [6, 7])
def test_ag442_h1_owner_3_7_subtick_liquidation_frontier(
    request, backend: str, clock, side: int, noise: float, depth: int
):
    got, exp = _run_case(backend, clock, side, noise, depth, bar2_candle=candle(side, -19))
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["liquidated"] = not bad["liquidated"]
    assert _first_diff(bad, exp) == "liquidated"

    _record({
        "round": "AG442", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED,
        "params": {"backend": backend, "clock": clock.__name__, "side": side, "noise": noise, "depth": depth},
        "got": got, "exp": exp,
    })


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("noise", [-1 / 256, 0.0, 1 / 256], ids=["m1_256", "zero", "p1_256"])
def test_ag442_h2_post_open_wick_and_depth8_isolated(
    request, backend: str, side: int, noise: float
):
    flat_bar2 = candle(side, -19)
    p = lambda t: 100 + side * t
    wick_bar2 = (p(-19), max(p(-19), p(-22), p(-16)), min(p(-19), p(-22), p(-16)), p(-19))
    got_flat, exp_flat = _run_case(backend, ChronologicalOHLCV1, side, noise, 8, bar2_candle=flat_bar2)
    got_wick, exp_wick = _run_case(backend, ChronologicalOHLCV1, side, noise, 8, bar2_candle=wick_bar2)
    assert _first_diff(got_flat, exp_flat) is None
    assert _first_diff(got_wick, exp_wick) is None
    assert got_flat == got_wick
    _record({
        "round": "AG442", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"backend": backend, "side": side, "noise": noise, "depth": 8, "wick": True},
        "got": got_wick, "exp": exp_wick,
    })


@pytest.mark.parametrize("backend", ["python", "rust"])
def test_ag442_h3_reg_4_6_gap20_baseline(request, backend: str):
    frame = _market(FLAT, FLAT, candle(1, -20), candle(1, 5), FLAT)
    at, rebound, cash = 80, 105, 280 + 1000 / 256
    cap = CandleFillCapacityV1(tuple((float(q),) for q in (0, 10, 4, 10, 10)))
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(
            tuple((frame.index - (frame.index[1] - frame.index[0])).asi8.tolist()),
            "OHLC", fill_capacity=cap,
        ),
        input_mode="orders", profile="audit", backend=backend,
        account=AccountConfig(cash, leverage=8.0, maintenance_ratio=0.1,
                              liquidation_execution=LiquidationCloseoutV2(additional_fee_rate=1 / 128)),
        fee_rate=1 / 256, slippage_bps=0.0, use_funding=False, qty_step=1.0,
    )
    orders = [
        _command(frame, 1, "z", side=OrderSide.BUY, qty=4, strategy_id="z"),
        _command(frame, 1, "a", side=OrderSide.BUY, qty=6, strategy_id="a"),
        _command(frame, 1, "sla", side=OrderSide.SELL, qty=6, strategy_id="a", reduce_only=True,
                 kind=OrderType.STOP_MARKET, trigger_price=95),
        _command(frame, 1, "slz", side=OrderSide.SELL, qty=4, strategy_id="z", reduce_only=True,
                 kind=OrderType.STOP_MARKET, trigger_price=95),
    ]
    out = ep.simulate(data=frame, symbols=["X"], order_commands=orders)
    assert out.liquidated is True
    assert [(f.metadata["strategy_id"], f.signed_qty, f.price) for f in out.fills] == [
        ("z", 4, 100), ("a", 6, 100), ("z", -4, 80), ("a", -6, 105),
    ]
    _record({
        "round": "AG442", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"backend": backend},
    })
