"""AG366 independent audit: Limit bracket tick walk — separates `Open == limit`
(`open_shift=-1`, marketable at limit) vs `Open == SL` (`open_shift=-2`,
marketable at SL!) while holding bar High/Low fixed (`H=px(106), L=px(97),
C=px(101)`). Per Codex `06:10:12Z` REVIEW:
  - Moves the 16 `open_shift=0` reference cases to `H2` regression!
  - Uses **directional inequality** (`sign == 1`: TP if `tick >= tp_px`, SL if
    `tick <= sl_px`; `sign == -1`: TP if `tick <= tp_px`, SL if `tick >= sl_px`)
    instead of `tick == sl_px`, verifying both trigger condition and actual
    fill price across `python`/`rust`, `V4`/`V5`, `BUY`/`SELL`, `OHLC`/`OLHC`.

Hypotheses:
  - H1 [new, ENGINE] (32 cases): runtime in ("python", "rust"), contract in
    (ChronologicalOHLCV1, CloseIngressOHLCV1), side in (OrderSide.BUY, OrderSide.SELL),
    path in ("OHLC", "OLHC"), open_shift in (-1, -2) (`Open == limit` vs `Open == SL`).
  - H2 [regression, ENGINE] (16 cases): `open_shift=0` reference cases matching
    `test_limit_bracket_tick_walk.py` `(106, 97, 101)` across runtime/contract/side/path.
  - H3 [new, GUARD] (4 cases): `test_a03_gap_oco_priority_is_a_scenario_and_not_a_continuous_move`
    verifying `open_gap_priority == "MODELED_SAME_POINT_PRIORITY"` and
    `not observed_intrabar_order` for gap=True/False, python/rust.

Seed: 20261366.
Route: QuantBTEndpoint.event_driven_chronological (V4/V5, python/rust).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.orders import OrderCommand
from tests.q12116.test_same_bar_bracket_ownership import (
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    FEE,
    INDEX,
    OPENING,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    SYMBOL,
    _commands,
    _frame,
    _spec,
)

SEED = 20261366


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


def _run_bracket_case(runtime: str, contract, side: OrderSide, path: str, open_shift: int):
    sign = int(side.sign)

    def px(level: int) -> int:
        return 100 + sign * (level - 100)

    open_px = px(100 + open_shift)
    high_px, low_px = sorted((px(106), px(97)), reverse=True)
    close_px = px(101)
    entry_limit = px(99)
    tp_px = px(105)
    sl_px = px(98)

    frame = _frame(side, OrderType.LIMIT)
    frame.iloc[2, :4] = [open_px, high_px, low_px, close_px]
    frame.iloc[3, :4] = close_px
    assert (float(frame.iloc[2, 1]), float(frame.iloc[2, 2])) == (float(high_px), float(low_px))
    assert float(frame.iloc[2, 0]) == float(open_px)

    placed = INDEX[1] if contract is CloseIngressOHLCV1 else INDEX[2]
    spec = replace(
        _spec(side, OrderType.LIMIT, timestamp=placed),
        entry_price=entry_limit,
        take_profit_price=tp_px,
        stop_loss_price=sl_px,
    )
    entry, tp, sl = _commands(spec)
    res = QuantBTEndpoint.event_driven_chronological(
        chronology=contract(OPENING, path),
        input_mode="orders",
        backend=runtime,
        initial_capital=1000.0,
        leverage=10.0,
        fee_rate=FEE,
        use_funding=False,
    ).simulate(data={SYMBOL: frame}, order_commands=(entry, sl, tp))

    # Independent directional-inequality tick-by-tick walk oracle.
    def hit_entry(tick: int) -> bool:
        return tick <= entry_limit if sign == 1 else tick >= entry_limit

    def hit_tp(tick: int) -> bool:
        return tick >= tp_px if sign == 1 else tick <= tp_px

    def hit_sl(tick: int) -> bool:
        return tick <= sl_px if sign == 1 else tick >= sl_px

    route = dict(O=open_px, H=high_px, L=low_px, C=close_px)
    exp_fills = []
    if hit_entry(open_px):
        exp_fills.append([entry.order_id, open_px, 1.0])
        if hit_tp(open_px):
            exp_fills.append([tp.order_id, open_px, 1.0])
        elif hit_sl(open_px):
            exp_fills.append([sl.order_id, open_px, 1.0])
    for start, end in zip(path, path[1:]):
        a, b = route[start], route[end]
        step = 1 if a < b else -1
        for tick in range(a + step, b + step, step):
            if not exp_fills and hit_entry(tick):
                exp_fills.append([entry.order_id, tick, 1.0])
            elif len(exp_fills) == 1:
                if hit_tp(tick):
                    exp_fills.append([tp.order_id, tick, 1.0])
                elif hit_sl(tick):
                    exp_fills.append([sl.order_id, tick, 1.0])

    exp_exit_id = exp_fills[1][0] if len(exp_fills) == 2 else None
    exp_oco_cancel = (
        sorted([sl.order_id if exp_exit_id == tp.order_id else tp.order_id])
        if exp_exit_id is not None
        else []
    )
    entry_fill_px = exp_fills[0][1]
    exp_pos = float(sign if len(exp_fills) == 1 else 0)
    exp_pnl = sign * ((exp_fills[1][1] if len(exp_fills) == 2 else close_px) - entry_fill_px)
    exp_fees = FEE * sum(f[1] for f in exp_fills)
    exp_eq = 1000.0 + exp_pnl - exp_fees

    life = res.metadata["chronology_lifecycle_v1"]
    got_cancels = sorted(str(x) for x in life.query("event_name == 'cancel'")["order_id"].tolist())
    got = {
        "fills": [[str(f.order_id), round(float(f.price), 8), round(float(f.qty), 8)] for f in res.fills],
        "fill_bars_match_bar2": all(f.timestamp == INDEX[2] for f in res.fills),
        "oco_canceled": got_cancels,
        "terminal_pos": round(float(res.positions.iloc[-1, 0]), 8),
        "fees": round(float(res.fees.sum()), 8),
        "equity": round(float(res.equity.iloc[-1]), 8),
    }
    exp = {
        "fills": [[str(oid), round(float(p), 8), round(float(q), 8)] for oid, p, q in exp_fills],
        "fill_bars_match_bar2": True,
        "oco_canceled": exp_oco_cancel,
        "terminal_pos": round(exp_pos, 8),
        "fees": round(exp_fees, 8),
        "equity": round(exp_eq, 8),
    }
    return got, exp


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize("contract", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("side", [OrderSide.BUY, OrderSide.SELL])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("open_shift", [-1, -2])
def test_ag366_h1_open_equals_limit_vs_sl_directional_oracle(
    request, runtime: str, contract, side: OrderSide, path: str, open_shift: int
):
    got, exp = _run_bracket_case(runtime, contract, side, path, open_shift)
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["fills"][0][1] += 1.0
    assert _first_diff(bad, exp) == "fills"

    _record(
        {
            "round": "AG366",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "runtime": runtime,
                "contract": contract.__name__,
                "side": side.name,
                "path": path,
                "open_shift": open_shift,
                "open_role": "limit" if open_shift == -1 else "sl",
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize("contract", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("side", [OrderSide.BUY, OrderSide.SELL])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
def test_ag366_h2_reg_limit_bracket_open_shift_0(
    request, runtime: str, contract, side: OrderSide, path: str
):
    got, exp = _run_bracket_case(runtime, contract, side, path, 0)
    assert _first_diff(got, exp) is None
    _record(
        {
            "round": "AG366",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"runtime": runtime, "contract": contract.__name__, "side": side.name, "path": path},
        }
    )


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize("gap", [False, True])
def test_ag366_h3_gap_oco_priority_assumption_notice(request, runtime: str, gap: bool):
    frame = _frame(OrderSide.BUY, OrderType.MARKET)
    frame.iloc[2, :4] = [92 if gap else 100, 100, 91, 93]
    frame.iloc[3, :4] = 93
    orders = tuple(
        OrderCommand(
            timestamp=INDEX[1],
            order_id=name,
            symbol=SYMBOL,
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            price=level,
            qty=qty,
            oco_group_id="entries",
        )
        for name, level, qty in (("deep", 95.0, 2.0), ("near", 98.0, 1.0))
    )
    res = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(OPENING, "OHLC"),
        input_mode="orders",
        backend=runtime,
        initial_capital=1000.0,
        leverage=10.0,
        fee_rate=FEE,
        use_funding=False,
    ).simulate(data={SYMBOL: frame}, order_commands=orders)
    winner, = res.fills
    exp_order = orders[0] if gap else orders[1]
    assert (winner.order_id, winner.qty, winner.price) == (exp_order.order_id, exp_order.qty, 92 if gap else 98)
    notice = res.metadata["ohlcv_execution_assumptions_v1"]
    assert notice["open_gap_priority"] == "MODELED_SAME_POINT_PRIORITY"
    assert not notice["observed_intrabar_order"]
    _record(
        {
            "round": "AG366",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"runtime": runtime, "gap": gap},
            "expected": "MODELED_SAME_POINT_PRIORITY",
        }
    )
