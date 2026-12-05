"""Independent R3-F08 amount and cost oracles on the public routes."""

import importlib.util

import numpy as np
import pandas as pd
import pytest

from quantbt import CommandWriter, ExecutionConfig, OrderAction, OrderCommand, OrderIntent, OrderSide, OrderType
from quantbt import QuantBTEndpoint
from quantbt.core.order_compiler import compile_order_commands, compile_order_intents


def market(prices):
    idx = pd.date_range("2025-01-01", periods=len(prices), freq="h", tz="UTC")
    return pd.DataFrame({"open": prices, "high": prices, "low": prices, "close": prices}, index=idx)


def order_fields(frame):
    return dict(timestamp=frame.index[1], symbol="X", side=OrderSide.BUY, order_type=OrderType.STOP_LIMIT,
                qty=1.0, price=100.0, trigger_price=100.0)


@pytest.mark.parametrize("invalid", [float("nan"), float("inf"), -float("inf"), 0.0, -1.0])
@pytest.mark.parametrize("field", ["qty", "price", "trigger_price"])
def test_order_records_reject_invalid_values(field, invalid):
    frame = market([100.0] * 4)
    fields = order_fields(frame) | {field: invalid}
    if field == "qty":
        fields.update(order_type=OrderType.MARKET, price=None, trigger_price=None)
    with pytest.raises(ValueError, match=rf"{field} .*finite"):
        OrderIntent(**fields)
    for action in (OrderAction.PLACE, OrderAction.REPLACE):
        with pytest.raises(ValueError, match=rf"{field} .*finite"):
            OrderCommand(**fields, action=action, target_order_id="prior")
    with pytest.raises(ValueError, match=rf"{field} .*finite"):
        OrderCommand(frame.index[1], action=OrderAction.AMEND, target_order_id="prior", **{field: invalid})


def test_order_compilers_and_legacy_endpoint_reject_restored_malformed_records():
    frame = market([100.0] * 4)
    fields = order_fields(frame) | dict(order_type=OrderType.MARKET, price=None, trigger_price=None)
    intent = OrderIntent(**fields)
    command = OrderCommand(**fields)
    object.__setattr__(intent, "qty", float("nan"))
    object.__setattr__(command, "qty", float("inf"))
    with pytest.raises(ValueError, match="qty .*finite"):
        compile_order_intents(frame.index, (intent,), {"X": 0})
    with pytest.raises(ValueError, match="qty .*finite"):
        compile_order_commands(frame.index, (command,), {"X": 0})

    endpoint = QuantBTEndpoint.orders(native_backend="python", initial_capital=1000.0, leverage=5.0,
                                       fee_rate=0.0, use_funding=False, qty_step=1.0)
    with pytest.raises(ValueError, match="qty .*finite"):
        endpoint.simulate(data=frame, symbols=("X",), orders=(intent,))
    assert endpoint.engine is None
    assert endpoint.result is None
    result = endpoint.simulate(data=frame, symbols=("X",), orders=(OrderIntent(**fields),))
    assert [(fill.signed_qty, fill.price, fill.fee) for fill in result.fills] == [(1.0, 100.0, 0.0)]
    np.testing.assert_array_equal(result.positions.iloc[:, 0], [0.0, 1.0, 1.0, 1.0])
    np.testing.assert_array_equal(result.equity, [1000.0] * 4)


def test_numeric_writer_rejects_invalid_values_before_reserving_rows():
    writer = CommandWriter(initial_capacity=1)
    with pytest.raises(ValueError, match="qty .*finite"):
        writer.market(0, 1, float("nan"))
    with pytest.raises(ValueError, match="price .*finite"):
        writer.limit(0, 1, 1.0, float("inf"))
    with pytest.raises(ValueError, match="trigger_price .*finite"):
        writer.amend(1, trigger_price=float("nan"))
    assert len(writer.finish()) == 0
    assert writer.market(0, 1, 1.0) == 1
    writer.amend(1, qty=2.0)
    assert len(writer.finish()) == 2


