from dataclasses import replace
import pytest
from quantbt.core.carry import CarryBundle
from .test_shared_wallet_competition import competing
from .test_shared_owned_orders import plan, wallets, fills
from .test_same_tick_feedback import reconcile


@pytest.mark.parametrize("reverse", [True, False])
@pytest.mark.parametrize("at", [13, 15, 17])
@pytest.mark.parametrize(
    "a_rate,b_rate,credit1,credit0", [("0", "0", 0, 0), ("0.01", "0.02", -1, 2)]
)
def test_same_total_distinct_payment_wallets(
    a_rate, b_rate, credit1, credit0, at, reverse
):
    req = competing(500, 7, at, reverse).financial_request
    f = req.financial
    events = tuple(
        replace(e, rate=a_rate if e.payload == (501,) else b_rate)
        if e.kind == "funding_payment"
        else e
        for e in f.carry_bundle.events
    )
    owners = ((10, "a"), (20, "b"), (30, "c"))
    value = plan(
        replace(req, financial=replace(f, carry_bundle=CarryBundle(events))),
        owners[::-1] if reverse else owners,
    )
    out = reconcile(value)
    assert [r.report.fees for r in fills(out)] == [((1, 1),), ((0, 2),)]
    accept = at + 2 > 16 and credit0 == 2
    assert [r.report.kind for r in out.receipts if r.order_id == 30] == [
        "Accepted" if accept else "Rejected"
    ]
    assert out.physical.nav == 2 * 499 + 5
    assert wallets(out) == {
        (0, 0): (1 + credit0 - 2 * accept, 4 + 2 * accept),
        (0, 1): (498 + credit1, 1),
    }
