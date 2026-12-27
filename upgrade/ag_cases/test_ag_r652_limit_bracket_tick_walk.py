"""AG652 independent audit: Limit bracket integer tick-walk mirroring BUY/SELL
through identical ticks, inserting an entry-revisit before the second extreme,
separating flat-time TP crossing from active-position exit, checking the very
first tick after fill, gap OCO priority, and two-leg fees.

Source fixture: `test_limit_bracket_tick_walk.py`.
Prior rounds: none in r300..r651.

Hypotheses:
  - H1a [new, ENGINE] (32 cases): `runtime in ("python", "rust")` x
    `contract in (ChronologicalOHLCV1, CloseIngressOHLCV1)` x
    `side in (BUY, SELL)` x `path in ("OHLC", "OLHC")` x
    `scenario in ("flat_tp_cross_revisit", "first_tick_sl")`.
    Exact integer tick-walk + `Fraction` oracle for fills, position, fees, equity.
  - H1b [new, ENGINE] (8 cases): `runtime in ("python", "rust")` x
    `side in (BUY, SELL)` x `gap in (False, True)` checking mirrored gap OCO
    priority (both tape orders) and `MODELED_SAME_POINT_PRIORITY` disclosure.
  - H1c [new, ENGINE] (2 cases): Future-only invariance (`runtime in ("python", "rust")`):
    alter bar 3 close from `101` to `130` (prove frames differ), verify bar-2 fills
    and fees are identical.
  - H2 [regression, ENGINE] (2 cases): Upstream `(high=105, low=99, close=101)`
    on `python` and `rust` (`ChronologicalOHLCV1`, `BUY`, `OHLC`).
  - H3 [new, GUARD] (2 cases): Dual `got`/`exp` oracle check moving TP `105->104`
    + `_first_diff` negative mutation check.

Seed: 20261652.
Route: QuantBTEndpoint.event_driven_chronological (input_mode="orders").
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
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

SEED = 20261652
FEE_FRAC = Fraction(str(FEE))


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return path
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
    rec = {**rec, "test_id": os.environ.get("PYTEST_CURRENT_TEST", "").split(" (", 1)[0] or rec["test_id"]}
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG652",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _tick_walk_oracle(path: str, o: int, h: int, l: int, c: int, entry_id: str, tp_id: str, sl_id: str,
                      entry_px: int, tp_px: int, sl_px: int, sign: int):
    route = {"O": o, "H": h, "L": l, "C": c}
    expected = []
    for start, end in zip(path, path[1:]):
        a, b = route[start], route[end]
        if a == b:
            continue
        step = 1 if a < b else -1
        for tick in range(a + step, b + step, step):
            if not expected and tick == entry_px:
                expected.append((entry_id, tick))
            elif len(expected) == 1 and tick in (tp_px, sl_px):
                expected.append((tp_id if tick == tp_px else sl_id, tick))
    pnl = Fraction(0) if not expected else Fraction(sign) * (
        Fraction(expected[1][1] if len(expected) == 2 else c) - Fraction(entry_px)
    )
    fees = FEE_FRAC * sum(Fraction(px) for _, px in expected)
    pos = sign if len(expected) == 1 else 0
    return expected, pos, fees, Fraction(1000) + pnl - fees


@pytest.mark.parametrize("runtime", ("python", "rust"))
@pytest.mark.parametrize("contract", (ChronologicalOHLCV1, CloseIngressOHLCV1), ids=("V4", "V5"))
@pytest.mark.parametrize("side", (OrderSide.BUY, OrderSide.SELL), ids=("BUY", "SELL"))
@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
@pytest.mark.parametrize("scenario", ("flat_tp_cross_revisit", "first_tick_sl"))
def test_ag652_h1a_mirrored_flat_tp_and_first_tick_sl(runtime, contract, side, path, scenario):
    sign = int(side.sign)

    def px(level: int) -> int:
        return 100 + sign * (level - 100)

    if scenario == "flat_tp_cross_revisit":
        high, low, close = 106, 99, 101
    else:
        high, low, close = 106, 98, 102

    frame = _frame(side, OrderType.LIMIT)
    h, l = sorted((px(high), px(low)), reverse=True)
    frame.iloc[2, :4] = [100, h, l, px(close)]
    frame.iloc[3, :4] = px(close)

    placed = INDEX[1] if contract is CloseIngressOHLCV1 else INDEX[2]
    spec = replace(
        _spec(side, OrderType.LIMIT, timestamp=placed),
        entry_price=float(px(99)),
        take_profit_price=float(px(105)),
        stop_loss_price=float(px(98)),
    )
    entry, tp, sl = _commands(spec)
    endpoint = QuantBTEndpoint.event_driven_chronological(
        chronology=contract(OPENING, path),
        input_mode="orders",
        backend=runtime,
        initial_capital=1000.0,
        leverage=10.0,
        fee_rate=FEE,
        use_funding=False,
    )
    result = endpoint.simulate(data={SYMBOL: frame}, order_commands=(entry, sl, tp))

    exp_fills, exp_pos, exp_fees, exp_eq = _tick_walk_oracle(
        path, 100, h, l, px(close), entry.order_id, tp.order_id, sl.order_id,
        px(99), px(105), px(98), sign,
    )
    got = {
        "fills": [[f.order_id, float(f.price)] for f in result.fills],
        "pos": int(result.positions.iloc[-1, 0]),
        "fees_ok": abs(float(result.fees.sum()) - float(exp_fees)) <= 1e-12,
        "eq_ok": abs(float(result.equity.iloc[-1]) - float(exp_eq)) <= 1e-10,
    }
    exp = {
        "fills": [[oid, float(p)] for oid, p in exp_fills],
        "pos": int(exp_pos),
        "fees_ok": True,
        "eq_ok": True,
    }
    if scenario == "flat_tp_cross_revisit":
        tp_crossed_flat = (path == "OHLC") == (side is OrderSide.BUY)
        if tp_crossed_flat:
            assert len(exp_fills) == 1
        else:
            assert exp_fills[1][0] == tp.order_id
    else:
        assert exp_fills[1][0] == sl.order_id
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": f"H1a/{runtime}/{contract.__name__}/{side.name}/{path}/{scenario}",
        "hypothesis": "H1a",
        "fills": got["fills"],
        "pos": got["pos"],
    })


@pytest.mark.parametrize("runtime", ("python", "rust"))
@pytest.mark.parametrize("side", (OrderSide.BUY, OrderSide.SELL), ids=("BUY", "SELL"))
@pytest.mark.parametrize("gap", (False, True))
def test_ag652_h1b_mirrored_gap_oco_priority(runtime, side, gap):
    sign = int(side.sign)

    def px(level: int) -> int:
        return 100 + sign * (level - 100)

    open_px = px(92 if gap else 100)
    h, l = sorted((px(100), px(91)), reverse=True)
    close_px = px(93)
    frame = _frame(side, OrderType.MARKET)
    frame.iloc[2, :4] = [open_px, h, l, close_px]
    frame.iloc[3, :4] = close_px

    orders = tuple(
        OrderCommand(
            timestamp=INDEX[1], order_id=name, symbol=SYMBOL, side=side,
            order_type=OrderType.LIMIT, price=float(px(level)), qty=qty, oco_group_id="entries",
        )
        for name, level, qty in (("deep", 95, 2.0), ("near", 98, 1.0))
    )
    for tape in (orders, orders[::-1]):
        result = QuantBTEndpoint.event_driven_chronological(
            chronology=ChronologicalOHLCV1(OPENING, "OHLC"),
            input_mode="orders",
            backend=runtime,
            initial_capital=1000.0,
            leverage=10.0,
            fee_rate=FEE,
            use_funding=False,
        ).simulate(data={SYMBOL: frame}, order_commands=tape)
        (winner,) = result.fills
        exp_ord = tape[0] if gap else orders[1]
        exp_px = px(92) if gap else px(98)
        exp_eq = Fraction(1000) + Fraction(int(exp_ord.qty)) * (
            Fraction(sign) * (Fraction(close_px) - Fraction(exp_px)) - FEE_FRAC * Fraction(exp_px)
        )
        notice = result.metadata["ohlcv_execution_assumptions_v1"]
        got = {
            "order_id": winner.order_id,
            "qty": float(winner.qty),
            "price": float(winner.price),
            "priority": notice["open_gap_priority"],
            "observed": bool(notice["observed_intrabar_order"]),
            "eq_ok": abs(float(result.equity.iloc[-1]) - float(exp_eq)) <= 1e-10,
        }
        exp = {
            "order_id": exp_ord.order_id,
            "qty": float(exp_ord.qty),
            "price": float(exp_px),
            "priority": "MODELED_SAME_POINT_PRIORITY",
            "observed": False,
            "eq_ok": True,
        }
        assert _first_diff(got, exp) is None
    _emit({
        "test_id": f"H1b/{runtime}/{side.name}/gap={gap}",
        "hypothesis": "H1b",
    })


@pytest.mark.parametrize("runtime", ("python", "rust"))
def test_ag652_h1c_future_only_invariance(runtime):
    fa = _frame(OrderSide.BUY, OrderType.LIMIT)
    fa.iloc[2, :4] = [100, 106, 99, 101]
    fa.iloc[3, :4] = 101
    fb = fa.copy()
    fb.iloc[3, :4] = 130
    assert not fa.equals(fb)

    spec = replace(_spec(OrderSide.BUY, OrderType.LIMIT, timestamp=INDEX[2]),
                   entry_price=99.0, take_profit_price=105.0, stop_loss_price=98.0)
    entry, tp, sl = _commands(spec)
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(OPENING, "OHLC"),
        input_mode="orders", backend=runtime, initial_capital=1000.0,
        leverage=10.0, fee_rate=FEE, use_funding=False,
    )
    ra = ep.simulate(data={SYMBOL: fa}, order_commands=(entry, sl, tp))
    rb = ep.simulate(data={SYMBOL: fb}, order_commands=(entry, sl, tp))
    assert [(f.order_id, float(f.price)) for f in ra.fills if f.timestamp <= INDEX[2]] == [
        (f.order_id, float(f.price)) for f in rb.fills if f.timestamp <= INDEX[2]
    ]
    assert float(ra.fees.iloc[2]) == float(rb.fees.iloc[2])
    assert float(ra.equity.iloc[2]) == float(rb.equity.iloc[2])
    assert float(ra.equity.iloc[3]) != float(rb.equity.iloc[3])
    _emit({"test_id": f"H1c/{runtime}/future_invariance", "hypothesis": "H1c"})


@pytest.mark.parametrize("runtime", ("python", "rust"))
def test_ag652_h2_upstream_regression_105_99_101(runtime):
    frame = _frame(OrderSide.BUY, OrderType.LIMIT)
    frame.iloc[2, :4] = [100, 105, 99, 101]
    frame.iloc[3, :4] = 101
    spec = replace(_spec(OrderSide.BUY, OrderType.LIMIT, timestamp=INDEX[2]),
                   entry_price=99.0, take_profit_price=105.0, stop_loss_price=98.0)
    entry, tp, sl = _commands(spec)
    res = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(OPENING, "OHLC"),
        input_mode="orders", backend=runtime, initial_capital=1000.0,
        leverage=10.0, fee_rate=FEE, use_funding=False,
    ).simulate(data={SYMBOL: frame}, order_commands=(entry, sl, tp))
    exp_fills, exp_pos, exp_fees, exp_eq = _tick_walk_oracle(
        "OHLC", 100, 105, 99, 101, entry.order_id, tp.order_id, sl.order_id, 99, 105, 98, 1
    )
    assert [(f.order_id, int(f.price)) for f in res.fills] == exp_fills
    assert int(res.positions.iloc[-1, 0]) == exp_pos
    assert abs(float(res.fees.sum()) - float(exp_fees)) <= 1e-12
    assert abs(float(res.equity.iloc[-1]) - float(exp_eq)) <= 1e-10
    _emit({"test_id": f"H2/{runtime}/105_99_101", "hypothesis": "H2"})


@pytest.mark.parametrize("case", ("dual_tp_104", "mutation_guard"))
def test_ag652_h3_dual_oracle_and_negative_mutation(case):
    if case == "dual_tp_104":
        frame = _frame(OrderSide.BUY, OrderType.LIMIT)
        frame.iloc[2, :4] = [100, 104, 99, 101]
        frame.iloc[3, :4] = 101
        spec = replace(_spec(OrderSide.BUY, OrderType.LIMIT, timestamp=INDEX[2]),
                       entry_price=99.0, take_profit_price=104.0, stop_loss_price=98.0)
        entry, tp, sl = _commands(spec)
        res = QuantBTEndpoint.event_driven_chronological(
            chronology=ChronologicalOHLCV1(OPENING, "OLHC"),
            input_mode="orders", backend="rust", initial_capital=1000.0,
            leverage=10.0, fee_rate=FEE, use_funding=False,
        ).simulate(data={SYMBOL: frame}, order_commands=(entry, sl, tp))
        exp_fills, exp_pos, exp_fees, exp_eq = _tick_walk_oracle(
            "OLHC", 100, 104, 99, 101, entry.order_id, tp.order_id, sl.order_id, 99, 104, 98, 1
        )
        assert [(f.order_id, int(f.price)) for f in res.fills] == exp_fills
        assert exp_pos == 0 and abs(float(res.equity.iloc[-1]) - float(exp_eq)) <= 1e-10
    else:
        exp = {"pos": 0, "fills": [["e", 99.0], ["tp", 105.0]], "fee_ok": True}
        mut = deepcopy(exp)
        mut["pos"] = 1
        assert _first_diff(mut, exp) == "root.pos"
    _emit({"test_id": f"H3/{case}", "hypothesis": "H3"})
