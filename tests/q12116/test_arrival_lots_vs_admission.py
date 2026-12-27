"""Arrival and depletion decide fills separately from admission and holds."""

from dataclasses import replace

import pytest

from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import balances, fills, reports, run
from tests.q12116.test_oma_ordinary_margin import _command, _quote, gross


@pytest.mark.parametrize("entry", [2, 3, 4])
@pytest.mark.parametrize("exit_tick", [6, 7, 8])
@pytest.mark.parametrize("release", [9, 10, 12])
def test_ioc_expired_opportunities_and_oversized_reduction(entry, exit_tick, release):
    # Submit latency 2 ns. The second IOC is an ordinary sell, hence
    # it can open a short if the buy missed. Only the last sell is reduce-only.
    orders = (
        _command(10, 1, 0, 1, 10, 100, tif="ioc"),
        _command(20, 5, 0, -1, 4, 95, tif="ioc"),
        _command(30, 7, 0, -1, 9, 90, reduce_only=True),
    )
    quotes = (
        _quote(1, entry, 1, 10, 100),
        _quote(2, exit_tick, -1, 3, 95),
        _quote(3, release, -1, 10, 90),
    )
    out = run(gross(orders, quotes, horizon=30).financial)
    bought = 10 if entry == 3 else 0
    sold = 3 if exit_tick == 7 else 0
    reduced = min(9, max(0, bought - sold))
    expected = [(10, 3, bought, 100), (20, 7, -sold, 95), (30, release, -reduced, 90)]
    assert [
        (
            r["order_id"],
            r["economic_at"],
            r["side"] * r["fill_delta_lots"],
            r["fill_price_ticks"],
        )
        for r in fills(out)
    ] == [row for row in expected if row[2]]
    assert sum(out.native.position_lots.tolist()) == bought - sold - reduced
    assert balances(out)[0, 1][:2] == (20000 - 5 * min(bought, sold) - 10 * reduced, 0)
    assert out.nav == 20000 - 5 * sold - 10 * reduced


@pytest.mark.parametrize("first", [3, 4, 5])
@pytest.mark.parametrize("capacity", [1, 2])
@pytest.mark.parametrize("opening", [43, 44, 45])
def test_fee_cover_at_admission_is_not_a_fill(first, capacity, opening):
    orders = (_command(10, 2, 0, 1, 1, 100), _command(20, 6, 0, 1, 1, 100))
    quotes = (_quote(1, first, 1, 1, 100), _quote(2, 8, 1, capacity, 100))
    fee = OrderExecutionFee(
        currency=1, basis="quote_notional", rate="0", minimum_count=2
    )
    f = gross(orders, quotes, horizon=20, fees=(fee,)).financial
    out = run(replace(f, opening_balances=((0, 1, (opening, 0, 0, 0, 0, 0, 0)),)))
    # Two lots at 20% initial margin plus two fees per lot.
    admitted = opening >= 2 * (20 + 2)
    matched = admitted and (first >= 4 or capacity > 1)
    assert [(r["order_id"], r["economic_at"]) for r in fills(out)] == [
        (10, first if first >= 4 else 8)
    ] + ([(20, 8)] if matched else [])
    assert [r["report_kind"] for r in reports(out) if r["order_id"] == 20] == (
        [1] + [3] * matched if admitted else [2]
    )
    held = 2 * (admitted - matched)
    cash = opening - 2 * (1 + matched)
    assert balances(out)[0, 1][:2] == (cash - held, held)
    assert out.nav == cash
    assert out.native.position_lots.tolist() == [1 + matched]
