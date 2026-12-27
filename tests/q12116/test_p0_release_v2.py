"""received_release_v2, hand table sealed before the policy existed. a owns 5, b owns 3 lots, entry/mark/price 100.

Order 10 of a reduces. Submit takes 2, feedback 3. Quotes: 2 lots at t6, then `second` at t20, then 9 lots at t30.
v2 must return (highest requested total - filled) once the order is finished by its own fill or amend receipt (working 0),
strictly after the client received it. Rows: place lots, amend (sent, total, latency), second quotes, receipt t, lots returned.
"""
from dataclasses import replace

import pytest

from quantbt.alpha_portfolio import SharedNettingV1
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.outcome_source import OutcomeInvalid
from tests.q12116.test_modeled_immediate_match_frontier import _command, _quote
from tests.q12116.test_oma_ordinary_margin import gross

ROWS = {
    # 5 -> 4 accepted at 4, fills 2 + 2, last receipt 23
    "amended_then_filled": (5, (4, 4, 0), (5,), 23, 1),
    # same end, but the amend was still pending during the first fill (effective 10)
    "amend_pending_during_first_fill": (5, (4, 4, 6), (5,), 23, 1),
    # 5 -> 2 when exactly 2 are filled: the Amended receipt (7, received 10) ends the order
    "amended_to_filled_total": (5, (7, 2, 0), (5,), 10, 3),
    # 3 -> 5 sent at 15, effective 25; the order completes 3 at 20 and the amend is refused. 5 were requested, 3 used.
    "increase_overtaken_by_completion": (3, (15, 5, 10), (5,), 23, 2),
}
NOTHING = {
    "amend_below_filled_refused": (5, (7, 1, 0), (5,), 23),   # order goes on to 5
    "decrease_overtaken_by_completion": (5, (14, 4, 10), (5,), 23),   # order fills 5 before the amend
}


def build(side, place, amend, second, at, size, *, policy="received_release_v2", mode="incremental", owner="a"):
    first = _command(10, 1, 0, -side, place, 100, reduce_only=True)
    sent, total, latency = amend
    change = replace(first, command=type(first.command)(
        command_id=15, action="amend", order_id=10, revision_id=2, demand_unit="lots", demand_count=total),
        event_id=10_015, source_id=20_015, economic_at=sent, available_at=sent, received_at=sent)
    rows = tuple(sorted((first, change, _command(30, at, 0, -side, size, 100, reduce_only=True)), key=lambda r: r.available_at))
    quotes = (_quote(1, 6, -side, 2, 100), *(_quote(2 + i, 20, -side, q, 100) for i, q in enumerate(second)), _quote(9, 30, -side, 9, 100))
    f = gross(rows, quotes, opening_lots=8 * side).financial
    book = replace(f.order_bundle, profile=replace(f.order_bundle.profile, amend_latency_ns=latency, report_mode=mode))
    return SharedNettingV1.from_orders(
        financial_request=FinancialExecutionRequestV1(financial=replace(f, order_bundle=book)),
        command_owners=((10, "a"), (15, "a"), (30, owner)), opening_splits=((0, 0, "a", 5 * side), (0, 0, "b", 3 * side)),
        reduction_policy=policy)


@pytest.mark.parametrize("side", (1, -1))
@pytest.mark.parametrize("mode", ("incremental", "cumulative"))
@pytest.mark.parametrize("name", ROWS)
def test_finished_order_returns_unused_lots_once(name, side, mode):
    place, amend, second, received, free = ROWS[name]
    plan = build(side, place, amend, second, received + 1, free, mode=mode)
    out = plan.simulate()
    assert sum(r.signed_lots for r in out.receipts if r.order_id == 10) == -side * (5 - free)
    assert sum(r.signed_lots for r in out.receipts if r.order_id == 30) == -side * free
    assert out.received_lots(60) == {(0, 0, "net", "a"): 0, (0, 0, "net", "b"): 3 * side}
    assert plan.reconcile(out.physical, expected_plan_identity=plan.identity).receipts == out.receipts


@pytest.mark.parametrize("side", (1, -1))
@pytest.mark.parametrize("change", ("same_tick", "one_more", "v1", "older"))
@pytest.mark.parametrize("name", ROWS)
def test_no_early_excess_or_old_policy_release(name, side, change):
    place, amend, second, received, free = ROWS[name]
    policy = {"v1": "received_release_v1", "older": "received_fills_v1"}.get(change, "received_release_v2")
    plan = build(side, place, amend, second, received + (change != "same_tick"), free + (change == "one_more"), policy=policy)
    with pytest.raises(OutcomeInvalid, match="insufficient received"):
        plan.simulate()


