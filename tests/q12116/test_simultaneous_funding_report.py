"""Funding across vastly different notionals must reconcile through reporting."""

import pytest
from quantbt import QuantBTEndpoint, OrderSide
from quantbt.metrics.reporting.completed_outcomes import completed_outcome_metrics
from .test_chronological_input_funding_replacement import IDX, OPENINGS, frame, place
from .test_chronological_decimal_matching import RUNTIMES


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("order", ["ABC", "ACB"])
def test_small_funding_leg_between_offsetting_payments(runtime, order):
    backend, clock = runtime
    market = QuantBTEndpoint.event_driven_chronological(
        chronology=clock(OPENINGS, "OHLC"),
        input_mode="orders",
        backend=backend,
        profile="audit",
        initial_capital=2.0**35,
        leverage=4.0,
        maintenance_ratio=0.05,
        fee_rate=0.0,
        slippage_bps=0.0,
        use_funding=True,
        qty_step=1.0,
    )
    data = {
        s: frame([1.0] * 5).assign(
            funding_rate=-0.01 if s == "C" else 0.01, funding_event_mask=IDX == IDX[2]
        )
        for s in order
    }
    orders = tuple(
        place(i, f"{s}{i}", symbol=s, qty=1 if s == "B" else 2**33, side=side)
        for i, side in [(1, OrderSide.BUY), (3, OrderSide.SELL)]
        for s in "ABC"
    )
    result = market.simulate(data=data, symbols=list(order), order_commands=orders)
    assert result.funding.tolist() == [0.0, 0.0, 0.01, 0.0, 0.0]
    assert result.equity.iloc[-1] == 2.0**35 - 0.01
    assert len(result.fills) == 6
    metrics = completed_outcome_metrics(result)
    assert metrics["status"] == "available", str(metrics)[:600]
    reconciliation = metrics["provenance"]["executed_account_reconciliation"]
    assert reconciliation["all_episode_realized_net"] == -0.01
    assert reconciliation["reconciliation_error"] == 0.0
