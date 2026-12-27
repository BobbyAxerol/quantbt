"""Cold cuts after a non-representable adjustment, across both bar clocks."""

from decimal import Decimal as D
from hashlib import sha256
from random import Random

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    OrderCommand,
    OrderSide,
    OrderType,
)
from quantbt.backends._native_event_rust import RustReactiveSessionAdapter as Session
from quantbt.core.bar_input_stream import BarInputPolicyV1
from quantbt.core.constraints import QuantityConstraints
from quantbt.core.preprocessor import PreparedMarketArrays


@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("seed", [75, 96])
def test_cold_resume_preserves_unrounded_nav(clock, seed):
    rng = Random(seed)
    n = 65
    idx = pd.date_range("2026-03-01", periods=n, freq="h", tz="UTC").as_unit("ns")
    symbols = ("X",)
    px = np.ones((n, 1))
    rates = np.zeros((n, 1))
    rates[8::8, 0] = 1 / 16384
    market = PreparedMarketArrays(
        idx, symbols, px, px, px, rates, rates[:, 0] != 0, "residual-cut-v1"
    )
    capital = 2.0**40 + 1.0
    args = dict(
        idx=idx,
        symbols=symbols,
        market_arrays=market,
        opens_arr=px,
        volumes_arr=10 * px,
        constraints=QuantityConstraints(symbols, np.ones(1), np.zeros(1), np.zeros(1)),
        contract_sizes=np.ones(1),
        leverages=np.ones(1),
        fee_rates=np.array([1 / 16384]),
        initial_capital=capital,
        maintenance_ratio=0.005,
        slippage=0.0,
        use_funding=True,
        chronology=clock(tuple(map(int, idx.asi8 - 3600 * 10**9)), "OHLC"),
        retain_terminal_orders=True,
        bar_input_policy=BarInputPolicyV1(128, 256),
    )
    cuts = {1, *rng.sample(range(2, n - 1), 7)}
    owner = Session(**args)
    cash = D(capital)
    lot = 0
    nav = [capital]
    try:
        owner.process_bar(0)
        for i in range(1, n):
            if i % 8:
                delta = 1 if lot == 0 else -1 if lot == 2 or rng.randrange(2) else 1
                cmd = OrderCommand(
                    timestamp=idx[i],
                    order_id=f"cut{i}",
                    symbol="X",
                    side=OrderSide.BUY if delta > 0 else OrderSide.SELL,
                    order_type=OrderType.MARKET,
                    qty=1.0,
                )
                owner.schedule(i, (cmd,))
                lot += delta
                cash -= D(1) / 16384
            else:
                cash -= D(lot) / 16384
            owner.process_bar(i)
            nav.append(float(cash))
            if i in cuts:
                caller = str(i).encode()
                packet = owner.checkpoint_bar_inputs(
                    caller_schema="round15.v1", caller_state=caller
                )
                owner.close()
                owner, returned = Session.restore_bar_inputs_checkpoint(
                    packet,
                    expected_sha256=sha256(packet).digest(),
                    caller_schema="round15.v1",
                    **args,
                )
                assert returned == caller
            assert owner.equity_path[: i + 1].tolist() == nav
            assert owner.pos_path[i, 0] == lot
        owner.finalize_bar_inputs()
        assert len(owner.fills) == 56
    finally:
        owner.close()
