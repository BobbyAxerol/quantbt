"""A failed upward revision cannot displace a partially filled hedge exit."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_hedge import hedge_order_sides
from tests.algorithms_q12110.test_q12110_public import fills, orders, reports
from tests.q12116.test_ag107_pool_depth import pool_request
from tests.q12116.test_hedge_order_lifecycle import hedge_positions, run_hedge
from tests.q12116.test_hedge_pool_amend_reconnect import _assert_cash
from tests.q12116.test_modeled_immediate_match_frontier import _command, _quote
from tests.q12116.test_oma_joint_funding_risk import _rows
from tests.q12116.test_physical_action_durable_receipts import _advance
from tests.q12116.test_physical_action_partial_cancel import _order_state
from tests.q12116.test_seeded_owner_priority import amend


def _case(
    total, *, price=65, wallet=14600, depth=4, cut=40, delay=0, second=400, short=100
):
    req = pool_request(
        depth, (200, 300), trader=wallet, mark=30, horizon=cut, feedback=3
    )
    f = req.financial
    o = f.order_bundle
    entry = _command(401, 11, 0, -1, 2, 65, reduce_only=True)
    peer = _command(second, 12, 0, -1, 1, 65, reduce_only=True)
    cmds = o.scheduled_commands[:2] + (entry, peer)
    if total and cut >= 13:
        cmds += (amend(402, 401, 13, total, price),)
    quotes = o.opportunities[:2] + (_quote(60, 12, -1, 1, 65),) + o.opportunities[2:]
    if cut >= 19:
        quotes += (_quote(62, 19, -1, 4, 66),)
    profile = replace(o.profile, amend_latency_ns=delay)
    o = replace(o, profile=profile, scheduled_commands=cmds, opportunities=quotes)
    first, other, *rest = o.scheduled_commands
    q1, q2, *later = o.opportunities
    o = replace(
        o,
        scheduled_commands=(
            first,
            replace(other, command=replace(other.command, price_ticks=short)),
            *rest,
        ),
        opportunities=(q1, replace(q2, price_ticks=short), *later),
    )
    marker = hedge_order_sides(
        account=0,
        symbol=0,
        started_at=0,
        sides=(
            (101, "long"),
            (102, "short"),
            (401, "long"),
            (301, "long"),
            (second, "long"),
        ),
    )
    c = replace(f.carry_bundle, events=(marker,) + f.carry_bundle.events[1:])
    return replace(req, financial=replace(f, order_bundle=o, carry_bundle=c))


def _edit_report(result):
    (update,) = (
        r for r in reports(result) if r["command_id"] == 402 and r["report_kind"] != 3
    )
    return update


def _assert_rejected(result, delay):
    update = _edit_report(result)
    assert (update["report_kind"], update["reason"]) == (
        2,
        "INSUFFICIENT_NATIVE_CURRENCY",
    )
    assert (update["revision_id"], update["filled_count"], update["working_count"]) == (
        1,
        1,
        1,
    )
    assert (update["economic_at"], update["received_at"]) == (13 + delay, 16 + delay)
    (parent,) = (r for r in orders(result) if r["order_id"] == 401)
    assert (parent["revision_id"], parent["price_ticks"], parent["accepted_total"]) == (
        1,
        65,
        2,
    )


def _book(result, wallet, depth, second, short):
    # 10 long, 6 short. Two entry fees and three GTC fills cost 500.
    # A one-lot opportunity must go to the original parent even when
    # the later order has a numerically smaller ID. The peer waits for 66.
    first = [(401, 12, 1, 65), (401, 14, 1, 65)]
    if depth == 1:
        first.append((second, 19, 1, 66))
    else:
        first.append((second, 14, 1, 65))
    free = wallet - 500 - 3 * 3500
    equity = free + 500 - 7 * 7000 + 6 * (short - 30) * 100
    deficit = equity < (7 + 6) * 30
    ioc = min(max(0, depth - 2), 4, (free - 100) // 3500) if deficit else 0
    if ioc:
        first.append((301, 14, ioc, 65))
    actual = [
        (r["order_id"], r["economic_at"], r["fill_delta_lots"], r["fill_price_ticks"])
        for r in fills(result)
        if r["order_id"] not in (101, 102)
    ]
    assert actual == first
    assert _order_state(result, 401) == (2, 0, "Terminal", "None")
    assert _order_state(result, second) == (1, 0, "Terminal", "None")
    fees = [100] * (2 + len(first))
    assert [r["count"] for r in _rows(result, "account.fees")] == fees
    realized = sum((px - 100) * 100 * q for _, _, q, px in first)
    cash = wallet + realized - sum(fees)
    _assert_cash(result, cash, 0)
    assert hedge_positions(result) == {
        "long": (7 - ioc, 100.0, realized),
        "short": (-6, float(short), 0),
    }
    (pool,) = result.native.risk_summary()["actual"]["margin_pools"]
    nav = cash + 500 - (7 - ioc) * 7000 + 6 * (short - 30) * 100
    assert pool["nav"] == pytest.approx(nav / 100)
    assert pool["maintenance_shortfall"] == pytest.approx(
        max(0, (13 - ioc) * 30 - nav) / 100
    )


@pytest.mark.parametrize("price", [64, 65, 66])
@pytest.mark.parametrize("delta", [-1, 0, 1])
def test_amend_reserves_for_separate_fills_and_keeps_original_on_rejection(
    price, delta
):
    # One lot already sold, one peer lot at 65, two revised leaves.
    # Each remaining lot could fill separately and charge the minimum.
    required = 2 * 100 + 3600 + 3600 + 2 * ((100 - price) * 100 + 100)
    wallet = required + delta
    result = run_hedge(_case(3, price=price, wallet=wallet, cut=13))
    if delta < 0:
        _assert_rejected(result, 0)
        _assert_cash(result, wallet - 3800 - 7200, 7200)
        control = run_hedge(_case(None, wallet=wallet, cut=13))
        assert orders(result) == orders(control)
    else:
        edit = _edit_report(result)
        assert (edit["report_kind"], edit["revision_id"], edit["working_count"]) == (
            9,
            2,
            2,
        )
        _assert_cash(result, delta, required - 3800)


@pytest.mark.parametrize("delay", [0, 1])
@pytest.mark.parametrize("second", [400, 405])
@pytest.mark.parametrize("depth", [1, 2, 4])
@pytest.mark.parametrize("wallet,short", [(14599, 100), (14600, 100), (14600, 110)])
def test_rejected_increase_preserves_priority_and_only_free_liquidity_reaches_ioc(
    delay, second, depth, wallet, short
):
    kw = dict(delay=delay, second=second, depth=depth, wallet=wallet, short=short)
    result = run_hedge(_case(4, **kw))
    control = run_hedge(_case(None, **kw))
    _assert_rejected(result, delay)
    for book in (control, result):
        _book(book, wallet, depth, second, short)
    for page in ("account.cash_postings", "account.position_postings", "account.fees"):
        assert _rows(result, page) == _rows(control, page)


@pytest.mark.parametrize("depth", [1, 4])
@pytest.mark.parametrize("cut", [12, 13, 14, 15, 16, 17])
def test_reconnect_keeps_pending_and_rejected_revisions_distinct(cut, depth):
    schema = "quantbt.rejected.partial-amend.v1"
    full = _case(4, delay=1, depth=depth)
    prefix = _case(4, delay=1, depth=depth, cut=cut)
    with NativeFinancialStreamSessionV2(full) as owner:
        trace = _advance(owner)
        direct = owner.result(finalize=True)

    def resume(session):
        session.append(full, expected_generation=0)
        assert before + _advance(session) == trace
        return session.result(finalize=True)

    with NativeFinancialStreamSessionV2(prefix) as session:
        before = _advance(session)
        assert before == [t for t in trace if t <= cut]
        snap = session.result()
        (parent,) = (r for r in orders(snap) if r["order_id"] == 401)
        assert parent["revision_id"] == 1
        assert parent["pending_command_id"] == (402 if cut == 13 else None)
        if cut < 14:
            _assert_cash(snap, 3600, 7200)
        else:
            _assert_rejected(snap, 1)
            _assert_cash(snap, 3600 if depth == 1 else 0, 3600 if depth == 1 else 0)
        packet = session.checkpoint(caller_schema=schema, caller_state=b"pending-edit")
        warm = resume(session)
    detached, caller = NativeFinancialStreamSessionV2.restore(
        prefix, packet, caller_schema=schema, expected_sha256=sha256(packet).hexdigest()
    )
    with detached:
        assert caller == b"pending-edit"
        cold = resume(detached)
    assert reports(direct) == reports(warm) == reports(cold)
    for out in (direct, warm, cold):
        _assert_rejected(out, 1)
        _book(out, 14600, depth, 400, 100)
