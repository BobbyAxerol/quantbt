"""Flat-to-flat cash flows as an independent oracle for native linear cost basis."""
from fractions import Fraction
import math

import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.executed_outcomes import produce_completed_outcomes
from quantbt.metrics.reporting.ledger import reduce_ledger


def _replay(fills):
    idx = pd.date_range("2026-01-01", periods=len(fills), freq="h", tz="UTC")
    market = pd.DataFrame({k: [p for _, p, _ in fills] for k in ("open", "high", "low", "close")}, index=idx)
    tape = pd.DataFrame([
        dict(event_id=i + 1, bar_index=i, signed_qty=q, price=p, fee=f)
        for i, (q, p, f) in enumerate(fills)
    ])
    result = QuantBTEndpoint.fill_replay(
        accounting_backend="rust_v2", initial_capital=10_000.0, leverage=10.0, report_level="audit"
    ).backtest(data=market, symbols=["ETH"], fill_replay=tape)
    produced = produce_completed_outcomes(result)
    return produced.ledger.records, reduce_ledger(produced.ledger, produced.contract)


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("entry", ["merged", "split", "reverse_order"])
@pytest.mark.parametrize("closes", [(10,), (3, 7), (1,) * 10])
@pytest.mark.parametrize("fee", [math.nextafter(1., 0.), 1., math.nextafter(1., 2.)])
def test_basis_survives_scale_in_and_partial_exit(side, entry, closes, fee):
    legs = [(side, 101. - side, fee)]
    rest = [9] if entry == "merged" else [1] * 9
    legs.extend((side * q, 101., 0.) for q in rest)
    if entry == "reverse_order":
        legs.reverse()
    legs.extend((-side * q, 101., 0.) for q in closes)
    gross = -sum(Fraction(q) * Fraction(p) for q, p, _ in legs)
    net = gross - sum(Fraction(f) for _, _, f in legs)
    (episode,), report = _replay(legs)
    assert episode.gross_pnl == float(gross) == 1.
    assert episode.allocated_fee == fee
    assert episode.net_pnl == float(net)
    assert report.metric("closed_trade.win_rate").value == float(net > 0)
    assert report.metric("closed_trade.breakeven_count").value == int(net == 0)


@pytest.mark.parametrize("side", [1, -1])
def test_reversal_starts_clean_basis(side):
    rows, _ = _replay([(side, 101. - side, 1.), (side * 9, 101., 0.),
                       (-side * 13, 101., 0.), (side * 3, 101. - side, 0.)])
    assert [(r.gross_pnl, r.net_pnl) for r in rows] == [(1., 0.), (3., 3.)]
