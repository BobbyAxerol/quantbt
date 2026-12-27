"""GTC revision after a partial fill competes with maintenance for depth and cash."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from tests.algorithms_q12110.test_q12110_public import fills, reports
from tests.q12116.test_ag107_pool_depth import pool_request
from tests.q12116.test_hedge_order_lifecycle import hedge_positions, run_hedge
from tests.q12116.test_modeled_immediate_match_frontier import _command, _quote
from tests.q12116.test_oma_joint_funding_risk import _rows
from tests.q12116.test_oma_risk_recovery import cancel
from tests.q12116.test_physical_action_durable_receipts import _advance
from tests.q12116.test_physical_action_partial_cancel import _order_state
from tests.q12116.test_seeded_owner_priority import amend


def _case(action, delay, *, wallet=11000, depth=4, cut=40, feedback=3, follow=True):
    req = pool_request(
        depth, (200, 300), trader=wallet, mark=50, horizon=cut, feedback=feedback
    )
    f = req.financial
    o = f.order_bundle
    standing = _command(401, 11, 0, -1, 2, 65, reduce_only=True)
    edit = cancel(402, 401, 13) if action == "cancel" else amend(402, 401, 13, 2, 66)
    cmds = o.scheduled_commands[:2] + (standing,) + ((edit,) if cut >= 13 else ())
    quotes = o.opportunities[:2] + (_quote(60, 12, -1, 1, 65),) + o.opportunities[2:]
    if cut >= 18 and follow:
        quotes += (_quote(62, 18, -1, 1, 66),)
    profile = replace(o.profile, cancel_latency_ns=delay, amend_latency_ns=delay)
    o = replace(o, profile=profile, scheduled_commands=cmds, opportunities=quotes)
    return replace(req, financial=replace(f, order_bundle=o))


def _assert_cash(result, free, held):
    assert {
        r["account"]: (r["available"], r["reserved"])
        for r in _rows(result, "account.terminal_balances")
    } == {0: (free, held), 7: (200, 0), 8: (300, 0)}


def _check(result, action, delay, wallet, depth, feedback=3):
    # The first lot sold at t12 is irrevocable. The client edits the TOTAL
    # while its partial receipt is still on the way. At equal microstep,
    # cancel and amend take effect before execution on this quote route.
    amended = delay <= 1 and action == "amend"
    late = delay > 1
    # Cash after entries, first close and its fee. A live amended GTC
    # holds one lot at 66 plus one fee, not the original two lots.
    available = wallet - 200 - 3600 - (3500 if amended else 0) - (3600 if late else 0)
    ioc = min(4, depth - int(late), max(0, (available - 100) // 3500))
    expected = [(12, 401, 1, 1, 65)]
    if late:
        expected.append((14, 401, 1, 1, 65))
    if ioc:
        expected.append((14, 301, 0, ioc, 65))
    if amended:
        expected.append((18, 401, 2, 1, 66))
    assert [
        (
            r["economic_at"],
            r["order_id"],
            r["revision_id"],
            r["fill_delta_lots"],
            r["fill_price_ticks"],
        )
        for r in fills(result)
        if r["order_id"] in (401, 301)
    ] == expected
    updates = [
        r for r in reports(result) if r["command_id"] == 402 and r["report_kind"] != 3
    ]
    (update,) = updates
    assert (
        update["economic_at"],
        update["filled_count"],
        update["terminal_unfilled_count"],
    ) == (13 + delay, 1 + late, int(action == "cancel" and not late))
    assert (update["report_kind"], update["reason"]) == (
        (7, None)
        if action == "cancel"
        else (2, "ORDER_ALREADY_TERMINAL")
        if late
        else (9, None)
    )
    assert all(r["received_at"] == r["economic_at"] + feedback for r in reports(result))
    assert _order_state(result, 401) == (1 + late + amended, 0, "Terminal", "None")
    last = [r for r in reports(result) if r["order_id"] == 301][-1]
    assert (last["filled_count"], last["terminal_unfilled_count"]) == (ioc, 4 - ioc)
    assert _order_state(result, 301) == (ioc, 0, "Terminal", "None")
    fees = [100] * (2 + len(expected))
    assert [r["count"] for r in _rows(result, "account.fees")] == fees
    realized = sum(lots * (price - 100) * 100 for _, _, _, lots, price in expected)
    remaining = 10 - sum(r[3] for r in expected)
    assert hedge_positions(result) == {
        "long": (remaining, 100.0, realized),
        "short": (-6, 110.0, 0),
    }
    free = wallet + realized - sum(fees)
    _assert_cash(result, free, 0)
    nav = free + 500 - remaining * 5000 + 6 * 6000
    (pool,) = result.native.risk_summary()["actual"]["margin_pools"]
    assert pool["nav"] == pytest.approx(nav / 100)
    assert pool["maintenance_shortfall"] == pytest.approx(
        max(0, (remaining + 6) * 50 - nav) / 100
    )


@pytest.mark.parametrize("action", ["cancel", "amend"])
@pytest.mark.parametrize("delay", [0, 1, 2])
@pytest.mark.parametrize(
    "wallet,depth", [(10899, 4), (10900, 4), (10999, 4), (11000, 4), (11000, 1)]
)
def test_partial_gtc_edit_cannot_spend_a_lot_or_reserve_twice(
    action, delay, wallet, depth
):
    _check(
        run_hedge(_case(action, delay, wallet=wallet, depth=depth)),
        action,
        delay,
        wallet,
        depth,
    )


@pytest.mark.parametrize("action", ["cancel", "amend"])
@pytest.mark.parametrize("delay", [1, 2])
@pytest.mark.parametrize("cut", [12, 13, 14, 15, 17, 18])
def test_reconnect_around_partial_gtc_edit_and_maintenance(action, delay, cut):
    schema = "quantbt.partial.hedge.edit.v1"
    state = f"{action}-{delay}-{cut}".encode()
    full = _case(action, delay)
    prefix = _case(action, delay, cut=cut)
    with NativeFinancialStreamSessionV2(full) as uninterrupted:
        trace = _advance(uninterrupted)
        direct = uninterrupted.result(finalize=True)

    def resume(owner):
        owner.append(full, expected_generation=0)
        assert before + _advance(owner) == trace
        return owner.result(finalize=True)

    with NativeFinancialStreamSessionV2(prefix) as owner:
        before = _advance(owner)
        assert before == [t for t in trace if t <= cut]
        snapshot = owner.result()
        if cut < 14:
            _assert_cash(snapshot, 3600, 3600)
            assert _order_state(snapshot, 401)[:2] == (1, 1)
        elif delay == 1 and action == "amend" and cut < 18:
            _assert_cash(snapshot, 100, 3500)
            assert _order_state(snapshot, 401)[:2] == (1, 1)
        else:
            _assert_cash(snapshot, 0 if delay == 2 else 100, 0)
        packet = owner.checkpoint(caller_schema=schema, caller_state=state)
        warm = resume(owner)
    restored, caller = NativeFinancialStreamSessionV2.restore(
        prefix, packet, caller_schema=schema, expected_sha256=sha256(packet).hexdigest()
    )
    with restored:
        assert caller == state
        cold = resume(restored)
    assert reports(direct) == reports(warm) == reports(cold)
    for page in ("account.cash_postings", "account.position_postings", "account.fees"):
        assert _rows(direct, page) == _rows(warm, page) == _rows(cold, page)
    for result in (direct, warm, cold):
        _check(result, action, delay, 11000, 4)


@pytest.mark.parametrize("feedback", [0, 3, 10])
@pytest.mark.parametrize("delay", [0, 1])
def test_future_quote_cannot_change_an_earlier_execution_even_if_feedback_is_late(
    feedback, delay
):
    # The only difference is the t18 bid. Both requests run past all receipts.
    matched = run_hedge(_case("amend", delay, feedback=feedback))
    waiting = run_hedge(_case("amend", delay, feedback=feedback, follow=False))
    _check(matched, "amend", delay, 11000, 4, feedback)
    assert reports(waiting) == [
        row for row in reports(matched) if row["economic_at"] < 18
    ]
    assert _order_state(waiting, 401)[:2] == (1, 1)
    _assert_cash(waiting, 100, 3500)
    assert [r["count"] for r in _rows(waiting, "account.fees")] == [100] * 4
    assert hedge_positions(waiting) == {
        "long": (8, 100.0, -7000),
        "short": (-6, 110.0, 0),
    }
