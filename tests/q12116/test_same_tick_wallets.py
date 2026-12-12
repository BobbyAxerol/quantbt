"""Two owners with opposing cash flows and a common receipt frontier."""

from dataclasses import replace
from itertools import product

import pytest

from quantbt.core.carry import CarryBundle
from .test_modeled_immediate_match_frontier import _event, _quote
from .test_same_tick_feedback import reconcile
from .test_shared_owned_orders import OWNERS, double, fills, plan, wallets


@pytest.mark.parametrize("fix", [12, 13])
@pytest.mark.parametrize(
    "swap,reverse_payment,reverse_owners", list(product([False, True], repeat=3))
)
def test_partial_quotes_and_two_wallet_funding(
    fix, swap, reverse_payment, reverse_owners
):
    req = double()
    f = req.financial
    # Reverse the exchange source precedence but keep instrument identity.
    quotes = []
    for t, legs in [(8, (1, 1)), (12, (1, 2))]:
        for s in [1, 0] if swap else [0, 1]:
            quotes.append(
                replace(_quote(len(quotes) + 1, t, 1 - 2 * s, legs[s], 100), symbol=s)
            )
    book = replace(f.order_bundle, opportunities=tuple(quotes))
    events = [
        _event(501 + s, fix, "funding_entitlement", (0, s, 97), reference="100")
        for s in (0, 1)
    ]
    for s in [1, 0] if reverse_payment else [0, 1]:
        events.append(
            _event(
                501 + len(events),
                14,
                "funding_payment",
                (501 + s,),
                rate="0.01",
                received=15,
                causes=(501 + s,),
            )
        )
    req = replace(
        req,
        financial=replace(
            f, order_bundle=book, carry_bundle=CarryBundle(tuple(events))
        ),
    )
    out = reconcile(plan(req, OWNERS[::-1] if reverse_owners else OWNERS))
    assert sorted(
        (r.owner, r.report.economic_at, r.signed_lots, r.report.fees)
        for r in fills(out)
    ) == [
        ("a", 8, 1, ((1, 1),)),
        ("a", 12, 1, ((1, 1),)),
        ("b", 8, -1, ((0, 2),)),
        ("b", 12, -2, ((0, 2),)),
    ]
    assert out.received_lots(14) == {(0, 0, "net", "a"): 1, (0, 1, "net", "b"): -1}
    assert out.received_lots(15) == {(0, 0, "net", "a"): 2, (0, 1, "net", "b"): -3}
    debit, credit = (1, 1) if fix == 12 else (2, 3)
    assert sorted(
        (r.settlement, r.payment.amount_counts, r.payment.received_at)
        for r in out.funding
    ) == [(0, (("b", credit),), 15), (1, (("a", -debit),), 15)]
    left, right = 1000 - 4 + credit, 20000 - 2 - debit
    assert wallets(out) == {(0, 0): (left, 0), (0, 1): (right, 0)}
    assert out.physical.nav == left + 2 * right
