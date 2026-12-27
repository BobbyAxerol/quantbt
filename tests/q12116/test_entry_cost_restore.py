"""Scale-in cost survives consecutive stream cuts before a reversal."""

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
from .test_long_ledger_decimal import market


@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("level", [100, 2**34])
@pytest.mark.parametrize("reverse", [True, False])
def test_cold_cost_survives_partial_then_reversal(clock, side, level, reverse):
    changes, orders, pnl = (
        ((0, 0, 1, 2, 3, 2), [1, 2, -1, -4, 2], 8)
        if reverse
        else ((0, 0, 1, 1, 0, 0, 0, 0, 0), [5, 1, -1, -1, -1, -1, -1, -1], 0)
    )
    idx = market(len(changes)).index
    px = np.array([level + i for i in changes], dtype=float)[:, None]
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
            assert inventory["total_net_pnl"] == inventory["account_pnl"] == pnl * side
            assert session.equity_path[-1] - 2**38 == pnl * side
            payload = session._core.executed_outcome_snapshot_v1()
            assert payload is not None
            return inventory, payload
        finally:
            session.close()

    np.testing.assert_equal(run(True), run(False))
