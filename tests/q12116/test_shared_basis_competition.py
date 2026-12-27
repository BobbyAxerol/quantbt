"""Physical average cost and account holds under different owner entry prices."""

from dataclasses import replace
from fractions import Fraction

import pytest

from quantbt.core.carry import CarryBundle
from tests.algorithms_q12110.test_q12110_public import opportunity

from .test_modeled_immediate_match_frontier import _event
from .test_order_depth_cash_path import fee
from .test_same_tick_feedback import reconcile
from .test_shared_capital_pressure import reserved_after, rows, scenario
from .test_shared_owned_orders import BRACKETS, fills, plan, twins, wallets


def with_book(req, quotes, charge=None, events=None):
    root = req.financial
    book = root.order_bundle
    (binding,) = book.instruments
    if charge is not None:
        binding = replace(binding, maker_fees=(charge,), taker_fees=(charge,))
    return replace(
        req,
        financial=replace(
            root,
            order_bundle=replace(book, instruments=(binding,), opportunities=quotes),
            carry_bundle=root.carry_bundle if events is None else CarryBundle(events),
        ),
    )


@pytest.mark.parametrize("policy", ["fill", "trigger"])
@pytest.mark.parametrize("first", [1, 2, 4])
@pytest.mark.parametrize("fix", [16, 17, 26, 27])
@pytest.mark.parametrize("charge", [1, 2])
def test_two_owner_oco_exits_settle_on_one_physical_basis(policy, first, fix, charge):
    # A buys 5 at 92, B buys 3 at 100. The only physical basis is 95.
    quotes = (
        opportunity(1, 6, 5, price=92),
        opportunity(2, 10, 3),
        opportunity(3, 16, first, side=-1, price=110),
        opportunity(4, 26, 9, side=-1, price=85),
    )
    events = (
        _event(501, fix, "funding_entitlement", (0, 0, 97), reference="100"),
        _event(
            502, 28, "funding_payment", (501,), rate="0.01", received=32, causes=(501,)
        ),
    )
    value = plan(
        with_book(twins(policy), quotes, fee(1, charge), events), BRACKETS[::-1]
    )
    out = reconcile(value) if fix == 17 and first == 2 else value.simulate()
    assert [
        (r.owner, r.signed_lots, r.physical_realized_count) for r in fills(out)
    ] == [("a", 5, 0), ("b", 3, 0), ("a", -first, first * 15), ("b", -3, -30)]
    assert [
        p["after_average_entry"] for p in rows(out, "account.position_postings")
    ] == [92, 95, 95, 95]
    (bill,) = out.funding
    a = 5 - int(fix > 16) * first
    b = 3 * int(fix <= 26)
    assert bill.payment.entitled_lots == (("a", a), ("b", b))
    assert bill.payment.amount_counts == (("a", -a), ("b", -b))
    balance = 20000 + 15 * first - 30 - a - b - 4 * charge
    assert wallets(out) == {(0, 1): (balance, 0)}
    assert out.physical.nav == balance + (5 - first) * 5
    for cutoff, lots in [
        (9, (5, 0)),
        (13, (5, 3)),
        (18, (5, 3)),
        (19, (5 - first, 3)),
        (28, (5 - first, 3)),
        (29, (5 - first, 0)),
    ]:
        assert out.received_lots(cutoff) == {
            (0, 0, "net", k): v for k, v in zip("ab", lots, strict=True)
        }


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("depth", [1, 3, 4, 7])
@pytest.mark.parametrize("gap", [-1, 0, 1])
@pytest.mark.parametrize("fix", [12, 13])
def test_three_owners_amend_then_funding_crosses_maintenance(side, depth, gap, fix):
    # First 3 improve by 10. Last 7 trade at 100. A one-unit deficit
    # mandates an IOC. Equality keeps all three owners in the position.
    mark = 100 - 20 * side
    bill = 3 if fix == 12 else 10
    cash = 170 + 10 + bill + mark // 2 + gap
    value = scenario(side, cash, depth=depth, fix=fix)
    req = value.financial_request
    first, *tail = req.financial.order_bundle.opportunities
    value = replace(
        value,
        financial_request=with_book(
            req, (replace(first, price_ticks=100 - 10 * side), *tail)
        ),
    )
    out = reconcile(value) if gap < 0 and depth == 3 else value.simulate()
    closed = min(depth, 5) if gap < 0 else 0
    assert [(t.order_id, t.signed_lots) for t in fills(out)] == [
        (10, 3 * side),
        (10, side),
        (20, 4 * side),
        (40, 2 * side),
    ] + ([(50, -closed * side)] if closed else [])
    pos = rows(out, "account.position_postings")
    assert pos[3]["after_average_entry"] == 100 - 3 * side
    assert pos[-1]["after_realized_native_count"] == -closed * 17
    assert [reserved_after(out, t) for t in (3, 6, 8, 11, 12, 20)] == [
        (1 if side > 0 else 2) * n for n in (9, 6, 5, 7, 0, 0)
    ]
    assert sum(x for _, x in out.funding[0].payment.amount_counts) == -bill
    charge = round(Fraction(mark * closed, 100))
    balance = cash - 10 - bill - closed * 17 - charge
    assert wallets(out) == {(0, 1): (balance, 0)}
    assert out.physical.nav == balance - 17 * (10 - closed)
    (units,) = out.physical.native.risk_summary()["actual"]["units"]
    assert units["maintenance_margin"] == pytest.approx(mark * (10 - closed) / 20)
    qa = 4 * closed // 10
    qab = 8 * closed // 10
    for cutoff, qty in [
        (24, (4, 4, 2)),
        (25, (4 - qa, 4 - qab + qa, 2 - closed + qab)),
    ]:
        assert out.received_lots(cutoff) == {
            (0, 0, "net", k): v * side for k, v in zip("abc", qty, strict=True)
        }
