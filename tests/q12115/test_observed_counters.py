"""Total native work is distinct from retained Python audit rows."""

import numpy as np
import pandas as pd
import pytest

from quantbt import OrderCommand, OrderSide, OrderType, QuantBTEndpoint


@pytest.mark.parametrize("level", ("minimal", "standard", "audit"))
def test_actual_fill_total_survives_retention_without_extra_replay(level):
    index = pd.date_range("2025-01-01", periods=8, freq="h", tz="UTC")
    data = pd.DataFrame(dict(open=100., high=101., low=99., close=100., volume=100.), index=index)

    class Strategy:
        def on_bar_close(self, context):
            if context.bar_index not in (0, 4):
                return ()
            return (OrderCommand(timestamp=context.timestamp, symbol="X", qty=1.,
                order_type=OrderType.MARKET, side=OrderSide.BUY if context.bar_index == 0 else OrderSide.SELL,
                reduce_only=context.bar_index == 4, order_id=f"order-{context.bar_index}"),)

    endpoint = QuantBTEndpoint.native_event_strategy(initial_capital=20_000., leverage=3.,
        fee_rate=.0004, use_funding=False, native_backend="rust", report_level=level,
        reactive_kernel_mode="single_pass", reactive_runtime="legacy_python_loop",
        audit_mode="native_trace", execution_contract="event_lifecycle_v2_next_bar_close")
    result = endpoint.simulate(data=data, symbols=["X"], strategy=Strategy())
    assert result.metadata["observed_total_fill_count"] == 2
    assert result.metadata["emitted_command_count"] == 2
    assert result.metadata["strategy_callback_count"] == len(index)
    assert result.metadata["reactive_static_replay_count"] == 0
    assert np.count_nonzero(result.fees) == 2
    assert result.equity.iloc[-1] == pytest.approx(19_999.92)
