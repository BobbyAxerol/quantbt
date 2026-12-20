"""A split take-profit changes per-fill minimums and the lots at an intervening fixing."""

import pytest

from tests.algorithms_q12110.test_q12110_public import opportunity

from .test_modeled_immediate_match_frontier import _event
from .test_order_depth_cash_path import fee
from .test_same_tick_feedback import reconcile
from .test_shared_basis_competition import with_book
from .test_shared_owned_orders import BRACKETS, fills, plan, twins, wallets


@pytest.mark.parametrize("policy", ["fill", "trigger"])
@pytest.mark.parametrize("first", [1, 2, 3])
@pytest.mark.parametrize("fix", [16, 17, 18])
@pytest.mark.parametrize("minimum", [1, 3])
def test_split_profit_across_funding_and_delayed_receipts(policy, first, fix, minimum):
    quotes = [
        opportunity(1, 6, 5, price=92),
        opportunity(2, 10, 3, price=100),
        opportunity(3, 16, first, side=-1, price=110),
    ]
    if first < 3:
        quotes.append(opportunity(4, 17, 3 - first, side=-1, price=110))
    quotes.append(opportunity(5, 26, 9, side=-1, price=85))
    events = (
        _event(501, fix, "funding_entitlement", (0, 0, 97), reference="100"),
        _event(
            502, 30, "funding_payment", (501,), rate="0.01", received=37, causes=(501,)
        ),
    )
    value = plan(
        with_book(twins(policy), tuple(quotes), fee(1, minimum), events), BRACKETS[::-1]
    )
    result = (
        reconcile(value) if (first, fix, minimum) == (1, 17, 3) else value.simulate()
    )

    # Physical cost is (5*92 + 3*100)/8 = 95. A closes three and B closes three.
    expected = [("a", 5, 0), ("b", 3, 0), ("a", -first, 15 * first)]
    if first < 3:
        expected.append(("a", first - 3, 15 * (3 - first)))
    expected.append(("b", -3, -30))
    actual = fills(result)
    assert [
        (r.owner, r.signed_lots, r.physical_realized_count) for r in actual
    ] == expected
    for row in actual:
        (part,) = row.portions
        assert part.owner == row.owner
        assert part.fees == row.report.fees == ((1, minimum),)

    # The fixing leads any fill at that nanosecond, regardless of receipt.
    entitled = {16: 5, 17: 5 - first, 18: 2}[fix]
    (bill,) = result.funding
    assert bill.payment.entitled_lots == (("a", entitled), ("b", 3))
    assert bill.payment.amount_counts == (("a", -entitled), ("b", -3))
    assert bill.payment.received_at == 37
    for at, a, b in [
        (18, 5, 3),
        (19, 5 - first, 3),
        (20, 2, 3),
        (28, 2, 3),
        (29, 2, 0),
    ]:
        assert result.received_lots(at) == {
            (0, 0, "net", "a"): a,
            (0, 0, "net", "b"): b,
        }
    cash = 20000 + 45 - 30 - entitled - 3 - len(expected) * minimum
    assert wallets(result) == {(0, 1): (cash, 0)}
    assert result.physical.nav == cash + 2 * (100 - 95)
