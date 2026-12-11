"""Real native V4/V5 durability for a queued cancel after a partial fill."""

from hashlib import sha256

import numpy as np
import pandas as pd
import pytest

from quantbt import ChronologicalOHLCV1, CloseIngressOHLCV1, OrderAction, OrderCommand, OrderSide, OrderType
from quantbt.backends._native_event_rust import RustReactiveSessionAdapter
from quantbt.core.bar_input_stream import BarInputPolicyV1
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.constraints import QuantityConstraints
from quantbt.core.preprocessor import PreparedMarketArrays
from quantbt.preparation.models import PreparedMarket


def _source(version, stop):
    ns = 60_000_000_000
    stamps = np.arange(1, stop + 1, dtype=np.int64) * ns
    prices = np.array([100., 95., 110., 105.])[:stop, None]
    rates = np.array([0., 0., .01, 0.])[:stop, None]
    market = PreparedMarket(stamps, ("X",), prices, prices, prices, prices, np.zeros_like(rates),
                            rates, np.any(rates != 0, axis=1), "package-b-queued-cancel")
    cls = ChronologicalOHLCV1 if version == 4 else CloseIngressOHLCV1
    profile = cls(tuple(map(int, stamps - ns)), "OHLC",
                  fill_capacity=CandleFillCapacityV1(((0.,), (1.,), (1.,), (1.,))[:stop]))
    return market, profile


@pytest.mark.parametrize("version", (4, 5))
def test_native_durable_restore_preserves_one_fill_one_funding_and_queued_cancel(version):
    market, chronology = _source(version, 3)
    idx = pd.to_datetime(market.timestamps_ns, utc=True)
    arrays = PreparedMarketArrays(idx, market.symbols, market.closes, market.highs, market.lows,
                                  market.funding_rates, market.funding_event_mask, market.fingerprint)
    args = dict(idx=idx, symbols=market.symbols, market_arrays=arrays, opens_arr=market.opens,
                volumes_arr=market.volumes, constraints=QuantityConstraints(market.symbols, np.ones(1),
                                                                           np.zeros(1), np.zeros(1)),
                contract_sizes=np.ones(1), leverages=np.array([10.]), fee_rates=np.array([.01]),
                initial_capital=1000., maintenance_ratio=.005, slippage=0., use_funding=True,
                chronology=chronology, retain_terminal_orders=True, bar_input_policy=BarInputPolicyV1(16, 32))
    root = RustReactiveSessionAdapter(**args)
    schema = "test.r3.b.pending-cancel.v1"
    caller = b"prefix after callback at bar 1"
    try:
        root.process_bar(0)
        root.schedule(1, (OrderCommand(timestamp=idx[1], symbol="X", side=OrderSide.BUY,
                                       order_type=OrderType.LIMIT, qty=2., price=100., order_id="entry"),))
        root.process_bar(1)
        root.schedule(2, (OrderCommand(timestamp=idx[2], action=OrderAction.CANCEL,
                                       order_id="cancel", target_order_id="entry"),))
        assert len(root.fills) == 1 and root.orders[0].working_qty == 1.
        checkpoint = root.checkpoint_bar_inputs(caller_schema=schema, caller_state=caller)
        restored, state = RustReactiveSessionAdapter.restore_bar_inputs_checkpoint(
            checkpoint, expected_sha256=sha256(checkpoint).digest(), caller_schema=schema, **args,
        )
        try:
            assert state == caller and restored.processed_bar == 1
            assert restored.bar_input_status().inherited_work.original_nonzero_fills == 1
            assert len(restored.scheduled[2]) == 1
            full, profile = _source(version, 4)
            for owner in (root, restored):
                owner.append_bar_inputs(full, profile, expected_generation=0)
                owner.process_bar(3)
                owner.finalize_bar_inputs()
                assert owner.pos_path[:, 0].tolist() == [0., 1., 1., 1.]
                assert owner.equity_path.tolist() == pytest.approx([1000., 999.05, 1012.95, 1007.95])
                assert owner.total_fee == pytest.approx(.95)
                assert owner.funding_path.tolist() == [0., 0., 1.1, 0.]
                assert [(fill.order_id, fill.qty, fill.price) for fill in owner.fills] == [("entry", 1., 95.)]
                assert owner.orders[0].working_qty == 0.
                assert owner.orders[0].cancelled_qty == 1.
            assert restored.bar_input_status().physical_suffix_work.original_nonzero_fills == 0
        finally:
            restored.close()
    finally:
        root.close()
