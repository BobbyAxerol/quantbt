"""Exact integer lot economics at f64 decision boundaries, including one ULP of surplus."""

from decimal import Decimal
from math import inf, nextafter, ulp

import pandas as pd
import pytest

from quantbt import IntrabarIntentTape, QuantBTEndpoint
from tests.q12116.test_intrabar_literal_dual_touch import SYMBOL

INDEX = pd.date_range("2026-01-01T06:00Z", periods=4, freq="h").as_unit("ns")
BACKENDS = ("reference", "rust", "numba")
SCALES = (1, 1024, 1048576)


def run(
    runtime,
    side,
    price,
    qty,
    cash,
    *,
    fee=0.0,
    fund=0.0,
    maintenance=0.0,
    step=0.1,
    tick=1.0,
    mark=None,
    gap=False,
    prepared=False,
    minimum=0.0,
    flatten=False,
):
    frame = pd.DataFrame(
        dict(open=price, high=price, low=price, close=price, volume=1e9), index=INDEX
    )
    if mark is not None:
        frame.iloc[2:, :4] = mark
        if not gap:
            frame.loc[INDEX[2], ["open", "high" if side > 0 else "low"]] = price
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[side, 0, 0, 0], entry_size=[qty, 0.0, 0.0, 0.0]
    )
    opt = dict(use_funding=bool(fund))
    if fund:
        opt.update(funding_rate=pd.Series([0.0, 0.0, fund, 0.0], index=INDEX))
    ep = QuantBTEndpoint.intrabar_bracket_chronological(
        path="OHLC",
        backend=runtime,
        tick_size=tick,
        qty_step=step,
        initial_capital=cash,
        leverage=32.0,
        maintenance_ratio=maintenance,
        fee_rate=fee,
        slippage_bps=0.0,
        min_notional=minimum,
        close_on_last_bar=flatten,
        **opt,
    )
    inputs = dict(data=frame, symbols=[SYMBOL])
    return (
        ep.prepare_intrabar(**inputs).run(intent)
        if prepared
        else ep.simulate(**inputs, intent=intent)
    )


def neighbors(amount):
    return (nextafter(amount, -inf), amount, nextafter(amount, inf))


@pytest.mark.parametrize("runtime", BACKENDS)
@pytest.mark.parametrize("side", (-1, 1))
@pytest.mark.parametrize("scale", SCALES)
def test_entry_fee_and_initial_margin_share_lot_notional(runtime, side, scale):
    # A power-of-two fee makes every oracle operation exact in binary64.
    px = 100.0 * scale
    charge = float(3 * Decimal("0.1") * Decimal(px) / 32)
    for i, cash in enumerate(neighbors(2 * charge)):
        out = run(
            runtime,
            side,
            px,
            0.3,
            cash,
            fee=1 / 32,
            prepared=i == 2 and runtime != "reference",
        )
        assert len(out.fills) == int(i > 0)
        paid = charge if i else 0.0
        assert out.fees.sum() == paid
        assert out.equity.iloc[-1] == cash - paid
        if i:
            assert out.fills[0].fee == charge
    flat = run(runtime, side, px, 0.3, 4 * charge, fee=1 / 32, flatten=True)
    assert [r.fee for r in flat.fills] == [charge, charge]
    assert flat.equity.iloc[-1] == 2 * charge


@pytest.mark.parametrize("runtime", BACKENDS)
@pytest.mark.parametrize("side", (-1, 1))
@pytest.mark.parametrize("scale", SCALES)
def test_post_funding_maintenance_keeps_one_ulp_of_capital(runtime, side, scale):
    px = 10.0 * scale
    notional = 3 * scale
    bill = notional / 32
    mm = notional / 128
    for cash in reversed(neighbors(bill + mm)):
        out = run(runtime, side, px, 0.3, cash, fund=side / 32, maintenance=1 / 128)
        survives = cash > bill + mm
        assert len(out.fills) == (1 if survives else 2)
        assert out.funding.tolist() == [0.0, 0.0, bill, 0.0]
        assert out.equity.iloc[-1] == (cash - bill if survives else 0.0)
        assert bool(out.positions.iloc[-1, 0]) == survives
    credit = run(
        runtime, side, px, 0.3, bill + mm, fund=-side / 32, maintenance=1 / 128
    )
    assert credit.funding.sum() == -bill
    assert credit.equity.iloc[-1] == 2 * bill + mm


@pytest.mark.parametrize("runtime", BACKENDS)
@pytest.mark.parametrize("side", (-1, 1))
@pytest.mark.parametrize("scale", SCALES)
@pytest.mark.parametrize("gap", (False, True))
def test_mark_loss_one_ulp_above_maintenance(runtime, side, scale, gap):
    mark = (100.0 - side * 10) * scale
    loss = 3 * scale
    mm = (30 - side * 3) * scale / 64
    for cash in reversed(neighbors(loss + mm)):
        out = run(
            runtime,
            side,
            100.0 * scale,
            0.3,
            cash,
            maintenance=1 / 64,
            mark=mark,
            gap=gap,
        )
        survives = cash > loss + mm
        assert len(out.fills) == (1 if survives else 2)
        assert out.equity.iloc[-1] == (cash - loss if survives else 0.0)


@pytest.mark.parametrize("runtime", BACKENDS)
@pytest.mark.parametrize("side", (-1, 1))
@pytest.mark.parametrize("tick", (1 / 1024, 1.0, 1024.0))
def test_adverse_tick_only_snaps_inside_two_ulps(runtime, side, tick):
    level = 100 * tick
    for distance in (0, 1, 2, 3, 32):
        price = level + side * distance * ulp(level)
        out = run(runtime, side, price, 1.0, 2 * level, tick=tick)
        (fill,) = out.fills
        expected = level if distance <= 2 else level + side * tick
        assert fill.price == expected
        assert out.equity.iloc[-1] == 2 * level + side * (price - expected)


@pytest.mark.parametrize("runtime", BACKENDS)
@pytest.mark.parametrize("step", (1 / 1024, 1.0, 1024.0))
@pytest.mark.parametrize("side", (-1, 1))
def test_lot_noise_budget_and_strict_minimum(runtime, step, side):
    amount = 7 * step
    notional = amount * 100
    for delta in (-9, -8, 0, 8):
        qty = amount + delta * ulp(amount)
        for minimum in neighbors(notional):
            out = run(runtime, side, 100.0, qty, notional, step=step, minimum=minimum)
            assert [f.qty for f in out.fills] == (
                [amount] if delta >= -8 and minimum <= notional else []
            )
