"""Non-binary multipliers must not create PnL when the exact round trip is flat."""

from fractions import Fraction

import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.executed_outcomes import produce_completed_outcomes
from quantbt.metrics.reporting.ledger import reduce_ledger


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("n,k", [(3, 2), (5, 3), (5, 4), (7, 6), (10, 4)])
@pytest.mark.parametrize("multiplier", [0.1, 0.125, 10.0, 0.01])
def test_multiplier_flat_roundtrip(n, k, side, multiplier):
    flows = [(k, 100), (n - k, 101), (-1, 100), (k - n, 101), (1 - k, 100)]
    assert sum(q * p * side * Fraction(multiplier) for q, p in flows) == 0
    index = pd.date_range("2026-01-01", periods=len(flows), freq="h", tz="UTC")
    market = pd.DataFrame(
        {col: [float(p) for _, p in flows] for col in ("open", "high", "low", "close")},
        index=index,
    )
    tape = pd.DataFrame(
        [
            dict(event_id=i + 1, bar_index=i, signed_qty=side * q, price=p, fee=0.0)
            for i, (q, p) in enumerate(flows)
        ]
    )
    result = QuantBTEndpoint.fill_replay(
        accounting_backend="rust_v2",
        initial_capital=10_000.0,
        leverage=10.0,
        report_level="audit",
        contract_size=multiplier,
    ).backtest(data=market, symbols=["ETH"], fill_replay=tape)
    produced = produce_completed_outcomes(result)
    (ep,) = produced.ledger.records
    report = reduce_ledger(produced.ledger, produced.contract)
    assert ep.gross_pnl == ep.net_pnl == 0.0
    assert report.metric("closed_trade.breakeven_count").value == 1
    assert report.metric("closed_trade.win_rate").value == 0.0
