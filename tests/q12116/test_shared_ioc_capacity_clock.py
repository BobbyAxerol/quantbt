"""Netted IOC across two markets. Admission uses actual cash, sizing sees receipts."""

from dataclasses import replace

import pytest

from quantbt.alpha_portfolio import NettedTargetBatchV1
from quantbt.core.carry import CarryEvent
from tests.test_mac_p11_joint import _opportunity, _qualified_request
from .test_shared_netting import PX, book_rows, fill_rows, market, request, run


def execute(cash, when, *, volume=7, charge=0, reverse=False):
    def target(at, a, b):
        return NettedTargetBatchV1(
            decision_at=at,
            reference_received_at=at - 1,
            expires_at=at + 7,
            reference_ticks=PX,
            limit_ticks=PX,
            targets=(("A", a), ("B", b)),
        )

    # Four lots offset internally, ten compete externally on each market.
    pair = (market(0, target(3, 14, -4)), market(1, target(when, 6, 4)))
    events = ()
    if charge:
        events = (
            CarryEvent(
                601,
                "funding_entitlement",
                (0, 0, volume),
                9,
                9,
                701,
                0,
                reference="100",
            ),
            CarryEvent(
                602,
                "funding_payment",
                (601,),
                10,
                10,
                701,
                1,
                rate="0.01" if charge > 0 else "-0.01",
                received_at=22,
                causes=(601,),
            ),
        )
    req = request(cash=cash, liquidity=volume, fee=1, carry=events)
    b = req.financial.order_bundle
    last = replace(
        _opportunity(2, at=when + 1, symbol=1, side=1, price=PX, lots=10),
        maximum_age_ns=2,
    )
    req = _qualified_request(
        replace(
            req.financial,
            order_bundle=replace(b, opportunities=(b.opportunities[0], last)),
        )
    )
    actor, result = run(req, pair[::-1] if reverse else pair)
    return actor, result, actor.financial_attribution(result)


@pytest.mark.parametrize("volume", [1, 7, 10])
@pytest.mark.parametrize("when", [3, 12])
@pytest.mark.parametrize("gap", [-1, 0, 1])
@pytest.mark.parametrize("charge", [-1, 0, 1])
def test_second_ioc_admission_at_shared_capital_frontier(volume, when, gap, charge):
    # At t3 reserve both requested quantities. By t12 only actual lots
    # still need IM. The t10 payment has posted even if t22 is in the future.
    first = 201 if when == 3 else 20 * volume + 1 + volume * charge
    cash = first + 201 + gap
    actor, result, proof = execute(
        cash, when, volume=volume, charge=charge, reverse=gap == 0
    )
    second = 10 if gap >= 0 else 0
    expected = [(200000, 5, volume, 100)]
    if second:
        expected.append((200002, when + 2, 10, 100))
    assert fill_rows(result) == expected
    assert actor.outstanding_target_times == {0: (), 1: ()}
    assert {k: v.lots for k, v in actor.accounts[0].items()} == {
        "A": 4 + volume,
        "B": -4,
    }
    assert {k: v.lots for k, v in actor.accounts[1].items()} == (
        {"A": 6, "B": 4} if second else {"A": 0, "B": 0}
    )
    assert actor.internal_transfers[0][0].lots == 4
    fees = 1 + bool(second)
    assert sum(r["count"] for r in book_rows(result, "account.fees")) == fees
    assert (
        sum(
            v.quote_fee_counts
            for owners in actor.accounts.values()
            for v in owners.values()
        )
        == fees
    )
    assert not proof[1].funding
    if charge:
        (bill,) = proof[0].funding
        assert (bill.fixing_at, bill.economic_at, bill.received_at) == (9, 10, 22)
        assert bill.entitled_lots == (("A", 4 + volume), ("B", -4))
        assert bill.amount_counts == (("A", -(4 + volume) * charge), ("B", 4 * charge))
    else:
        assert not proof[0].funding
    assert result.nav == cash - fees - volume * charge
    (unit,) = result.native.risk_summary()["actual"]["units"]
    assert unit["initial_margin"] == 20 * (volume + second)


@pytest.mark.parametrize("cash", [200, 201, 341, 342, 401, 402])
def test_joint_commitments_and_released_ioc_capacity(cash):
    together = execute(cash, 3)
    later = execute(cash, 12, reverse=True)
    first = [(200000, 5, 7, 100)] if cash >= 201 else []
    for (actor, result, _), at, threshold in ((together, 5, 402), (later, 14, 342)):
        expected = first + ([(200002, at, 10, 100)] if cash >= threshold else [])
        assert fill_rows(result) == expected
        assert result.nav == cash - len(expected)
        assert actor.accounts[0]["B"].lots == -4
    # Moving the second order also moves its acceptance/rejection in the
    # global report sequence. Only that earlier report changes the fill ID.
    if first:
        (concurrent,) = together[0].fill_allocations[0]
        (staged,) = later[0].fill_allocations[0]
        assert (concurrent.report_id, staged.report_id) == (3, 2)
        assert concurrent == replace(staged, report_id=3)
    else:
        assert not together[0].fill_allocations[0] and not later[0].fill_allocations[0]
