"""Gross on one symbol must survive a peer realization between two closes."""

from fractions import Fraction
import json
import math
import pandas as pd
import pytest
from quantbt import QuantBTEndpoint
from quantbt.core.executed_outcomes import produce_completed_outcomes
from quantbt.core.outcome_source import ExecutedOutcomeSourceV1


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize(
    "price", [100.0, math.nextafter(100.0, 101.0), math.nextafter(100.0, 99.0)]
)
@pytest.mark.parametrize("peer", [0.0, 10.0, -10.0])
@pytest.mark.parametrize("factor", [0.1, 0.125])
def test_two_symbols_share_cash_without_sharing_realizations(side, price, peer, factor):
    legs = [
        ("A", side, 100.0),
        ("A", side, 101.0),
        ("B", 1, 100.0),
        ("A", -side, 101.0),
        ("B", -1, 100.0 + peer),
        ("A", -side, price),
    ]
    index = pd.date_range("2026-01-01", periods=len(legs), freq="h", tz="UTC")
    market = {
        s: pd.DataFrame(100.0, index=index, columns=["open", "high", "low", "close"])
        for s in ("A", "B")
    }
    tape = pd.DataFrame(
        [
            dict(event_id=i + 1, bar_index=i, signed_qty=q, price=p, fee=0.0, symbol=s)
            for i, (s, q, p) in enumerate(legs)
        ]
    )
    result = QuantBTEndpoint.fill_replay(
        accounting_backend="rust_v2",
        initial_capital=10_000.0,
        leverage=10.0,
        report_level="audit",
        contract_size={"A": factor, "B": 1.0},
    ).backtest(data=market, symbols=["A", "B"], fill_replay=tape)
    produced = produce_completed_outcomes(result)
    meta = json.loads(json.dumps(produced.source.to_metadata()))
    assert ExecutedOutcomeSourceV1.from_metadata(meta) == produced.source
    expected = float((Fraction(price) - 100) * Fraction(factor) * side)
    assert {r.symbol: r.gross_pnl for r in produced.ledger.records} == {
        "A": expected,
        "B": peer,
    }
    assert produced.source.terminal_cash == float(
        Fraction(10000) + Fraction(peer) + Fraction(expected)
    )
