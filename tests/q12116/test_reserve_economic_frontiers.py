"""Exact counts at physical and delegated capital limits."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.alpha_portfolio._capital import (
    CapitalController,
    CapitalIntent,
    OrderCapitalReceipt,
)
from quantbt.core.order_execution import OrderExecutionFee
from tests.test_mac_p10_capital import _apply, _resources

from .test_modeled_immediate_match_frontier import _command, _quote
from .test_oma_ordinary_margin import gross
from .test_oma_risk_recovery import cancel
from .test_shared_owned_orders import fills, plan, wallets


@pytest.mark.parametrize("scale", (1, 10, 100))
@pytest.mark.parametrize("gap", (-1, 0, 1))
@pytest.mark.parametrize("release", (False, True))
def test_partial_gtc_fee_hold_and_competing_owner(scale, gap, release):
    # A filled slice, a possible remaining slice and a new owner each
    # require one fee. Cancel removes only the remaining slice and its fee.
    lots = (7 if release else 10) * scale
    charges = 2 if release else 3
    cash = 20 * lots + charges * 2 + gap
    orders = [_command(10, 1, 0, 1, 6 * scale, 100)]
    owners = [(10, "a"), (20, "b")]
    if release:
        orders.append(cancel(30, 10, 8))
        owners.append((30, "a"))
    orders.append(_command(20, 13, 0, 1, 4 * scale, 100))
    quotes = (_quote(1, 6, 1, 3 * scale, 100), _quote(2, 19, 1, 7 * scale, 100))
    fee = OrderExecutionFee(
        currency=1, basis="quote_notional", rate="0", minimum_count=2
    )
    base = gross(tuple(orders), quotes, fees=(fee,))
    f = replace(base.financial, opening_balances=((0, 1, (cash, 0, 0, 0, 0, 0, 0)),))
    result = plan(replace(base, financial=f), tuple(owners)).simulate()
    expected = [("a", 3 * scale)]
    if not release:
        expected.append(("a", 3 * scale))
    if gap >= 0:
        expected.append(("b", 4 * scale))
    assert [(r.owner, r.signed_lots) for r in fills(result)] == expected
    assert [r.report.fees for r in fills(result)] == [((1, 2),)] * len(expected)
    assert wallets(result) == {(0, 1): (cash - 2 * len(expected), 0)}
    assert result.physical.nav == cash - 2 * len(expected)
    assert [r.report.kind for r in result.receipts if r.owner == "b"][0] == (
        "Accepted" if gap >= 0 else "Rejected"
    )


@pytest.mark.parametrize("base", (10, 2**53 - 1, 2**53, 2**53 + 1, 2**60))
@pytest.mark.parametrize("gap", (-1, 0, 1))
@pytest.mark.parametrize("allow_partial", (False, True))
def test_one_minor_unit_cannot_disappear_across_restore(base, gap, allow_partial):
    controller = CapitalController(("A", "B"), 2 * base + 4)
    for owner in ("A", "B"):
        _apply(controller, CapitalIntent("grant" + owner, "grant", owner, base + 2))
    first = CapitalIntent("a", "reserve", "A", base, order_id=10)
    second = CapitalIntent(
        "b", "reserve", "B", base, order_id=11, allow_partial=allow_partial
    )
    funds = 2 * base + gap
    resources = _resources(2, available=funds, headroom=funds)
    answers = controller.apply(
        (second, first), resources=resources, expected_version=controller.view().version
    )
    accepted = base if gap >= 0 else base - 1 if allow_partial else 0
    assert [d.accepted_count for d in answers] == [base, accepted]
    partial = OrderCapitalReceipt(1, "A", 10, "partial", 1, base - 1)
    controller.observe_order_receipt(partial)
    saved = controller.checkpoint()
    cold = CapitalController.restore(saved, expected_sha256=sha256(saved).hexdigest())
    for current in (controller, cold):
        current.observe_order_receipt(partial)
        assert current.checkpoint() == saved
        current.observe_order_receipt(
            OrderCapitalReceipt(2, "A", 10, "canceled", 0, base - 1)
        )
        assert dict(current.view().holds) == ({("B", 11): accepted} if accepted else {})
    assert cold.checkpoint() == controller.checkpoint()
