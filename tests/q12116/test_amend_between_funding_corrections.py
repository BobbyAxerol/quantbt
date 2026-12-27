"""An amended close between two funding corrections cannot resize the fixing."""

from dataclasses import replace

import pytest

from quantbt.core.carry import CarryBundle
from tests.q12116.test_modeled_immediate_match_frontier import _event
from tests.q12116.test_order_funding_collisions import compound, restart
from tests.q12116.test_owner_receipt_rights import dynamic
from tests.q12116.test_shared_owned_orders import fills, wallets


def _request(side, total, cut):
    base = compound(side=side, fix=15, at=15, cut=cut, total=total, correction=False)
    events = (
        _event(501, 15, "funding_entitlement", (0, 0, 97), reference="100"),
        _event(502, 16, "funding_payment", (501,), rate="0.01", causes=(501,)),
        replace(
            _event(503, 17, "funding_correction", (502,), rate="-0.01", causes=(502,)),
            revision=1,
        ),
        replace(
            _event(
                504,
                23,
                "funding_correction",
                (502,),
                rate="0.02",
                received=26,
                causes=(502, 503),
            ),
            revision=2,
        ),
    )
    bundle = CarryBundle(tuple(e for e in events if e.available_at <= cut))
    return replace(base, financial=replace(base.financial, carry_bundle=bundle))


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("total", [2, 3, 5])
@pytest.mark.parametrize("cut", [17, 18, 21, 22, 23, 25, 26])
def test_amend_and_fill_between_corrections(side, total, cut):
    full = _request(side, total, 60)
    value = replace(dynamic(side, 10, total, 2), financial_request=full)
    warm = value.simulate()
    restored = restart(_request(side, total, cut), full)
    cold = value.reconcile(restored, expected_plan_identity=value.identity)
    assert warm.receipts == cold.receipts
    assert warm.funding == cold.funding
    (amend,) = [r.report for r in cold.receipts if r.report.kind == "Amended"]
    assert 17 < amend.economic_at < 22
    assert amend.working == total - 1
    # The first reduction at 15 follows the fixing. The second at 22
    # precedes revision 2, but both owners retain their original lots.
    n = min(2, total - 1)
    assert [(r.report.economic_at, r.signed_lots) for r in fills(cold)] == [
        (6, 2 * side),
        (14, 3 * side),
        (14, 3 * side),
        (15, -side),
        (22, -n * side),
    ]
    (bill,) = cold.funding
    assert (bill.payment.revision, bill.payment.received_at) == (2, 26)
    assert bill.payment.entitled_lots == (("a", 5 * side), ("b", 3 * side))
    assert bill.payment.amount_counts == (("a", -10 * side), ("b", -6 * side))
    assert cold.received_lots(24)[0, 0, "net", "a"] == 4 * side
    assert cold.received_lots(25)[0, 0, "net", "a"] == (4 - n) * side
    assert wallets(warm) == wallets(cold) == {(0, 1): (20000 - (9 + n) - 16 * side, 0)}
