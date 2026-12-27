"""AG411 independent audit: Limit bracket tick walk (GOAL_AG411_415_VI.md) —
changes ONLY `Open` on long side from `98`, `99` to `100` with `limit=99`,
`TP=105`, `SL=98` (mirrored for short), using NEW bar range `H=107, L=96, C=102`
across `OHLC`/`OLHC`, V4/V5, and `python`/`rust`! Proves prices BEFORE entry
cannot activate child orders, checks price improvement at `Open`, first child
order ID, OCO cancel, fees, exact `Decimal` equity, and negative mutation
swapping TP/SL!

Hypotheses:
  - H1 [new, ENGINE] (48 cases): runtime in ("python", "rust"),
    contract in (ChronologicalOHLCV1, CloseIngressOHLCV1),
    side in (OrderSide.BUY, OrderSide.SELL), path in ("OHLC", "OLHC"),
    open_level in (98, 99, 100) with H=px(107), L=px(96), C=px(102).
  - H2 [regression, ENGINE] (4 cases): `test_limit_bracket_tick_walk.py`
    reference range `(106, 97, 101)` at `open_level=100` (python/rust, BUY/SELL, OHLC).
  - H3 [new, GUARD] (4 cases): at `open_level=100, path="OHLC"`, `H=107` passes
    `TP=105` BEFORE `entry` fills at `L=99` — `TP` MUST NOT fill on the pre-entry
    leg (`oco_canceled == [tp.order_id]` and `sl` fills after entry!).

Seed: 20261411.
Route: QuantBTEndpoint.event_driven_chronological (V4/V5, python/rust).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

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

SEED = 20261411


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


def _run_case(runtime: str, contract, side: OrderSide, path: str, open_level: int, hi_lvl: int = 107, lo_lvl: int = 96, cl_lvl: int = 102):
    sign = int(side.sign)

    def px(lvl: int) -> int:
        return 100 + sign * (lvl - 100)

    open_px = px(open_level)
    high_px, low_px = sorted((px(hi_lvl), px(lo_lvl)), reverse=True)
    close_px = px(cl_lvl)
    entry_limit, tp_px, sl_px = px(99), px(105), px(98)

    frame = _frame(side, OrderType.LIMIT)
    frame.iloc[2, :4] = [open_px, high_px, low_px, close_px]
    frame.iloc[3, :4] = close_px
    placed = INDEX[1] if contract is CloseIngressOHLCV1 else INDEX[2]
    spec = replace(
        _spec(side, OrderType.LIMIT, timestamp=placed),
        entry_price=entry_limit, take_profit_price=tp_px, stop_loss_price=sl_px,
    )
    entry, tp, sl = _commands(spec)
    res = QuantBTEndpoint.event_driven_chronological(
        chronology=contract(OPENING, path), input_mode="orders", backend=runtime,
        initial_capital=1000.0, leverage=10.0, fee_rate=FEE, use_funding=False,
    ).simulate(data={SYMBOL: frame}, order_commands=(entry, sl, tp))

    def hit_entry(t: int) -> bool:
        return t <= entry_limit if sign == 1 else t >= entry_limit

    def hit_tp(t: int) -> bool:
        return t >= tp_px if sign == 1 else t <= tp_px

    def hit_sl(t: int) -> bool:
        return t <= sl_px if sign == 1 else t >= sl_px

    route = dict(O=open_px, H=high_px, L=low_px, C=close_px)
    exp_fills = []
    if hit_entry(open_px):
        exp_fills.append([entry.order_id, float(open_px), 1.0])
        if hit_tp(open_px):
            exp_fills.append([tp.order_id, float(open_px), 1.0])
        elif hit_sl(open_px):
            exp_fills.append([sl.order_id, float(open_px), 1.0])
    for s, e in zip(path, path[1:]):
        a, b = route[s], route[e]
        step = 1 if a < b else -1
        for tick in range(a + step, b + step, step):
            if not exp_fills and hit_entry(tick):
                exp_fills.append([entry.order_id, float(tick), 1.0])
            elif len(exp_fills) == 1:
                if hit_tp(tick):
                    exp_fills.append([tp.order_id, float(tick), 1.0])
                elif hit_sl(tick):
                    exp_fills.append([sl.order_id, float(tick), 1.0])

    exp_exit_id = exp_fills[1][0] if len(exp_fills) == 2 else None
    exp_oco = sorted([sl.order_id if exp_exit_id == tp.order_id else tp.order_id]) if exp_exit_id else []
    exp_pos = float(sign if len(exp_fills) == 1 else 0)
    exp_pnl = Decimal(sign) * (Decimal(str(exp_fills[1][1] if len(exp_fills) == 2 else close_px)) - Decimal(str(exp_fills[0][1])))
    exp_fees = Decimal(str(FEE)) * sum(Decimal(str(f[1])) for f in exp_fills)
    exp_eq = Decimal(1000) + exp_pnl - exp_fees

    life = res.metadata["chronology_lifecycle_v1"]
    got_cancels = sorted(str(x) for x in life.query("event_name == 'cancel'")["order_id"].tolist())
    got_fees = float(res.fees.sum())
    got_eq = float(res.equity.iloc[-1])
    assert abs(got_fees - float(exp_fees)) < 1e-12, (got_fees, exp_fees)
    assert abs(got_eq - float(exp_eq)) < 1e-12, (got_eq, exp_eq)
    got = {
        "fills": [[str(f.order_id), float(f.price), float(f.qty)] for f in res.fills],
        "oco_canceled": got_cancels,
        "terminal_pos": float(res.positions.iloc[-1, 0]),
        "fees_exact": f"{got_fees:.9f}",
        "equity_exact": f"{got_eq:.9f}",
    }
    exp = {
        "fills": exp_fills,
        "oco_canceled": exp_oco,
        "terminal_pos": exp_pos,
        "fees_exact": f"{float(exp_fees):.9f}",
        "equity_exact": f"{float(exp_eq):.9f}",
    }
    return got, exp, tp.order_id, sl.order_id


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize("contract", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("side", [OrderSide.BUY, OrderSide.SELL])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("open_level", [98, 99, 100])
def test_ag411_h1_open_98_99_100_new_range_107_96_102(
    request, runtime: str, contract, side: OrderSide, path: str, open_level: int
):
    got, exp, tp_id, sl_id = _run_case(runtime, contract, side, path, open_level)
    assert _first_diff(got, exp) is None

    # Negative mutation: swap TP and SL owner IDs!
    bad = deepcopy(got)
    if len(bad["fills"]) == 2:
        bad["fills"][1][0] = sl_id if bad["fills"][1][0] == tp_id else tp_id
    else:
        bad["terminal_pos"] += 1.0
    assert _first_diff(bad, exp) == "fills"

    _record(
        {
            "round": "AG411",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"runtime": runtime, "contract": contract.__name__, "side": side.name, "path": path, "open_level": open_level},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize("side", [OrderSide.BUY, OrderSide.SELL])
def test_ag411_h2_reg_reference_range_106_97_101(request, runtime: str, side: OrderSide):
    got, exp, *_ = _run_case(runtime, ChronologicalOHLCV1, side, "OHLC", 100, 106, 97, 101)
    assert _first_diff(got, exp) is None
    _record(
        {
            "round": "AG411",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"runtime": runtime, "side": side.name},
        }
    )


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize("side", [OrderSide.BUY, OrderSide.SELL])
def test_ag411_h3_pre_entry_tp_cross_cannot_activate_child(request, runtime: str, side: OrderSide):
    path = "OHLC" if side is OrderSide.BUY else "OLHC"
    got, exp, tp_id, sl_id = _run_case(runtime, ChronologicalOHLCV1, side, path, 100)
    assert _first_diff(got, exp) is None
    assert got["fills"][1][0] == sl_id
    assert got["oco_canceled"] == [tp_id]
    _record(
        {
            "round": "AG411",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"runtime": runtime, "side": side.name, "path": path},
            "expected": "pre_entry_tp_ignored_sl_executes",
        }
    )