RUNTIMES = [
    "numba",
    pytest.param("rust", marks=pytest.mark.skipif(importlib.util.find_spec("_quantbt_native") is None,
                                                  reason="native wheel is required")),
]


def pct(prices, runtime, **costs):
    frame = market(prices)
    endpoint = QuantBTEndpoint.pct_equity(target_runtime=runtime, initial_capital=1000.0,
                                           leverage=5.0, alloc_per_trade=0.5, use_funding=False, **costs)
    return endpoint.backtest(data=frame, signal=pd.Series([0.0, 1.0, 1.0, 0.0], index=frame.index))


def assert_pct_path(result, prices, equity, costs):
    positions = result.positions.iloc[:, 0].to_numpy()
    np.testing.assert_array_equal(positions, [0.0, 5.0, 5.0, 0.0])
    np.testing.assert_array_equal(np.diff(positions), [5.0, 0.0, -5.0])
    np.testing.assert_allclose(result.equity, equity, rtol=0.0, atol=1e-12)
    realized_cost = positions[:-1] * np.diff(prices) - np.diff(result.equity.to_numpy())
    np.testing.assert_allclose(realized_cost, costs, rtol=0.0, atol=1e-12)


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("fee", [{"fee_rate": 0.01}, {"fee": 0.02}, {"fee_rate": 0.01, "fee": 0.02}])
def test_pct_equity_applies_one_way_and_round_trip_aliases_once(runtime, fee):
    prices = [100.0, 100.0, 110.0, 110.0]
    result = pct(prices, runtime, slippage_bps=0.0, **fee)
    assert_pct_path(result, prices, [1000.0, 995.0, 1045.0, 1039.5], [5.0, 0.0, 5.5])
    if runtime == "rust":
        np.testing.assert_array_equal(result.fees, [0.0, 5.0, 0.0, 5.5])
    assert result.metadata["canonical_one_way_fee_rate"] == 0.01
    assert result.metadata["run_config"]["fees"]["round_trip_fee"] == 0.02
    assert result.metadata["slippage_bps"] == 0.0


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("slippage", [{"slippage_bps": 100.0}, {"slippage": 0.01},
                                        {"execution": ExecutionConfig(slippage_bps=100.0)}])
def test_pct_equity_slippage_aliases_drive_cash_and_applied_metadata(runtime, slippage):
    prices = [100.0] * 4
    result = pct(prices, runtime, fee=0.0, **slippage)
    assert_pct_path(result, prices, [1000.0, 995.0, 995.0, 990.0], [5.0, 0.0, 5.0])
    assert result.metadata["slippage"] == 0.01
    assert result.metadata["slippage_bps"] == 100.0
    assert result.metadata["run_config"]["execution"]["slippage_bps"] == 100.0


@pytest.mark.parametrize("runtime", RUNTIMES)
def test_pct_equity_default_slippage_matches_the_legacy_fraction(runtime):
    prices = [100.0] * 4
    result = pct(prices, runtime, fee_rate=0.0)
    assert_pct_path(result, prices, [1000.0, 999.95, 999.95, 999.90], [0.05, 0.0, 0.05])
    assert result.metadata["slippage_bps"] == 1.0


@pytest.mark.parametrize("runtime", RUNTIMES)
def test_pct_equity_refuses_conflicting_cost_fields(runtime):
    with pytest.raises(ValueError, match="fee_rate to equal legacy fee / 2"):
        QuantBTEndpoint.pct_equity(target_runtime=runtime, fee=0.0, fee_rate=0.01)
    with pytest.raises(ValueError, match="slippage_bps to equal legacy slippage"):
        QuantBTEndpoint.pct_equity(target_runtime=runtime, slippage=0.0,
                                   execution=ExecutionConfig(slippage_bps=100.0))
