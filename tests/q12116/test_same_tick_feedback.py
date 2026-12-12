"""Adversarial cuts around matching, protection and account mandates."""

from contextlib import ExitStack
from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.core.carry import CarryBundle
from tests.algorithms_q12110.test_q12110_public import reports
from .test_modeled_immediate_match_frontier import _event
from .test_native_maintenance_price_grid import _simulate
from .test_order_funding_collisions import trial
from .test_shared_capital_pressure import (
    PAGES,
    Stream,
    rows,
    scenario,
    check_book,
    amend,
)
from .test_shared_owned_orders import BRACKETS, fills, plan, twins, wallets


def replay(request):
    """Chain cold resumes, including consecutive callbacks at the same ns."""
    times = []
    with ExitStack() as stack:
        session = stack.enter_context(Stream(request))
        while (view := session.advance_orders()) is not None:
            times.append(view.received_at)
            session.submit_orders(())
            caller = f"{len(times)}/{times[-1]}".encode()
            packet = session.checkpoint(caller_schema="ties.v1", caller_state=caller)
            stack.close()
            cold, state = Stream.restore(
                request,
                packet,
                expected_sha256=sha256(packet).hexdigest(),
                caller_schema="ties.v1",
            )
            session = stack.enter_context(cold)
            assert state == caller
        assert len(times) > 1 and times == sorted(times)
        return session.result(finalize=True)


def reconcile(value):
    warm = value.simulate()
    out = value.reconcile(
        replay(value.financial_request), expected_plan_identity=value.identity
    )
    assert out.receipts == warm.receipts
    assert out.funding == warm.funding
    assert wallets(out) == wallets(warm)
    assert out.physical.native.risk_summary() == warm.physical.native.risk_summary()
    for page in PAGES:
        assert rows(out, page) == rows(warm, page)
    return out


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("pay", [19, 20, 21])
@pytest.mark.parametrize("fix", [12, 13])
def test_payment_vs_maintenance_and_forced_partial(side, pay, fix):
    # Ten lots after the second quote. Before payment NAV is one above MM.
    cash = 211 + (100 - 20 * side) // 2
    base = scenario(side, cash, fix=fix)
    req = base.financial_request
    first, bill, *rest = req.financial.carry_bundle.events
    carry = CarryBundle(
        (first, replace(bill, economic_at=pay, available_at=pay), *rest)
    )
    value = replace(
        base,
        financial_request=replace(
            req, financial=replace(req.financial, carry_bundle=carry)
        ),
    )
    out = reconcile(value)
    eligible = (3, 0, 0) if fix == 12 else (4, 4, 2)
    closed = 4 if pay <= 20 else 0
    check_book(
        out,
        side,
        cash,
        [(10, 3), (10, 1), (20, 4), (40, 2)],
        eligible,
        closed,
        payment_at=pay,
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("arrival", [11, 12, 13])
@pytest.mark.parametrize("action", ["amend", "cancel"])
def test_quote_fixing_and_command_arrival(side, arrival, action):
    # The profile delays cancels by two ticks and amendments by zero.
    cash = 280
    if action == "cancel":
        value = scenario(side, cash, cancel_at=arrival - 2, fix=12)
    else:
        base = scenario(side, cash, fix=12)
        req = base.financial_request
        book = req.financial.order_bundle
        a, b, _, c = book.scheduled_commands
        book = replace(book, scheduled_commands=(a, b, c, amend(30, 10, arrival, 4)))
        value = replace(
            base,
            financial_request=replace(
                req, financial=replace(req.financial, order_bundle=book)
            ),
        )
    out = reconcile(value)
    a_lots = (
        int(action == "amend") if arrival <= 12 else (1 if action == "cancel" else 2)
    )
    c_lots = min(2, 3 - a_lots)
    entries = [(10, 3)] + ([(10, a_lots)] if a_lots else []) + [(20, 4), (40, c_lots)]
    reserve = (2 - c_lots) * (1 if side == 1 else 2)
    check_book(out, side, cash, entries, (3, 0, 0), 0, reserve=reserve)


@pytest.mark.parametrize("oco", ["trigger", "fill"])
@pytest.mark.parametrize(
    "fix,eligible", [(16, (5, 3)), (17, (3, 3)), (26, (3, 3)), (27, (3, 0))]
)
def test_two_brackets_fixing_before_tp_and_stop(oco, fix, eligible):
    req = twins(oco)
    events = (
        _event(501, fix, "funding_entitlement", (0, 0, 97), reference="100"),
        _event(
            502, 28, "funding_payment", (501,), rate="0.01", received=29, causes=(501,)
        ),
    )
    req = replace(
        req, financial=replace(req.financial, carry_bundle=CarryBundle(events))
    )
    out = reconcile(plan(req, BRACKETS[::-1]))
    assert [(f.owner, f.signed_lots) for f in fills(out)] == [
        ("a", 5),
        ("b", 3),
        ("a", -2),
        ("b", -3),
    ]
    (bill,) = out.funding
    assert bill.payment.entitled_lots == tuple(zip("ab", eligible, strict=True))
    assert bill.payment.amount_counts == tuple(
        zip("ab", (-n for n in eligible), strict=True)
    )
    assert sum(out.received_lots(28).values()) == 6
    assert sum(out.received_lots(29).values()) == 3
    assert wallets(out) == {(0, 1): (20000 + 2 * 10 - 3 * 15 - sum(eligible), 0)}


@pytest.mark.parametrize("partial", [1, 3, 4])
@pytest.mark.parametrize("pay", [11, 12, 13])
def test_trailing_retry_reversal_vs_payment_receipt(partial, pay):
    req = trial(partial=partial, fix=9)
    first, bill = req.financial.carry_bundle.events
    carry = CarryBundle(
        (first, replace(bill, economic_at=pay, available_at=pay, received_at=15))
    )
    req = replace(req, financial=replace(req.financial, carry_bundle=carry))
    warm = _simulate(req)
    cold = replay(req)
    assert reports(warm) == reports(cold)
    for page in PAGES:
        assert (
            warm.financial_audit_page(page, 0)["rows"]
            == cold.financial_audit_page(page, 0)["rows"]
        )
    (payment,) = cold.financial_audit_page("carry.funding_payments", 0)["rows"]
    remaining = 5 - partial
    assert payment["amount"] == -remaining
    assert [
        (r["economic_at"], r["received_at"], r["fill_delta_lots"])
        for r in reports(cold)
        if r["fill_delta_lots"]
    ] == [(4, 7, 5), (8, 11, partial), (12, 15, remaining)]
    assert cold.nav == 20000 + 4 * partial + remaining - remaining
