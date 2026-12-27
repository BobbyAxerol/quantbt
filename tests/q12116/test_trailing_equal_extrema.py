"""Equal extrema and their order do not determine trailing exits."""

from dataclasses import replace

import pytest

from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_algorithms import (
    AlgorithmTrailing,
    ExecutionAlgorithmBundle,
    TrailingDistance,
)
from tests.algorithms_q12110.test_q12110_public import (
    balances,
    commands,
    observation,
    opportunity,
    task,
    template,
)
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_protection_book_recovery import replay, trades


def _path(side, dip):
    return tuple(100 + side * x for x in (0, 10, 10 - dip, 12, -3, 1))


def _trial(side, dip, locus, cut=60, *, reset_source="last"):
    prices = _path(side, dip)
    parent = template(side=side, style="market", price_ticks=None, demand_count=3)
    spec = task(
        AlgorithmTrailing(
            source="last",
            activation_ticks=100 + side * 10,
            distance=TrailingDistance(kind="ticks", value=5),
        ),
        place=parent,
        locus=locus,
    )
    prices_seen = [
        observation(1, 4, 100 + side * 25),
        observation(2, 5, 100, source=reset_source),
    ]
    quotes = [opportunity(1, 6, 3, side=side)]
    for i, px in enumerate(prices):
        at = 10 + 7 * i
        prices_seen.append(observation(i + 3, at, px))
        quotes.append(
            opportunity(i + 2, at + 3, 1 if i == 2 else 3, side=-side, price=px)
        )
    f = gross(
        (), tuple(q for q in quotes if q.available_at <= cut), horizon=cut
    ).financial
    b = f.order_bundle
    alg = ExecutionAlgorithmBundle(
        tasks=(spec,),
        observations=tuple(q for q in prices_seen if q.available_at <= cut),
    )
    b = replace(
        b,
        algorithm_bundle=alg,
        instruments=(replace(b.instruments[0], upper_price_ticks=150),),
    )
    return FinancialExecutionRequestV1(financial=replace(f, order_bundle=b))


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("dip", [4, 5, 6])
@pytest.mark.parametrize("locus", ["native", "client"])
@pytest.mark.parametrize("cut", [20, 25, 28, 34, 39])
def test_equal_extrema_different_first_drawdown(side, dip, locus, cut):
    prices = _path(side, dip)
    assert (prices[0], max(prices), min(prices), prices[-1]) == (
        100,
        112 if side > 0 else 103,
        97 if side > 0 else 88,
        100 + side,
    )
    assert (prices.index(100 + 12 * side), prices.index(100 - 3 * side)) == (3, 4)
    result = replay(
        _trial(side, dip, locus, cut),
        _trial(side, dip, locus),
        "account.position_postings",
    )
    expected = [(6, 9, 3, 100)]
    if dip >= 5:
        expected.extend([(27, 30, 1, prices[2]), (34, 37, 2, prices[3])])
    else:
        expected.append((41, 44, 3, prices[4]))
    assert trades(result) == expected
    assert min(r["requested_at"] for r in commands(result) if r["reduce_only"]) == (
        24 if dip >= 5 else 38
    )
    cash = 20000 + (10 - dip + 24 if dip >= 5 else -9)
    assert balances(result)[0, 1][:2] == (cash, 0)
    assert result.nav == cash
    assert result.native.position_lots.tolist() == [0]


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("locus", ["native", "client"])
@pytest.mark.parametrize("cut", [5, 7, 11])
def test_latest_selected_price_at_fill_is_current_even_if_from_before_entry(
    side, locus, cut
):
    # An intervening mark does not replace the last trade. On learning
    # the fill, this policy evaluates the cached selected price (t4).
    def tape(end):
        return _trial(side, 4, locus, end, reset_source="mark")

    result = replay(tape(cut), tape(60), "account.position_postings")
    assert trades(result) == [(6, 9, 3, 100), (13, 16, 3, 100)]
    assert [r["requested_at"] for r in commands(result) if r["reduce_only"]] == [10]
    assert balances(result)[0, 1][:2] == (20000, 0)
    assert result.nav == 20000
