"""Installed R3-B witnesses for replay accounting and funding rejection."""

from fractions import Fraction

import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.verification.canonical_trace_v2 import CanonicalEventKindV2


def _replay(prices, fills, funding, *, report="audit", phase="after_fills_at_close"):
    index = pd.date_range("2026-01-01", periods=len(prices), freq="h", tz="UTC")
    market = pd.DataFrame({column: prices for column in ("open", "high", "low", "close")}, index=index)
    endpoint = QuantBTEndpoint.fill_replay(
        accounting_backend="rust_v2", initial_capital=1000.0, leverage=5.0,
        report_level=report, funding_phase=phase,
    )
    return endpoint.backtest(data=market, symbols=["X"], fill_replay=pd.DataFrame(fills),
                             funding_replay=pd.DataFrame(funding))


@pytest.mark.parametrize("report", ("minimal", "audit"))
@pytest.mark.parametrize("phase", ("before_fills_at_close", "after_fills_at_close"))
def test_overflowing_funding_leaves_balances_and_id_available_for_retry(report, phase):
    result = _replay(
        [100.0] * 4,
        {"bar_index": [0], "event_id": [11], "signed_qty": [2.0], "price": [100.0], "fee": [1.0]},
        {"bar_index": [1, 2, 3], "event_id": [21, 21, 21], "rate": [1e307, .01, .02]},
        report=report, phase=phase,
    )
    assert result.equity.tolist() == [999.0, 999.0, 997.0, 997.0]
    assert result.positions["Position_X"].tolist() == [2.0] * 4
    assert result.fees.tolist() == [1.0, 0.0, 0.0, 0.0]
    assert result.funding.tolist() == [0.0, 0.0, 2.0, 0.0]
    assert result.metadata["accepted_funding_count"] == 1
    assert result.metadata["rejected_funding_count"] == 2
    assert not result.liquidated
    if report == "audit":
        receipts = result.metadata["fill_replay_event_receipts_v1"]
        trace = {row.sequence: row for row in result.metadata["canonical_trace_v2"].rows}
        funding = [row for row in receipts.rows if row.input_kind == "funding"]
        assert [(row.event_id, row.accepted, row.reason_code) for row in funding] == [
            (21, False, 13), (21, True, 0), (21, False, 12),
        ]
        for receipt in (funding[0], funding[2]):
            decision = trace[receipt.trace_sequence]
            assert decision.event_kind is CanonicalEventKindV2.COMMAND_REJECTED
            assert decision.cash_before == decision.cash_after
            assert decision.state_hash_before == decision.state_hash_after


def _fifo_fill(lots, quantity, price):
    realized = Fraction(0)
    while quantity and lots and quantity * lots[0][0] < 0:
        previous, basis = lots.pop(0)
        closed = min(abs(quantity), abs(previous)) * (1 if previous > 0 else -1)
        realized += closed * (price - basis)
        quantity += closed
        if previous != closed:
            lots.insert(0, (previous - closed, basis))
    if quantity:
        lots.append((quantity, price))
    return realized


def test_actual_fill_trace_reconciles_fifo_cash_bridge_and_incremental_mtm():
    marks = [100, 102, 110, 106, 97, 101]
    fills = {
        "bar_index": [0, 1, 2, 3, 5], "event_id": [10, 11, 12, 13, 14],
        "signed_qty": [3, 2, -2, -5, 2], "price": [100, 103, 111, 105, 100],
        "fee": [1, 2, 1, 2, 1],
    }
    funding = {"bar_index": [1, 4], "event_id": [21, 22], "rate": [.01, .01]}
    result = _replay(marks, fills, funding)
    trace = result.metadata["canonical_trace_v2"]
    assert not result.liquidated
    assert result.metadata["accepted_fill_count"] == 5
    assert result.metadata["accepted_funding_count"] == 2

    bridge = mtm = Fraction(1000)
    previous_mark = Fraction(marks[0])
    position = realized_fifo = total_cost = fees = funding_paid = Fraction(0)
    lots = []
    bar_nav = {}
    for row in trace.rows:
        bar = row.bar_index
        mark = Fraction(marks[bar])
        if row.event_kind is CanonicalEventKindV2.MARKET_OBSERVED:
            mtm += position * (mark - previous_mark)
            previous_mark = mark
        elif row.event_kind is CanonicalEventKindV2.FILL_COMMITTED:
            qty, price, fee = (Fraction(str(value)) for value in (row.qty, row.price, row.fee))
            realized_fifo += _fifo_fill(lots, qty, price)
            bridge -= qty * price + fee
            mtm += qty * (mark - price) - fee
            fees += fee
            total_cost += fee
            position += qty
            assert row.position_after == float(position)
        elif row.event_kind is CanonicalEventKindV2.FUNDING_APPLIED:
            charge = position * mark / 100
            assert row.cash_before - row.cash_after == pytest.approx(float(charge), abs=1e-12)
            bridge -= charge
            mtm -= charge
            funding_paid += charge
            total_cost += charge
        else:
            assert row.event_kind is CanonicalEventKindV2.ACCOUNT_SNAPSHOT
        assert mtm == bridge + position * mark
        assert mtm == 1000 + realized_fifo + sum(qty * (mark - basis) for qty, basis in lots) - total_cost
        assert row.cash_after == pytest.approx(1000 + row.realized_pnl_after - float(fees + funding_paid),
                                              abs=1e-12, rel=0)
        bar_nav[bar] = float(mtm)
    assert result.equity.tolist() == pytest.approx(list(bar_nav.values()), abs=1e-12, rel=0)
    assert result.positions.iloc[-1, 0] == 0.0
    assert result.equity.iloc[-1] == pytest.approx(1000 + float(realized_fifo - total_cost), abs=1e-12)

    # Changing only the unread suffix can change a later mark and exit, but
    # every earlier account value and source receipt must still agree.
    revised_fills = dict(fills, price=[100, 103, 111, 105, 102])
    revised = _replay(marks[:-1] + [104], revised_fills, funding)
    pd.testing.assert_series_equal(revised.equity.iloc[:-1], result.equity.iloc[:-1])
    pd.testing.assert_frame_equal(revised.positions.iloc[:-1], result.positions.iloc[:-1])
    assert revised.equity.iloc[-1] != result.equity.iloc[-1]
    for other, original in zip(revised.metadata["fill_replay_event_receipts_v1"].rows[:-1],
                               result.metadata["fill_replay_event_receipts_v1"].rows[:-1], strict=True):
        assert other == original
