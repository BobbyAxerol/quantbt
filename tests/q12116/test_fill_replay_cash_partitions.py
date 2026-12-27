"""Cash after closing a position cannot depend on the exit partition."""

from fractions import Fraction

import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.executed_outcomes import produce_completed_outcomes


@pytest.mark.parametrize("lots", [7, 11, 17, 31])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("split", ["whole", "unit", "alternate"])
def test_terminal_cash_after_partial_exits(lots, side, split):
    rows = [(side, 101.0 - side, 1.0), (side * (lots - 1), 101.0, 0.0)]
    parts = [lots] if split == "whole" else [1] * lots
    prices = [101.0] * len(parts)
    if split == "alternate":
        prices[:2] = [117.0, 85.0]
    rows.extend((-side * qty, price, 0.0) for qty, price in zip(parts, prices, strict=True))
    index = pd.date_range("2026-01-01", periods=len(rows), freq="h", tz="UTC")
    data = pd.DataFrame({name: [p for _, p, _ in rows] for name in ("open", "high", "low", "close")}, index=index)
    tape = pd.DataFrame([
        dict(event_id=i + 1, bar_index=i, signed_qty=q, price=p, fee=f)
        for i, (q, p, f) in enumerate(rows)
    ])
    result = QuantBTEndpoint.fill_replay(
        accounting_backend="rust_v2", initial_capital=10_000.0, leverage=10.0, report_level="audit"
    ).backtest(data=data, symbols=["ETH"], fill_replay=tape)
    expected = 10_000 - sum(Fraction(q) * Fraction(p) + Fraction(f) for q, p, f in rows)
    assert expected == 10_000
    assert result.diagnostics["cash"].iloc[-1] == result.equity.iloc[-1] == float(expected)
    source = produce_completed_outcomes(result).source
    assert source.terminal_equity == float(expected)
    assert source.terminal_realized_pnl == 1.0
