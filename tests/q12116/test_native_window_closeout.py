"""Exercise restored native closeout prices, capacity and source clocks."""

from dataclasses import replace
from hashlib import sha256

import numpy as np
import pandas as pd
import pytest

from quantbt import LiquidationCloseoutV1, LiquidationCloseoutV2
from quantbt.backends._native_event_rust import RustReactiveSessionAdapter
from quantbt.backends.native_event import NativeEventBackend, NativeEventConfig, _native_event_artifact_plan
from quantbt.core.bar_input_stream import BarInputPolicyV1
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.constraints import QuantityConstraints
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
from quantbt.core.orders import OrderCommand
from quantbt.core.preprocessor import PreparedMarketArrays
from quantbt.core.schema import AccountConfig, ExecutionConfig, OrderSide, OrderType
from quantbt.metrics.reporting.completed_outcomes import completed_outcome_metrics
from quantbt.preparation.models import PreparedMarket


def _window(capacity, bars):
    values = np.array(
        [[100, 310, 1, 110], [100, 320, 2, 100], [100, 100, 100, 100],
         [100, 100, 80, 80], [85, 85, 70, 75], [75, 80, 70, 75]], dtype=float)[:bars]
    prices = [np.ascontiguousarray(values[:, col, None]) for col in range(4)]
    stamps = np.arange(1, bars + 1, dtype=np.int64) * 60_000_000_000
    rates = np.array([.2, .3, 0., 0., .01, 0.])[:bars, None]
    symbols = ("X0",)
    market = PreparedMarket(stamps, symbols, *prices, np.zeros_like(rates), rates,
                            np.any(rates != 0, axis=1), "nonzero-closeout-test")
    liquidity = CandleFillCapacityV1(((9.,), (9.,), (0.,), (2.,), (1.,), (1.,))[:bars]) if capacity else None
    profile = ChronologicalOHLCV1(tuple(map(int, stamps - 60_000_000_000)), "OHLC", fill_capacity=liquidity)
    return market, profile


def _result(owner):
    backend = NativeEventBackend(NativeEventConfig(account=AccountConfig(initial_capital=30., leverage=10.),
        execution=ExecutionConfig(slippage_bps=0.), execution_contract=owner.chronology,
        native_backend="rust", report_level="audit", audit_sink="memory", use_funding=True))
    result = backend._reactive_session_result(
        session=owner, symbol_list=owner.symbols, market_arrays=owner.market_arrays,
        leverages=owner.leverages, report_level="audit", plan=_native_event_artifact_plan("audit"),
        replay_result=None, primary_commands=tuple(owner._chronology_projection.sources.values()),
        quantity_preflight=None, audit_sink="memory", audit_sink_path=None)
    return backend._attach_reactive_accounting_trace(result, contract_sizes=owner.contract_sizes)


@pytest.mark.parametrize("capacity,expected_net", [(False, -13.), (True, -42.35)])
def test_closeout_source_window_restores_exact_fills_and_audits_receipts(capacity, expected_net):
    initial, chronology = _window(capacity, 5)
    idx = pd.to_datetime(initial.timestamps_ns, utc=True)
    arrays = PreparedMarketArrays(idx, initial.symbols, initial.closes, initial.highs, initial.lows,
                                  initial.funding_rates, initial.funding_event_mask, initial.fingerprint)
    policy_type = LiquidationCloseoutV2 if capacity else LiquidationCloseoutV1
    args = dict(idx=idx, symbols=initial.symbols, market_arrays=arrays, opens_arr=initial.opens,
        volumes_arr=initial.volumes, constraints=QuantityConstraints(initial.symbols, np.ones(1), np.zeros(1), np.zeros(1)),
        contract_sizes=np.ones(1), leverages=np.array([10.]), fee_rates=np.zeros(1),
        initial_capital=30., maintenance_ratio=.1, slippage=0., use_funding=True, chronology=chronology,
        capture_executed_outcomes=True, executed_outcome_currency="USD", start_bar=2,
        liquidation_execution=policy_type(additional_fee_rate=.01), bar_input_policy=BarInputPolicyV1(16, 32))
    root = RustReactiveSessionAdapter(**args)
    try:
        root.process_bar(2)
        root.schedule(3, [OrderCommand(timestamp=idx[3], symbol="X0", side=OrderSide.BUY,
                                      order_type=OrderType.MARKET, qty=2, order_id="entry")])
        root.process_bar(3)
        root.process_bar(4)
        assert len(root.fills) == 2 and root.liquidated is (not capacity)
        assert completed_outcome_metrics(_result(root))["status"] == "unavailable"
        payload = b"recorded caller state"
        checkpoint = root.checkpoint_bar_inputs(caller_schema="test.window.closeout.v1", caller_state=payload)
    finally:
        root.close()

    restored, caller = RustReactiveSessionAdapter.restore_bar_inputs_checkpoint(
        checkpoint, expected_sha256=sha256(checkpoint).digest(), caller_schema="test.window.closeout.v1", **args)
    try:
        assert caller == payload and restored.bar_input_status().inherited_work.original_nonzero_fills == 2
        full, profile = _window(capacity, 6)
        restored.append_bar_inputs(full, profile, expected_generation=0)
        restored.process_bar(5)
        restored.finalize_bar_inputs()
        result = _result(restored)
        assert result.liquidated
        assert len(result.fills) == 2 + capacity
        assert restored.bar_input_status().physical_suffix_work.original_nonzero_fills == capacity
        assert [f.timestamp for f in result.fills] == (
            [restored.idx[3], restored.idx[4], restored.idx[5]] if capacity
            else [restored.idx[3], restored.idx[3]])
        report = completed_outcome_metrics(result)
        stats = {m["metric_id"].rsplit(".", 1)[-1]: m["value"] for m in report["metrics"]}
        assert (stats["closed_count"], stats["win_rate"], stats["net_pnl"]) == (1, 0, pytest.approx(expected_net))
        corrupted = replace(result, metadata={**result.metadata, "native_bar_input_stream_v1": {
            **result.metadata["native_bar_input_stream_v1"], "input_finalized": False}})
        assert completed_outcome_metrics(corrupted)["status"] == "unavailable"
    finally:
        restored.close()
