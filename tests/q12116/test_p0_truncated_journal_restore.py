"""D1: restore after the outcome journal is full. Adapted from tests/q12116/test_entry_cost_restore.py.

The first two rows omit the final close at limit 2. The full journal is a control.
Buy 2 @100, sell 1 @110, sell 1 @110. Expected: a checkpoint taken when flat restores, with the same account and
journal as the uninterrupted run. Control: a limit that is not exceeded.
"""

from hashlib import sha256

import numpy as np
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
from tests.q12116.test_long_ledger_decimal import market


@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("limit", [1, 2, 3, 16_384])
def test_restore_after_the_journal_overflows(clock, side, limit, monkeypatch):
    monkeypatch.setattr("quantbt.backends.native_event_outcomes.CAPTURE_LIMIT", limit)
    level, changes, orders, pnl = 100, (0, 0, 10, 10, 10), [2, -1, -1, 1], 20
    idx = market(len(changes)).index
    px = np.array([level + side * i for i in changes], dtype=float)[:, None]
    symbols = ("X",)
    inputs = PreparedMarketArrays(
        idx,
        symbols,
        px,
        px,
        px,
        np.zeros_like(px),
        np.zeros(len(changes), dtype=bool),
        "entry-cuts-v1",
    )
    args = dict(
        idx=idx,
        symbols=symbols,
        market_arrays=inputs,
        opens_arr=px,
        volumes_arr=10 * px,
        constraints=QuantityConstraints(symbols, np.ones(1), np.zeros(1), np.zeros(1)),
        contract_sizes=np.ones(1),
        leverages=np.ones(1),
        fee_rates=np.zeros(1),
        initial_capital=float(2**38),
        maintenance_ratio=0.005,
        slippage=0.0,
        use_funding=False,
        chronology=clock(tuple(map(int, idx.asi8 - 3600 * 10**9)), "OHLC"),
        retain_terminal_orders=True,
        capture_executed_outcomes=True,
        executed_outcome_currency="USDT",
        bar_input_policy=BarInputPolicyV1(128, 256),
    )

    def run(cold):
        session = Session(**args)
        try:
            session.process_bar(0)
            for i, q in enumerate(orders, 1):
                delta = q * side
                cmd = OrderCommand(
                    timestamp=idx[i],
                    order_id=f"c{i}",
                    symbol="X",
                    side=OrderSide.BUY if delta > 0 else OrderSide.SELL,
                    order_type=OrderType.MARKET,
                    qty=float(abs(delta)),
                    strategy_id="alpha",
                )
                session.schedule(i, (cmd,))
                session.process_bar(i)
                if cold and i < len(orders):
                    packet = session.checkpoint_bar_inputs(
                        caller_schema="flat.v1", caller_state=bytes([i])
                    )
                    session.close()
                    session, returned = Session.restore_bar_inputs_checkpoint(
                        packet,
                        expected_sha256=sha256(packet).digest(),
                        caller_schema="flat.v1",
                        **args,
                    )
                    assert returned == bytes([i])
            session.finalize_bar_inputs()
            inventory = session._core.owned_execution_snapshot_v1(True)
            assert inventory["total_net_pnl"] == inventory["account_pnl"] == pnl
            assert session.equity_path[-1] - 2**38 == pnl
            payload = session._core.executed_outcome_snapshot_v1()
            return inventory, payload
        finally:
            session.close()

    np.testing.assert_equal(run(True), run(False))
