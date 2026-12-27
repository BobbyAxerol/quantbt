"""A delayed funding report neither releases nor prolongs a working GTC commitment."""

from dataclasses import replace

import pytest

from tests.algorithms_q12110.test_q12110_public import reports
from tests.liquidity_q12109.test_public_depth import place

from . import test_working_venue_funding as w


def request(side, fix, cancel, horizon):
    # Start with 310 long / 290 short. A fixing on ten lots leaves 300.
    data = w.funded(side, fix, 0, horizon).financial
    book = data.order_bundle
    opening = book.scheduled_commands[0]
    commands = (
        opening,
        place(12, cancel, action="cancel", order_id=10),
        w._command(11, 17, 0, side, 3, 100),
    )
    commands = tuple(
        sorted(
            (c for c in commands if c.available_at <= horizon),
            key=lambda c: c.available_at,
        )
    )
    quotes = book.opportunities
    if horizon >= 19:
        quotes += (w._quote(2, 19, side, 3, 100),)
    return w.FinancialExecutionRequestV1(
        financial=replace(
            data,
            order_bundle=replace(
                book,
                scheduled_commands=commands,
                opportunities=quotes,
            ),
        )
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("fix", [9, 11])
@pytest.mark.parametrize("cancel", [16, 18])
def test_release_must_precede_competing_admission(side, fix, cancel):
    full = request(side, fix, cancel, 30)
    payment = full.financial.carry_bundle.events[1]
    assert (payment.economic_at, payment.received_at) == (13, 21)
    cash = 300 - side * 2 * int(fix > 10)
    # Both commands take 2 ns to reach the venue. The quote is live at
    # t19 only, so a cancel sent at t18 cannot remove order 10 in time.
    profile = full.financial.order_bundle.profile
    assert (
        profile.submit_latency_ns,
        profile.cancel_latency_ns,
        profile.feedback_latency_ns,
    ) == (2, 2, 3)
    live = cancel + 2 > 19
    required = (12 + 3 + 2 * int(live)) * 20
    allowed = cash >= required
    expected = [(10, 100, 2)] + ([(11, 100, 3)] if allowed else [])
    if live:
        assert not allowed
        expected.append((10, 100, 2))
    qty = 12 + 3 * int(allowed) + 2 * int(live)
    direct = w._simulate(full)
    results = [direct]
    if cash == 300:
        results.append(w.restore(request(side, fix, cancel, 14), full))
    for out in results:
        messages = reports(out)
        (ack,) = [r for r in messages if r["command_id"] == 12]
        assert (ack["economic_at"], ack["received_at"]) == (cancel + 2, cancel + 5)
        assert [
            (r["economic_at"], r["received_at"])
            for r in messages
            if r["report_kind"] == 3
        ] == [(10, 13)] + [(19, 22)] * (len(expected) - 1)
        assert reports(direct) == messages
        assert w.fills(out) == expected
        assert w.balances(out)[0, 1][:2] == (cash, 0)
        assert out.nav == cash
        assert [(r["order_id"], r["working"]) for r in w.orders(out)] == [
            (10, 0),
            (11, 0),
        ]
        (unit,) = out.native.risk_summary()["actual"]["units"]
        assert unit["position_lots"] == [[0, side * qty]]
        assert (unit["initial_margin"], unit["maintenance_margin"]) == (
            20 * qty,
            5 * qty,
        )
        denied = [
            r
            for r in reports(out)
            if r["order_id"] == 11
            and r["reason"]
            == "order risk initial deficit requires a nonreversing risk reduction"
        ]
        assert len(denied) == int(not allowed)
