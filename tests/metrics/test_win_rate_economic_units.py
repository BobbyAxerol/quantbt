"""Net episode wins at cost boundaries, using detached facts and independent totals."""
from fractions import Fraction
from math import nextafter
from types import SimpleNamespace

import pytest

from quantbt.core.position_episodes import PositionEpisodesV1
from quantbt.metrics.reporting.completed_outcomes import completed_outcome_metrics
from tests.q12116.test_executed_position_outcomes import K, completed


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("costs", [
    (0.1,) * 10,
    (0.5, *([2.**-54] * 4), 0.5 - 2.**-52),
    (0.5 - 2.**-52, *([2.**-54] * 4), 0.5),
    (0.5, 0.5),
])
@pytest.mark.parametrize("gross", [nextafter(1., 0.), 1., nextafter(1., 2.)])
def test_committed_split_costs_do_not_invent_wins(side, costs, gross):
    # Scale in and flatten once. Round the full recorded fee once to ledger precision.
    fee = float(sum(map(Fraction, costs)))
    assert fee == 1.
    events, cash, positions = [], [], []
    for bar, cost in enumerate(costs):
        last = bar == len(costs) - 1
        before = bar * side
        after = 0 if last else before + side
        start = cash[-1] if cash else 1000.
        end = start - cost + (gross if last else 0.)
        events.append((bar, K.FILL_COMMITTED, 0, after - before, cost, before, after,
                       start, end, 0., gross if last else 0., 100. + (gross / before if last else 0.)))
        cash.append(end)
        positions.append([after])
    result = completed(events, positions=positions, cash=cash, fees=costs, realized=gross)
    group = completed_outcome_metrics(result)
    metrics = {m["metric_id"].split(".")[-1]: m["value"] for m in group["metrics"]}
    assert metrics["closed_count"] == 1
    assert metrics["win_rate"] == int(gross > fee)
    assert metrics["loss_count"] == int(gross < fee)
    assert metrics["breakeven_count"] == int(gross == fee)
    assert metrics["net_pnl"] == gross - fee


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("component", ["funding", "gross"])
@pytest.mark.parametrize("sign", [-1, 1])
def test_small_signed_cash_survives_cancellation(side, component, sign):
    series = (1., sign * 2.**-55, -1.)
    book = PositionEpisodesV1(SimpleNamespace(symbols=("A",), currency="USD", result_identity="ledger"))
    for bar in range(4):
        before, after = ((0, 3) if bar == 0 else (4 - bar, 3 - bar))
        if bar and component == "funding":
            book.funding(symbol=0, position=before * side, cost=series[bar - 1])
        book.fill(symbol=0, before=before * side, after=after * side, quantity=(after-before)*side,
                  realized=series[bar-1] if bar and component == "gross" else 0.,
                  fee=0., sequence=bar, bar=bar, timestamp=bar, reason="flat")
    expected = float(sum(map(Fraction, series))) * (1 if component == "gross" else -1)
    assert book.records[0].net_pnl == expected


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("fee", [0.4, -0.4])
def test_small_reopening_leg_receives_its_own_proportion(side, fee):
    book = PositionEpisodesV1(SimpleNamespace(symbols=("A",), currency="USD", result_identity="reversal"))
    for bar, (before, after) in enumerate([(0, 3), (3, -1), (-1, 0)]):
        book.fill(symbol=0, before=before * side, after=after * side, quantity=(after-before)*side,
                  realized=fee/4 if bar == 2 else 0., fee=fee if bar == 1 else 0.,
                  sequence=bar, bar=bar, timestamp=bar, reason="flat")
    old, new = book.records
    assert old.allocated_fee == float(Fraction(fee) * 3 / 4)
    assert new.allocated_fee == fee / 4
    assert new.net_pnl == 0.
