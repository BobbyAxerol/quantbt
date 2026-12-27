"""Simultaneous cash flows use a single economic cutoff, independent of columns."""

from decimal import Decimal as D
from itertools import permutations
import math

import pytest

from quantbt import QuantBTEndpoint
from .test_chronological_decimal_matching import RUNTIMES
from .test_chronological_input_funding_replacement import IDX, OPENINGS, frame, place

RATES = dict(A=0.009, B=7 / 1024, C=-0.009)
SYMBOLS = ["".join(order) for order in permutations("ABC")]


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("symbols", SYMBOLS)
@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_funding_net_before_maintenance(runtime, symbols, offset):
    backend, clock = runtime
    threshold = 31 / 1024
    cash = threshold + offset * math.ulp(threshold)
    market = QuantBTEndpoint.event_driven_chronological(
        chronology=clock(OPENINGS, "OHLC"),
        input_mode="orders",
        backend=backend,
        profile="audit",
        initial_capital=cash,
        leverage=128.0,
        maintenance_ratio=1 / 128,
        fee_rate=0.0,
        slippage_bps=0.0,
        use_funding=True,
        qty_step=1.0,
    )
    data = {
        s: frame([1.0] * 5).assign(
            funding_rate=RATES[s], funding_event_mask=IDX == IDX[2]
        )
        for s in symbols
    }
    orders = tuple(place(1, "e" + s, symbol=s) for s in "ABC")
    result = market.simulate(data=data, symbols=list(symbols), order_commands=orders)
    bill = sum(D(str(v)) for v in RATES.values())
    net = D(cash) - bill
    assert result.equity.iloc[1] == cash
    assert result.equity.iloc[2] == (float(net) if net > D(3) / 128 else 0.0)
    assert result.funding.iloc[2] == float(bill)


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("symbols", SYMBOLS)
@pytest.mark.parametrize("payment", [0.0, 1 / 128])
def test_margin_same_basket_before_and_after_payment(runtime, symbols, payment):
    backend, clock = runtime
    prices = dict(A=1.0, B=0.1, C=0.1)
    mm = sum(D(str(price)) for price in prices.values()) / 16
    cash = math.nextafter(float(mm), math.inf) + payment
    market = QuantBTEndpoint.event_driven_chronological(
        chronology=clock(OPENINGS, "OHLC"),
        input_mode="orders",
        backend=backend,
        profile="audit",
        initial_capital=cash,
        leverage=32.0,
        maintenance_ratio=1 / 16,
        fee_rate=0.0,
        slippage_bps=0.0,
        use_funding=True,
        qty_step=1.0,
    )
    data = {
        s: frame([prices[s]] * 5).assign(
            funding_rate=payment if s == "A" else 0.0, funding_event_mask=IDX == IDX[2]
        )
        for s in symbols
    }
    result = market.simulate(
        data=data,
        symbols=list(symbols),
        order_commands=tuple(place(1, "e" + s, symbol=s) for s in symbols),
    )
    assert result.equity.tolist() == [cash] * 2 + [cash - payment] * 3
    assert len(result.fills) == 3


@pytest.mark.parametrize(
    "clock", [clock for backend, clock in RUNTIMES if backend == "rust"]
)
@pytest.mark.parametrize("order", SYMBOLS)
def test_cold_cut_each_bar_across_net_funding(clock, order):
    from hashlib import sha256
    import numpy as np
    from quantbt.backends._native_event_rust import (
        RustReactiveSessionAdapter as Session,
    )
    from quantbt.core.bar_input_stream import BarInputPolicyV1
    from quantbt.core.constraints import QuantityConstraints
    from quantbt.core.preprocessor import PreparedMarketArrays

    symbols = tuple(order)
    px = np.ones((len(IDX), 3))
    rates = np.zeros_like(px)
    rates[2] = [RATES[s] for s in symbols]
    market = PreparedMarketArrays(
        IDX, symbols, px, px, px, rates, rates[:, 0] != 0, "tie-cut-" + order
    )
    cash = math.nextafter(31 / 1024, math.inf)
    args = dict(
        idx=IDX,
        symbols=symbols,
        market_arrays=market,
        opens_arr=px,
        volumes_arr=10 * px,
        constraints=QuantityConstraints(symbols, np.ones(3), np.zeros(3), np.zeros(3)),
        contract_sizes=np.ones(3),
        leverages=128 * np.ones(3),
        fee_rates=np.zeros(3),
        initial_capital=cash,
        maintenance_ratio=1 / 128,
        slippage=0.0,
        use_funding=True,
        chronology=clock(OPENINGS, "OHLC"),
        retain_terminal_orders=True,
        bar_input_policy=BarInputPolicyV1(16, 64),
    )
    session = Session(**args)
    try:
        for i in range(len(IDX)):
            if i == 1:
                session.schedule(
                    i, tuple(place(1, "entry" + s, symbol=s) for s in "ABC")
                )
            session.process_bar(i)
            if i < len(IDX) - 1:
                caller = f"{order}/{i}".encode()
                packet = session.checkpoint_bar_inputs(
                    caller_schema="ties.bar", caller_state=caller
                )
                session.close()
                session, returned = Session.restore_bar_inputs_checkpoint(
                    packet,
                    expected_sha256=sha256(packet).digest(),
                    caller_schema="ties.bar",
                    **args,
                )
                assert returned == caller
            assert session.equity_path[i] == (cash if i < 2 else cash - 7 / 1024)
            assert session.pos_path[i].tolist() == [float(i > 0)] * 3
        session.finalize_bar_inputs()
        assert len(session.fills) == 3
    finally:
        session.close()


@pytest.mark.parametrize("order", SYMBOLS)
def test_crossing_and_mark_agree_at_the_same_boundary(order):
    from quantbt.core.event_chronology import mark_boundary, risk_crossing_fraction

    prices = [1.0 if s == "A" else 0.1 for s in order]
    lots = [1.0] * 3
    mmr = [1 / 16] * 3
    start = math.nextafter(0.075, math.inf)
    marked = mark_boundary(start, lots, prices, prices, prices, lots, [32.0] * 3, mmr)
    assert marked.gross_notional == 1.2
    assert marked.maintenance_margin == 0.075 and marked.initial_margin == 0.0375
    assert (
        risk_crossing_fraction(start, lots, prices, prices, prices, prices, lots, mmr)
        is None
    )
    assert (
        risk_crossing_fraction(0.075, lots, prices, prices, prices, prices, lots, mmr)
        == 0.0
    )
