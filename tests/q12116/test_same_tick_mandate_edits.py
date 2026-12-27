"""At a fixed timestamp, move only the effective response across the fill."""

from dataclasses import replace

import pytest
from tests.algorithms_q12110.test_q12110_public import reports

from .test_business_response_stream_frontier import cancel_request
from .test_maintenance_business_ack import maintenance_response_request
from .test_manual_exit_before_maintenance import compare_restart, rows
from .test_modeled_amend_business_ack import amendment_request
from .test_modeled_immediate_match_frontier import _command, _fills, _quote
from .test_native_maintenance_price_grid import _simulate


def with_orders(req, **changes):
    f = req.financial
    return replace(
        req, financial=replace(f, order_bundle=replace(f.order_bundle, **changes))
    )


def touch(cross, action, accepted, early, horizon=24):
    step = 0 if early else 6
    if action == "amend":
        return amendment_request(
            horizon,
            cross,
            case="accepted" if accepted else "rejected",
            response_changes={"microstep": 3},
            same_time_quote=step,
        )
    req = cancel_request(horizon, cross, accepted)
    b = req.financial.order_bundle
    plan = b.business_response_plan
    (reply,) = plan.responses
    quotes = b.opportunities
    if horizon >= 16:
        quotes += (_quote(99, 16, -1, 1, 49, microstep=step),)
    return with_orders(
        req,
        business_response_plan=replace(plan, responses=(replace(reply, microstep=3),)),
        opportunities=quotes,
    )


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("action", ["amend", "cancel"])
@pytest.mark.parametrize("accepted", [False, True])
@pytest.mark.parametrize("early", [False, True])
@pytest.mark.parametrize("cut", [15, 16, 18, 19])
def test_edit_touch_at_effective_tick(cross, action, accepted, early, cut):
    req = touch(cross, action, accepted, early)
    out = _simulate(req)
    trades = [(11, 50)]
    if action == "amend":
        trades.append((14, 49))
    if early or not accepted:
        trades.append((16, 49))
    elif action == "amend":
        trades.append((18, 53))
    assert _fills(out)[2:] == [(103, 0, t, -1, str(px)) for t, px in trades]
    realized = sum(px - 100 for _, px in trades)
    wallet = next(
        row
        for row in rows(out, "account.terminal_balances")
        if (row["account"], row["currency"]) == (0, 1)
    )
    assert (wallet["available"], wallet["reserved"]) == (
        177 + realized - len(trades),
        0,
    )
    assert [
        r["received_at"]
        for r in reports(out)
        if r["order_id"] == 103 and r["fill_delta_lots"]
    ] == [t + 3 for t, _ in trades]
    compare_restart(touch(cross, action, accepted, early, cut), req, out)


def simultaneous(cross, demand, early, horizon=18, *, withdrawn=False):
    req = maintenance_response_request(
        horizon, cross, response_changes={"microstep": 4}
    )
    b = req.financial.order_bundle
    # Both orders can use the bid at 60. The manual order is admitted at
    # t12. Until it finishes it excludes a same-instrument liquidation.
    cmd = _command(301, 10, 0, -1, demand, 60, reduce_only=True)
    quotes = tuple(q for q in b.opportunities if q.available_at != 13)
    if horizon >= 13:
        quotes += (
            _quote(93, 13, -1, demand, 60, microstep=0 if early else 7),
            _quote(94, 13, -1, 1, 49, microstep=8 if withdrawn else 3),
        )
    return with_orders(
        req, scheduled_commands=(*b.scheduled_commands, cmd), opportunities=quotes
    )


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("demand", [1, 2, 3, 4])
@pytest.mark.parametrize("early", [False, True])
@pytest.mark.parametrize("cut", [12, 13, 15, 16])
def test_mandate_ack_and_manual_fill_on_same_tick(cross, demand, early, cut):
    req = simultaneous(cross, demand, early)
    out = _simulate(req)
    forced = int(early and demand <= (1 if cross else 2))
    expected = [(301, 0, 13, -demand, "60")]
    if forced:
        expected.append((103, 0, 13, -1, "49"))
    assert _fills(out)[2:] == expected
    wallet = next(
        row
        for row in rows(out, "account.terminal_balances")
        if (row["account"], row["currency"]) == (0, 1)
    )
    assert (wallet["available"], wallet["reserved"]) == (
        176 - 40 * demand - 52 * forced,
        0,
    )
    assert (
        "MAINTENANCE_MANDATE_CHANGED" in out.native.order_execution.report_reasons
    ) == (not forced)
    assert {r["received_at"] for r in reports(out) if r["order_id"] == 103} == {16}
    compare_restart(simultaneous(cross, demand, early, cut), req, out)


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("early", [False, True])
@pytest.mark.parametrize("cut", [12, 13, 16])
def test_quote_replaced_before_queued_match_or_after_ioc(cross, early, cut):
    # If late, bid 60 at step 7 is withdrawn at 8 before its queued match.
    # If early, bid 49 at step 8 cannot revive an expired IOC at step 5.
    req = simultaneous(cross, 1, early, withdrawn=True)
    out = _simulate(req)
    assert _fills(out)[2:] == ([(301, 0, 13, -1, "60")] if early else [])
    wallet = next(
        r
        for r in rows(out, "account.terminal_balances")
        if (r["account"], r["currency"]) == (0, 1)
    )
    assert wallet["available"] + wallet["reserved"] == 177 - 41 * int(early)
    assert wallet["reserved"] == (0 if early else 41)
    compare_restart(simultaneous(cross, 1, early, cut, withdrawn=True), req, out)
