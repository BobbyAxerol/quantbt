"""A peer increase may spend released IM only after the shrink takes effect."""

from dataclasses import replace

import pytest

from quantbt.alpha_portfolio import SharedNettingV1
from tests.q12116.test_seeded_owner_priority import amend
from tests.q12116.test_shared_capital_pressure import (
    OWNERS,
    check_book,
    reserved_after,
    scenario,
)


@pytest.mark.parametrize("side", (-1, 1))
@pytest.mark.parametrize("peer_id", (29, 31))
@pytest.mark.parametrize("gap", (-1, 0, 1))
def test_two_amendments_share_one_margin_frontier(side, peer_id, gap):
    # A sells/buys 3 of 5. B wants 6 instead of 4. Both updates become
    # effective at 8, ordered by source. C requests one more lot at 9.
    cash = (210 if side > 0 else 211) + gap
    seed = scenario(side, cash, total=3, third=1).financial_request
    book = seed.financial.order_bundle
    requests = sorted(
        (*book.scheduled_commands, amend(peer_id, 20, 8, 6)),
        key=lambda x: (x.economic_at, x.source_id),
    )
    financial = replace(
        seed.financial, order_bundle=replace(book, scheduled_commands=tuple(requests))
    )
    out = SharedNettingV1.from_orders(
        financial_request=replace(seed, financial=financial),
        command_owners=tuple(sorted((*OWNERS, (peer_id, "b")))),
        pooled_maintenance=(50,),
    ).simulate()

    # Before A releases, eleven lots exceed IM. After release nine fit.
    increased = peer_id > 30
    b = 6 if increased else 4
    c = int(not increased or gap >= 0)
    expected = [(10, "Amended", 0), (20, "Amended" if increased else "Rejected", b)]
    if not increased:
        expected.reverse()
    assert [
        (r.order_id, r.report.kind, r.report.working)
        for r in out.receipts
        if r.report.economic_at == 8
    ] == expected
    block = 1 if side > 0 else 2
    assert [reserved_after(out, t) for t in (6, 8, 11, 12)] == [
        block * q for q in (6, b, b + c, 0)
    ]
    entries = [(10, 3), (20, b)] + ([(40, c)] if c else [])
    lots = 3 + b + c
    equity = cash - lots * (1 + 1 + 20)
    closed = 4 if equity * 20 < lots * (100 - 20 * side) else 0
    check_book(out, side, cash, entries, (3, b, c), closed)
