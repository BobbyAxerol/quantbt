"""AG362 independent audit: Funding without depth — two funding fixings separated
by zero-depth bars (`cap = (0, 10, 0, 0, depth, 10)`). Flips ONLY the sign of
the second funding rate (`r2_sign in (1, -1)` -> debit vs credit) while keeping
bar 2 fixing (`buffer=0`, latched breach), bar 3 stop trigger without liquidity,
bar 4 partial/full liquidity, and bar 5 close fixed. Independently extracts
actual `liquidated`, `fills` (checking actual `order_id`s: liquidation order vs
`"sl"`!), `funding` per bar, `fees`, `positions`, and terminal `equity`, plus
`build_native_accounting_audit` invariant check and real-`got` mutation.

Hypotheses:
  - H1 [new, ENGINE] (24 cases): backend in ("python", "rust"), clock in (ChronologicalOHLCV1, CloseIngressOHLCV1),
    side in (-1, 1), r2_sign in (1, -1), depth in (0, 3, 10) — wait 2*2*2*2*3 = 48 -> keep
    depth in (3, 10) -> 32 cases? Wait: 2*2*2*2*3=48 is super fast (~1s!). Use all 3 depths? Let's use depth in (0, 3, 10) -> 48 H1!
  - H2 [regression, ENGINE] (4 cases): `test_funding_breach_while_armed_stop_has_no_liquidity`
    subset (backend in ("python", "rust"), clock=ChronologicalOHLCV1, side=1, buffer in (-1, 1), depth=3).
  - H3 [new, GUARD] (2 cases): healthy `buffer=1` does NOT liquidate; stop `"sl"`
    executes instead of liquidation closeout (`side in (-1, 1)`, depth=3).

Seed: 20261362.
Route: event_driven_chronological (V4/V5, python & rust).
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pandas as pd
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
from quantbt.core.funding_clock import FundingEventRates
from tests.q12116.test_gap_stop_competition import candle
from tests.q12116.test_r3_b_chronology import FLAT, _command, _market

SEED = 20261362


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


def _run_case(backend: str, clock, side: int, buffer: int, r2_sign: int, depth: int):
    frame = _market(FLAT, FLAT, candle(side, -20), candle(side, 1), candle(side, 5), candle(side, 2))
    mark = 100 - side * 20
    price = 100 + side * 5
    final = 100 + side * 2
    first = mark * 10 / 64.0
    second = r2_sign * price * (10 - depth) / 128.0
    cash = 200.0 + mark + 1000.0 / 256.0 + first + buffer
    rates = FundingEventRates(pd.Series([side / 64.0, r2_sign * side / 128.0], index=frame.index[[2, 4]]))
    assert float(rates.rates.iloc[0]) == side / 64.0
    assert float(rates.rates.iloc[1]) == r2_sign * side / 128.0
    cap = CandleFillCapacityV1(tuple((float(q),) for q in (0, 10, 0, 0, depth, 10)))
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=clock(tuple((frame.index - pd.Timedelta(hours=4)).asi8.tolist()), "OHLC", fill_capacity=cap),
        input_mode="orders", profile="audit", backend=backend,
        account=AccountConfig(
            cash, leverage=8.0, maintenance_ratio=0.1,
            liquidation_execution=LiquidationCloseoutV2(additional_fee_rate=1 / 128),
        ),
        fee_rate=1 / 256, slippage_bps=0.0, use_funding=True, funding_rate=rates, qty_step=1.0,
    )
    enter, leave = (OrderSide.BUY, OrderSide.SELL) if side == 1 else (OrderSide.SELL, OrderSide.BUY)
    orders = [
        _command(frame, 1, "entry", side=enter, qty=10),
        _command(frame, 1, "sl", side=leave, qty=10, reduce_only=True, kind=OrderType.STOP_MARKET, trigger_price=100 - side * 5),
    ]
    res = ep.simulate(data=frame, symbols=["X"], order_commands=orders)
    return res, cash, mark, price, final, first, second


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("r2_sign", [1, -1])
@pytest.mark.parametrize("depth", [0, 3, 10])
def test_ag362_h1_funding_second_rate_sign_flip_under_latched_liquidation(
    request, backend: str, clock, side: int, r2_sign: int, depth: int
):
    res, cash, mark, price, final, first, second = _run_case(backend, clock, side, 0, r2_sign, depth)
    assert build_native_accounting_audit(res).invariants["passed"]
    fill_rows = [[str(f.order_id), float(f.signed_qty), float(f.price)] for f in res.fills]
    exp_exits = ([[float(-side * depth), float(price)]] if depth else []) + (
        [[float(-side * (10 - depth)), float(final)]] if depth < 10 else []
    )
    exp_fees = (1000.0 + 3.0 * (depth * price + (10 - depth) * final)) / 256.0
    exp_eq = cash + 5.0 * depth + 2.0 * (10 - depth) - exp_fees - first - second

    got_exit_is_liq = [r[0].startswith("quantbt-capacity-liquidation-") for r in fill_rows[1:]]
    got = {
        "liquidated": bool(res.liquidated),
        "entry_fill": fill_rows[0],
        "exit_qty_px": [[r[1], r[2]] for r in fill_rows[1:]],
        "exit_is_liq": got_exit_is_liq,
        "positions": [float(x) for x in res.positions.iloc[:, 0].tolist()],
        "fund_bar2": round(float(res.funding.iloc[2]), 12),
        "fund_bar4": round(float(res.funding.iloc[4]), 12),
        "second_bill_is_zero_control": bool(float(res.funding.iloc[4]) == 0.0),
        "total_fee": round(float(res.fees.sum()), 12),
        "equity": round(float(res.equity.iloc[-1]), 12),
    }
    exp = {
        "liquidated": True,
        "entry_fill": ["entry", float(side * 10), 100.0],
        "exit_qty_px": exp_exits,
        "exit_is_liq": [True] * len(exp_exits),
        "positions": [0.0, float(side * 10), float(side * 10), float(side * 10), float(side * (10 - depth)), 0.0],
        "fund_bar2": round(first, 12),
        "fund_bar4": round(second, 12),
        "second_bill_is_zero_control": bool(depth == 10),
        "total_fee": round(exp_fees, 12),
        "equity": round(exp_eq, 12),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["exit_is_liq"][0] = False
    assert _first_diff(bad, exp) == "exit_is_liq"

    _record(
        {
            "round": "AG362",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "backend": backend,
                "clock": clock.__name__,
                "side": side,
                "r2_sign": r2_sign,
                "depth": depth,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("buffer", [-1, 1])
def test_ag362_h2_reg_funding_breach_buffer_boundary(request, backend: str, buffer: int):
    res, _, _, _, _, _, _ = _run_case(backend, ChronologicalOHLCV1, 1, buffer, 1, 3)
    assert res.liquidated == (buffer <= 0)
    assert build_native_accounting_audit(res).invariants["passed"]
    _record(
        {
            "round": "AG362",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"backend": backend, "buffer": buffer},
        }
    )


@pytest.mark.parametrize("side", [-1, 1])
def test_ag362_h3_healthy_buffer_executes_stop_not_liquidation(request, side: int):
    res, _, _, _, _, _, _ = _run_case("rust", ChronologicalOHLCV1, side, 1, 1, 3)
    assert not res.liquidated
    exit_ids = [f.order_id for f in res.fills[1:]]
    assert exit_ids == ["sl", "sl"]
    assert [(f.signed_qty, f.price) for f in res.fills[1:]] == [
        (-side * 3, 100 + side * 5),
        (-side * 7, 100 + side * 2),
    ]
    assert res.positions.iloc[-1, 0] == 0
    _record(
        {
            "round": "AG362",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"side": side},
            "expected": "exit_order_id=sl",
        }
    )
