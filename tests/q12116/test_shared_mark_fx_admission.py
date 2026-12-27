"""A GTC in one wallet competes for risk capital with another wallet's UPL."""

from dataclasses import replace

import pytest

from quantbt.core.carry import CarryBundle

from .test_modeled_immediate_match_frontier import _command, _event, _quote
from .test_same_tick_feedback import reconcile
from .test_shared_owned_orders import double, fills, plan, wallets


def scenario(mark, fx, ma, fa, *, age=100, credit=52, reverse=False, send_quote=False):
    req = double()
    f = req.financial
    book = f.order_bundle
    extra = _command(30, 23, 0, -1, 2, 100)
    extra = replace(extra, command=replace(extra.command, symbol=1))
    quotes = book.opportunities
    if send_quote:
        quotes = (*quotes, replace(_quote(3, 30, -1, 2, 100), symbol=1))
    book = replace(
        book, scheduled_commands=(*book.scheduled_commands, extra), opportunities=quotes
    )
    opening = ((0, 0, (credit, 0, 0, 0, 0, 0, 0)), (0, 1, (70, 0, 0, 0, 0, 0, 0)))
    events = (
        *f.carry_bundle.events,
        replace(
            _event(510, 18, "mark", (0, age), reference=str(mark), received=40),
            available_at=ma,
            revision=2,
        ),
        replace(
            _event(511, 19, "fx", (1, 100), reference=str(fx), received=41),
            available_at=fa,
            revision=2,
        ),
    )
    req = replace(
        req,
        financial=replace(
            f,
            opening_balances=opening,
            order_bundle=book,
            carry_bundle=CarryBundle(
                tuple(sorted(events, key=lambda e: e.available_at))
            ),
        ),
    )
    owners = ((10, "a"), (20, "b"), (30, "c"))
    return plan(req, owners[::-1] if reverse else owners)


@pytest.mark.parametrize("mark", [90, 100, 110])
@pytest.mark.parametrize("fx", [1, 3])
@pytest.mark.parametrize("ma", [24, 26])
@pytest.mark.parametrize("fa", [24, 26])
def test_mark_and_fx_resolve_separately_at_third_owner_admission(mark, fx, ma, fa):
    value = scenario(mark, fx, ma, fa)
    out = value.simulate()
    seen = mark if ma < 25 else 100
    index = fx if fa < 25 else 2
    nav = (67 + 2 * (seen - 100)) * index + 53
    required = (2 * seen * index + 500) / 5 + 2
    accept = nav >= required
    assert [r.report.kind for r in out.receipts if r.order_id == 30] == [
        "Accepted" if accept else "Rejected"
    ]
    assert [(r.owner, r.signed_lots) for r in fills(out)] == [("a", 2), ("b", -3)]
    assert wallets(out) == {(0, 0): (53 - 4 * accept, 4 * accept), (0, 1): (67, 0)}
    assert out.physical.nav == (67 + 2 * (mark - 100)) * fx + 53


@pytest.mark.parametrize("kind", ["fx", "mark"])
@pytest.mark.parametrize("deadline", [24, 25, 26, 29, 30, 31])
@pytest.mark.parametrize("reverse", [False, True])
def test_stale_sibling_wallet_cannot_finance_order_or_later_fill(
    kind, deadline, reverse
):
    # t18 and t19 are observation times. Both prices become usable at t24
    # and reach the client only after the t25 admission and t30 match.
    value = scenario(
        110, 3, 24, 24, age=deadline - 18 if kind == "mark" else 100, send_quote=True
    )
    req = value.financial_request
    f = req.financial
    events = list(f.carry_bundle.events)
    if kind == "fx":
        events[-1] = replace(events[-1], payload=(1, deadline - 19))
    events.append(
        replace(
            _event(
                520,
                45,
                kind,
                (int(kind == "fx"), 100),
                reference="100" if kind == "mark" else "2",
                received=50,
            ),
            revision=3,
        )
    )
    request = replace(
        req, financial=replace(f, carry_bundle=CarryBundle(tuple(events)))
    )
    owners = ((10, "a"), (20, "b"), (30, "c"))
    bound = plan(request, owners[::-1] if reverse else owners)
    out = reconcile(bound) if reverse else bound.simulate()
    expected = (
        ["Rejected"]
        if deadline < 25
        else ["Accepted", "Canceled"]
        if deadline < 30
        else ["Accepted", "Filled"]
    )
    assert [r.report.kind for r in out.receipts if r.order_id == 30] == expected
    assert wallets(out) == {(0, 0): (53 - 2 * (deadline >= 30), 0), (0, 1): (67, 0)}
    assert out.physical.nav == (254 if kind == "mark" else 227) - 2 * (deadline >= 30)


@pytest.mark.parametrize("credit", [46, 47, 48])
@pytest.mark.parametrize("mark,fx", [(90, 1), (100, 2), (110, 3)])
def test_gtc_reserve_cannot_guarantee_a_future_fill(mark, fx, credit):
    # Two lots can be split into two minimum charges of 2. A single
    # fill costs 2. Actual risk is reassessed before the print.
    value = scenario(mark, fx, 26, 26, credit=credit, send_quote=True)
    out = reconcile(value)
    nav = (67 + 2 * (mark - 100)) * fx + credit + 1
    valid = nav - 2 >= (2 * mark * fx + 500) / 5
    filled = credit >= 47 and valid
    expected = (
        ["Rejected"]
        if credit < 47
        else ["Accepted", "Filled" if filled else "Canceled"]
    )
    assert [r.report.kind for r in out.receipts if r.order_id == 30] == expected
    assert wallets(out) == {(0, 0): (credit + 1 - 2 * filled, 0), (0, 1): (67, 0)}
    assert out.physical.nav == nav - 2 * filled
