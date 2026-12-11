"""R3-GP09. Compatibility callbacks read the committed account margin."""

import pandas as pd
import pytest

from quantbt import (
    OrderCommand, OrderSide, OrderType, QuantBTEndpoint, StrategyContextRequirements, TimeInForce,
)


def _run(backend, report_level, strategy):
    index = pd.date_range("2025-01-01", periods=5, freq="h", tz="UTC")
    close = [100.0, 100.0, 100.0, 110.0, 110.0]
    data = pd.DataFrame({name: close for name in ("open", "high", "low", "close")}, index=index)
    data["volume"] = 1000.0
    endpoint = QuantBTEndpoint.native_event_strategy(
        initial_capital=1000.0, leverage=1.0, maintenance_ratio=0.01,
        fee_rate=0.0, use_funding=False, report_level=report_level, audit_sink="memory",
        native_backend=backend, reactive_kernel_mode="single_pass",
    )
    result = endpoint.simulate(data=data, strategy=strategy, symbols=["X"])
    assert result.metadata["native_event_backend_resolved"] == backend
    return result


class _MarginDecision:
    def __init__(self, account_fields):
        self.quantbt_requirements = StrategyContextRequirements(
            market=("close",), account=account_fields, positions=(), fills="none",
            events="none", active_orders="none", context_mode="compatibility",
        )
        self.decision_state = None

    def on_bar_close(self, context):
        if context.bar_index == 0:
            return (OrderCommand(
                timestamp=context.timestamp, symbol="X", side=OrderSide.BUY, qty=6.0,
                order_type=OrderType.MARKET, tif=TimeInForce.IOC, order_id="open-six",
            ),)
        if context.bar_index != 1:
            return ()
        self.decision_state = (
            context.equity, context.initial_margin, context.maintenance_margin, context.available_equity,
        )
        # Both branches are executable. A fabricated free-equity value changes
        # the order, terminal position and equity.
        add_exposure = context.available_equity >= 500.0
        return (OrderCommand(
            timestamp=context.timestamp, symbol="X", qty=1.0,
            side=OrderSide.BUY if add_exposure else OrderSide.SELL,
            order_type=OrderType.MARKET, tif=TimeInForce.IOC, reduce_only=not add_exposure,
            order_id="add-one" if add_exposure else "reduce-one",
        ),)


@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("report_level", ("full", "minimal"), ids=("audit", "compact"))
@pytest.mark.parametrize("account_fields", (
    ("equity", "initial_margin", "maintenance_margin", "available_equity"),
    ("equity",),
), ids=("declared-margin", "equity-only-compatibility"))
def test_gp09_compatibility_callback_uses_actual_margin_for_its_order(
    backend, report_level, account_fields,
):
    strategy = _MarginDecision(account_fields)
    result = _run(backend, report_level, strategy)
    assert strategy.decision_state == (1000.0, 600.0, 6.0, 400.0)

    fills = result.metadata["compact_fill_ledger"]
    assert tuple(fills.id_values[code] for code in fills.order_id_code) == ("open-six", "reduce-one")
    assert fills.bar.tolist() == [1, 2]
    assert (fills.qty * fills.side).tolist() == [6.0, -1.0]
    assert fills.price.tolist() == [100.0, 100.0]
    assert fills.fee.tolist() == [0.0, 0.0]
    assert result.positions["Position_X"].tolist() == [0.0, 6.0, 5.0, 5.0, 5.0]
    assert result.equity.tolist() == [1000.0, 1000.0, 1000.0, 1050.0, 1050.0]


@pytest.mark.parametrize("backend", ("python", "rust"))
def test_gp09_numeric_callback_still_requires_declared_margin_fields(backend):
    class NumericPolicy:
        quantbt_requirements = StrategyContextRequirements(
            market=("close",), account=("equity",), positions=("qty",),
            fills="none", events="none", active_orders="none", context_mode="numeric",
        )

        def on_bar_close(self, context, writer):
            if context.bar_index == 0:
                writer.market(0, 1, 6.0, order_handle=1, tif=TimeInForce.IOC)
            elif context.bar_index == 1:
                assert context.equity == 1000.0 and context.position_qty(0) == 6.0
                for field in ("initial_margin", "maintenance_margin", "available_equity"):
                    with pytest.raises(AttributeError, match="strategy did not declare account field"):
                        getattr(context, field)

    result = _run(backend, "minimal", NumericPolicy())
    assert result.metadata["strategy_boundary"]["context_mode"] == "numeric"
    assert result.positions["Position_X"].tolist() == [0.0, 6.0, 6.0, 6.0, 6.0]
