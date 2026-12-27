"""Closed trades stay readable when the account is much larger than a trade.

Buy one at 100 and `added` at 101, then leave at 101. The one early lot gains
one point. Cash has the spacing of the capital, not of the trade.
"""

import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core import outcome_episodes
from quantbt.core.executed_outcomes import produce_completed_outcomes
from quantbt.core.outcome_source import OutcomeInvalid


def replay(capital, sizes, fee, added=4):
    fills = [(1, 100.0, fee), (added, 101.0, 0.0), *((-lots, 101.0, 0.0) for lots in sizes)]
    index = pd.date_range("2026-01-01", periods=len(fills), freq="h", tz="UTC")
    market = pd.DataFrame({name: [row[1] for row in fills] for name in ("open", "high", "low", "close")}, index=index)
    tape = pd.DataFrame([dict(event_id=i + 1, bar_index=i, signed_qty=float(lots), price=price, fee=paid)
                         for i, (lots, price, paid) in enumerate(fills)])
    return QuantBTEndpoint.fill_replay(accounting_backend="rust_v2", initial_capital=capital, leverage=10.0, report_level="audit"
                                       ).backtest(data=market, symbols=["ETH"], fill_replay=tape)


@pytest.mark.parametrize("fee", [1.0, 0.0])
@pytest.mark.parametrize("sizes", [(5,), (1, 4), (1, 1, 1, 1, 1)], ids=str)
@pytest.mark.parametrize("capital", [1e4, 1e6, 2.0**23 - 1, 2.0**23, 1e8, 1e9, 1e12])
def test_the_report_does_not_depend_on_capital(capital, sizes, fee):
    result = replay(capital, sizes, fee)
    record, = produce_completed_outcomes(result).ledger.records
    assert record.gross_pnl == 1.0 and record.net_pnl == 1.0 - fee
    assert float(result.equity.iloc[-1]) == capital + 1.0 - fee


@pytest.mark.parametrize("capital,wrong", [(1e4, 1e-6), (1e7, 1e-6), (1e9, 1e-5), (1e12, 0.01)])
def test_a_wrong_cash_change_is_still_refused(capital, wrong):
    before, after = capital, capital + 1.0
    outcome_episodes._near_cash(after - before, 1.0, "cash", before, after)
    with pytest.raises(OutcomeInvalid, match="cash"):
        outcome_episodes._near_cash(after - before, 1.0 + wrong, "cash", before, after)


def test_a_non_finite_amount_is_refused():
    with pytest.raises(OutcomeInvalid):
        outcome_episodes._near_cash(float("nan"), 1.0, "cash", 1.0)
    with pytest.raises(OutcomeInvalid):
        outcome_episodes._near_cash(1.0, 5.0, "cash", float("inf"))
