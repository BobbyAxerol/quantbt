"""Report collateral in a common unit while spending from the correct wallet."""

from dataclasses import replace

import pytest

from .test_modeled_immediate_match_frontier import _command
from .test_same_tick_feedback import reconcile
from .test_shared_capital_pressure import rows
from .test_shared_owned_orders import double, fills, plan, wallets


def competing(a, b, at, reverse):
    root = double()
    financial = root.financial
    book = financial.order_bundle
    extra = _command(30, at, 0, -1, 1, 100)
    extra = replace(extra, command=replace(extra.command, symbol=1))
    book = replace(
        book,
        scheduled_commands=(*book.scheduled_commands, extra),
        opportunities=tuple(replace(q, lots=1) for q in book.opportunities),
    )
    opening = ((0, 0, (b, 0, 0, 0, 0, 0, 0)), (0, 1, (a, 0, 0, 0, 0, 0, 0)))
    req = replace(
        root, financial=replace(financial, order_bundle=book, opening_balances=opening)
    )
    owners = ((10, "a"), (20, "b"), (30, "c"))
    return plan(req, owners[::-1] if reverse else owners)


def check(out, a, b, accepted):
    assert [(r.owner, r.signed_lots, r.report.fees) for r in fills(out)] == [
        ("a", 1, ((1, 1),)),
        ("b", -1, ((0, 2),)),
    ]
    assert [(r.settlement, r.payment.amount_counts) for r in out.funding] == [
        (1, (("a", -1),)),
        (0, (("b", 1), ("c", 0))),
    ]
    assert [r.report.kind for r in out.receipts if r.order_id == 30] == [
        "Accepted" if accepted else "Rejected"
    ]
    held = 4 + int(accepted) * 2
    assert wallets(out) == {(0, 0): (b - 1 - held, held), (0, 1): (a - 3, 1)}
    nav = 2 * (a - 2) + b - 1
    assert out.physical.nav == nav
    (unit,) = out.physical.native.risk_summary()["actual"]["units"]
    assert (unit["initial_margin"], unit["maintenance_margin"]) == (60, 15)
    cash = {
        (0, "Available"): b,
        (1, "Available"): a,
        (0, "Reserved"): 0,
        (1, "Reserved"): 0,
    }
    for p in rows(out, "account.cash_postings"):
        key = p["currency"], p["bucket"]
        assert cash[key] == p["before_count"]
        cash[key] = p["after_count"]
        assert cash[key] >= 0
    assert cash == {
        (0, "Available"): b - 1 - held,
        (1, "Available"): a - 3,
        (0, "Reserved"): held,
        (1, "Reserved"): 1,
    }


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("b", [6, 7, 8])
@pytest.mark.parametrize("at", [11, 13, 15, 19])
def test_late_funding_credit_cannot_be_spent_by_another_wallet(b, at, reverse):
    # 6 reserved or paid in wallet B. Its funding credit is economic at
    # 16 and received at 20. Wallet A alone could cover the entire IM.
    value = competing(500, b, at, reverse)
    accepted = b + int(at + 2 > 16) >= 8
    check(
        reconcile(value) if at == 15 and b == 7 else value.simulate(), 500, b, accepted
    )


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("a", [35, 55])
@pytest.mark.parametrize("gap", [-1, 0, 1])
def test_cash_spendability_and_joint_initial_margin_are_distinct(reverse, a, gap):
    # Total IM after candidate = 2*40 + 80. Costs already posted
    # (including funding) = 5. Projected fees A/B/C = 2/2/2.
    b = 171 - 2 * a + gap
    value = competing(a, b, 15, reverse)
    check(reconcile(value) if gap == 0 else value.simulate(), a, b, gap >= 0)