@pytest.mark.parametrize("side", (1, -1))
@pytest.mark.parametrize("name", NOTHING)
def test_fully_used_request_returns_nothing(name, side):
    place, amend, second, received = NOTHING[name]
    with pytest.raises(OutcomeInvalid, match="insufficient received"):
        build(side, place, amend, second, received + 1, 1).simulate()


@pytest.mark.parametrize("side", (1, -1))
def test_returned_lots_stay_with_their_owner(side):
    with pytest.raises(OutcomeInvalid, match="insufficient received"):
        build(side, *ROWS["amended_then_filled"][:3], 24, 4, owner="b").simulate()


def test_policy_changes_the_plan_identity():
    row = ROWS["amended_then_filled"]
    assert len({build(1, *row[:3], 24, 1, policy=p).identity for p in ("received_fills_v1", "received_release_v1", "received_release_v2")}) == 3


def sweep(side, size, *, at=21, policy="received_release_v2"):
    """Two lots sweep two levels at t3 (two fills, one clock, received t6). An increase to 4 sent at t2 lands at t12, too late.
    a asked for 4 in total and used 2: one lot was never requested, two come back. So 3 are free from t7."""
    from quantbt.core.liquidity_execution import LiquidityExecutionBundle, LiquidityExecutionProfile
    from tests.q12116.test_p0_ioc_depth_refund import snapshot

    plan = build(side, 2, (2, 4, 10), (5,), at, size, policy=policy)
    f = plan.financial_request.financial
    book = f.order_bundle
    rows = tuple(replace(r, command=replace(r.command, price_ticks=95 if side > 0 else 105, tif="ioc" if r.command.order_id == 30 else "gtc"))
                 if r.command.action == "place" else r for r in book.scheduled_commands)
    book = replace(book, scheduled_commands=rows, opportunities=(), liquidity_bundle=LiquidityExecutionBundle(
        events=(snapshot(1, 1, side, [(100, 1), (100 - side, 1)]), snapshot(2, 20, side, [(100, 9)])),
        profile=LiquidityExecutionProfile(revision=1, model_id=1, fidelity="synthetic", maximum_age_ns=100, maximum_levels=10)))
    return replace(plan, financial_request=FinancialExecutionRequestV1(financial=replace(f, order_bundle=book)))


@pytest.mark.parametrize("side", (1, -1))
def test_two_fills_with_one_clock_release_only_once(side):
    out = sweep(side, 3).simulate()
    first = [r for r in out.receipts if r.order_id == 10 and r.signed_lots]
    assert [(r.signed_lots, r.report.received_at, r.report.working) for r in first] == [(-side, 6, 1), (-side, 6, 0)]
    assert out.received_lots(60) == {(0, 0, "net", "a"): 0, (0, 0, "net", "b"): 3 * side}
    for change in ({"size": 4}, {"size": 3, "at": 6}, {"size": 3, "policy": "received_release_v1"}):
        with pytest.raises(OutcomeInvalid, match="insufficient received"):
            sweep(side, **change).simulate()
    sweep(side, 1, policy="received_release_v1").simulate()


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("at,size", [(13, 3), (14, 3), (15, 3), (15, 4)])
@pytest.mark.parametrize("latency", [5, 6, 7])
def test_two_owners_after_cancel(side, mode, at, size, latency):
    from quantbt import QuantBTEndpoint
    from tests.algorithms_q12110.test_q12110_public import reports
    from tests.q12116.test_oma_risk_recovery import cancel
    from tests.q12116.test_shared_owned_orders import wallets

    # A places five, fills two at t6. Amend to four arrives t9/10/11.
    # Cancel arrives t11. B requests its three lots independently.
    req = build(side, 5, (4, 4, latency), (6,), at, size, mode=mode).financial_request
    book = req.financial.order_bundle
    extra = (cancel(20, 10, 9), _command(25, 12, 0, -side, 3, 100, reduce_only=True))
    rows = sorted((*book.scheduled_commands, *extra), key=lambda r: r.available_at)
    req = replace(req, financial=replace(req.financial, order_bundle=replace(book, scheduled_commands=tuple(rows))))
    plan = SharedNettingV1.from_orders(
        financial_request=req,
        command_owners=((10, "a"), (15, "a"), (20, "a"), (25, "b"), (30, "a")),
        opening_splits=((0, 0, "a", 5 * side), (0, 0, "b", 3 * side)),
        reduction_policy="received_release_v2",
    )
    # The native profile permits one pending action. A cancel submitted at t9
    # fails if amend is still in flight, even if it would arrive after amend.
    physical = QuantBTEndpoint.event_driven(
        input_mode="orders", backend="rust", profile="audit", accounting_backend="native_currency_v1",
    ).simulate(financial_request=req)
    cancel_report, = [r for r in reports(physical) if r["command_id"] == 20]
    assert (cancel_report["economic_at"], cancel_report["received_at"]) == (11, 14)
    assert cancel_report["report_kind"] == (2 if latency > 5 else 7)
    if latency > 5:
        assert cancel_report["reason"] == "ORDER_ACTION_ALREADY_PENDING"
    if latency > 5 or at <= 14 or size > 3:
        with pytest.raises(OutcomeInvalid, match="insufficient received"):
            plan.reconcile(physical, expected_plan_identity=plan.identity)
        return
    result = plan.simulate()
    ack, = [x.report for x in result.receipts if x.report.kind == "Canceled"]
    assert (ack.economic_at, ack.received_at, ack.filled) == (11, 14, 2)
    assert result.received_lots(22) == {(0, 0, "net", owner): 3 * side for owner in "ab"}
    assert result.received_lots(23) == {(0, 0, "net", owner): 0 for owner in "ab"}
    assert wallets(result) == {(0, 1): (20000, 0)}
    assert plan.reconcile(physical, expected_plan_identity=plan.identity).receipts == result.receipts


