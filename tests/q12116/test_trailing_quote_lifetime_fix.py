"""Eligibility at trigger is inclusive. Funding fixing still leads a simultaneous fill."""

from dataclasses import replace

import pytest

from . import test_halt_trailing_settlement as halt
from .test_oma_joint_funding_risk import _rows


def _request(side, age, at, cut):
    req = halt.tape(side, 2, 17, cut)
    f = req.financial
    book = f.order_bundle
    quotes = tuple(q for q in book.opportunities if q.liquidity_id != 12)
    if at <= cut:
        quote = replace(
            halt._quote(12, at, -side, 2, 100 + side * 21),
            economic_at=5,
            maximum_age_ns=age,
        )
        quotes = tuple(sorted((*quotes, quote), key=lambda q: q.available_at))
    return replace(
        req, financial=replace(f, order_bundle=replace(book, opportunities=quotes))
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("at,age", [(7, 1), (7, 2), (8, 0), (8, 1), (9, 0), (10, 0)])
@pytest.mark.parametrize("cut", [6, 7, 8, 9, 10, 13])
def test_eligibility_at_trailing_trigger_and_fix(side, at, age, cut):
    req = _request(side, age, at, 100)
    out = halt._simulate(req)
    cold = halt.restart(_request(side, age, at, cut), req)
    # Trail extreme at 7, stop at 9. Quote age runs from availability.
    hit = max(9, at)
    early = 2 if hit - at <= age else 0
    prices = [(4, 5, 100)]
    if early:
        prices.append((hit, early, 100 + side * 21))
    prices.extend([(14, 2, 100 + side * 12), (20, 3 - early, 100 - side * 7)])
    expected = [(t, t + 3, n, p) for t, n, p in prices]
    # Five lots at fixing even if the first exit executes at that instant.
    funding = -side * 5
    nav = 20000 + 21 * early + 24 - 7 * (3 - early) + funding
    for result in (out, cold):
        got = [
            (
                r["economic_at"],
                r["received_at"],
                r["fill_delta_lots"],
                r["fill_price_ticks"],
            )
            for r in halt.reports(result)
            if r["fill_delta_lots"]
        ]
        assert got == expected
        assert [r["amount"] for r in _rows(result, "carry.funding_payments")] == [
            funding
        ]
        assert result.nav == nav
    assert halt.reports(out) == halt.reports(cold)
    for page in (
        "account.cash_postings",
        "account.position_postings",
        "carry.entitlements",
    ):
        assert _rows(out, page) == _rows(cold, page)