def _competing_exit_plan(side, mode, depth, at):
    # A closes two, then amends to two. B already has three lots queued.
    p = build(side, 5, (7, 2, 0), (depth,), at, 3, mode=mode)
    req = p.financial_request
    f = req.financial
    b = f.order_bundle
    peer = _command(20, 4, 0, -side, 3, 100, reduce_only=True)
    rows = sorted((*b.scheduled_commands, peer), key=lambda r: r.available_at)
    req = replace(req, financial=replace(f, order_bundle=replace(b, scheduled_commands=tuple(rows))))
    return SharedNettingV1.from_orders(
        financial_request=req,
        command_owners=((10, "a"), (20, "b"), (15, "a"), (30, "a")),
        opening_splits=p.opening_splits,
        reduction_policy="received_release_v2",
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("depth", range(1, 8))
def test_amend_to_filled_releases_only_to_its_owner_behind_older_exit(side, mode, depth):
    from .test_shared_owned_orders import wallets

    with pytest.raises(OutcomeInvalid, match="insufficient received"):
        _competing_exit_plan(side, mode, depth, 10).simulate()
    p = _competing_exit_plan(side, mode, depth, 11)
    result = p.simulate()

    def expected(a, b):
        return {(0, 0, "net", "a"): a * side, (0, 0, "net", "b"): b * side}

    assert result.received_lots(8) == expected(5, 3)
    assert result.received_lots(9) == result.received_lots(22) == expected(3, 3)
    assert (
        result.received_lots(23)
        == result.received_lots(32)
        == expected(3 - min(3, max(0, depth - 3)), max(0, 3 - depth))
    )
    assert result.received_lots(33) == expected(0, 0)
    assert wallets(result) == {(0, 1): (20000, 0)}


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("cut", [6, 7, 9, 10, 11, 20, 22, 23])
def test_competing_exit_restore_during_amend_to_filled(side, mode, cut):
    from hashlib import sha256
    from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
    from .test_shared_owned_orders import wallets
    from .test_physical_action_durable_receipts import _advance

    p = _competing_exit_plan(side, mode, 4, 11)
    req = p.financial_request
    f = req.financial
    b = f.order_bundle
    prefix = replace(
        req,
        financial=replace(
            f,
            as_of=cut,
            risk_request=replace(f.risk_request, frame=replace(f.risk_request.frame, as_of=cut)),
            order_bundle=replace(
                b,
                scheduled_commands=tuple(x for x in b.scheduled_commands if x.received_at <= cut),
                opportunities=tuple(x for x in b.opportunities if x.received_at <= cut),
            ),
        ),
    )
    schema = "quantbt.test.p0.receipt.v2"
    with NativeFinancialStreamSessionV2(prefix) as s:
        _advance(s)
        packet = s.checkpoint(caller_schema=schema, caller_state=p.identity.encode())
    s, owner = NativeFinancialStreamSessionV2.restore(
        prefix, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema=schema
    )
    with s:
        s.append(req, expected_generation=0)
        _advance(s)
        got = p.reconcile(s.result(finalize=True), expected_plan_identity=owner.decode())
    ref = p.simulate()
    assert got.receipts == ref.receipts and wallets(got) == wallets(ref)
