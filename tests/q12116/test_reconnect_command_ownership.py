"""Submission identity, reservation custody and report binding across retries."""

from dataclasses import replace

import pytest

from quantbt.core.order_execution import OrderExecutionCommand
from tests.algorithms_q12110.test_q12110_public import balances, commands, reports
from tests.orders_q12108 import test_public_recorded_reports as rec


def run(rows, *, delay=4, fills=()):
    orders = tuple(rec.scheduled(cmd, i, at) for i, (at, cmd) in enumerate(rows, 1))
    req = rec.request(commands=orders, reports=fills)
    b = req.order_bundle
    return rec.endpoint().simulate(
        financial_request=replace(
            req,
            order_bundle=replace(
                b,
                profile=replace(
                    b.profile,
                    submit_latency_ns=delay,
                    amend_latency_ns=4,
                    cancel_latency_ns=4,
                ),
            ),
        )
    )


@pytest.mark.parametrize("at", [1, 2, 5, 6, 7, 11, 18])
@pytest.mark.parametrize("action", ["same", "new", "conflict", "reused"])
@pytest.mark.parametrize("completed", [False, True])
def test_place_retry_cannot_acquire_another_tasks_inventory(at, action, completed):
    place = rec.place()
    other = {
        "same": place,
        "new": replace(place, order_id=11, task_id=11, command_id=20),
        "reused": replace(place, task_id=11, command_id=20, demand_count=1),
        "conflict": replace(place, demand_count=1),
    }[action]
    fills = (
        (rec.report(100, 10, 3, operation=rec.fact(500, 10, 3)),) if completed else ()
    )
    rows = ((1, place), (at, other))
    if action == "conflict":
        with pytest.raises(ValueError, match="(?i)duplicate|conflict"):
            run(rows, fills=fills)
        return
    out = run(rows, fills=fills)
    extra = int(action == "new")
    assert len(commands(out)) == 1 + (action != "same")
    assert out.native.order_execution.order_count == 1 + extra
    assert out.native.order_execution.original_fill_count == int(completed)
    assert balances(out)[0, 0][:2] == (
        97000 - 3000 * extra,
        3000 * (1 - int(completed) + extra),
    )
    assert balances(out).get((0, 1), (0,))[0] == 300 * int(completed)
    assert out.nav == 1000
    if action == "reused":
        (rejected,) = [r for r in reports(out) if r["command_id"] == 20]
        assert rejected["reason"] == "ORDER_ID_ALREADY_USED"
        assert rejected["task_id"] is None
        assert not rejected["accepted_count"] and not rejected["filled_count"]


@pytest.mark.parametrize("at", [2, 4, 6])
@pytest.mark.parametrize("action", ["amend", "cancel"])
@pytest.mark.parametrize("retry", [False, True])
def test_unknown_target_rejection_does_not_inherit_a_future_place(at, action, retry):
    edit = OrderExecutionCommand(
        command_id=25,
        order_id=10,
        action=action,
        **(
            dict(revision_id=2, demand_unit="lots", demand_count=1)
            if action == "amend"
            else {}
        ),
    )
    rows = [(1, edit), (at, rec.place())]
    if retry:
        rows.append((9, edit))
    out = run(
        rows, delay=0, fills=(rec.report(100, 11, 1, operation=rec.fact(1000, 11)),)
    )
    assert len(commands(out)) == 2
    assert balances(out)[0, 0][:2] == (97000, 2000)
    assert balances(out)[0, 1][:2] == (100, 0)
    (rejected,) = [r for r in reports(out) if r["command_id"] == 25]
    assert (rejected["economic_at"], rejected["reason"]) == (5, "UNKNOWN_ORDER")
    assert rejected["task_id"] is None
    assert not rejected["accepted_count"] and not rejected["working_count"]


@pytest.mark.parametrize("mode", ["cumulative", "incremental"])
@pytest.mark.parametrize("change", ["fee", "report", "time", "identity", "same"])
def test_replayed_source_detail_requires_the_original_money_and_clocks(mode, change):
    row = rec.report(
        100, 10, 1, mode=mode, operation=rec.fact(1000, 10, fees=((0, 3, 777),))
    )
    retry = replace(row, event_id=21, source_id=220)
    if change == "fee":
        retry = replace(retry, operation=replace(row.operation, fees=((0, 4, 777),)))
    elif change == "time":
        retry = replace(retry, received_at=13)
    elif change == "identity":
        retry = replace(retry, operation=replace(row.operation, operation_id=1001))
    elif change == "report":
        retry = replace(retry, report_id=102)
    req = rec.request(mode=mode, reports=(row, retry))
    if change == "same":
        native = rec.endpoint().simulate(financial_request=req).native
    else:
        with pytest.raises(ValueError) as err:
            rec.endpoint().simulate(financial_request=req)
        native = err.value.quantbt_financial_partial
    assert native.order_execution.original_fill_count == 1
    assert rec.balances(native)[0, 1][0] == 100
    assert sum(rec.balances(native)[0, 0][:2]) == 98997


@pytest.mark.parametrize("mode", ["cumulative", "incremental"])
@pytest.mark.parametrize("first", [13, 14, 16, 18, 28])
@pytest.mark.parametrize("retry_at", [13, 15, 20])
def test_delayed_trade_does_not_leak_through_a_later_cancel(mode, first, retry_at):
    r1 = rec.report(
        100,
        10,
        1,
        mode=mode,
        operation=rec.fact(500, 10, fees=((0, 5, 99),)),
        received=first,
    )
    r2 = rec.report(
        101,
        11,
        2 if mode == "cumulative" else 1,
        mode=mode,
        operation=rec.fact(501, 11, fees=((0, 5, 99),)),
        received=14,
    )
    cancel = OrderExecutionCommand(command_id=30, action="cancel", order_id=10)
    req = rec.request(
        lots=5,
        mode=mode,
        reports=(r1, r2),
        commands=(
            rec.scheduled(rec.place(5)),
            rec.scheduled(cancel, 2, 12),
            rec.scheduled(cancel, 3, retry_at),
        ),
        decisions=(9, 12, 15, 20, 30),
    )
    times = set()

    class Observer:
        def on_order_event(self, ctx):
            at = ctx.received_at
            times.add(at)
            view = ctx.observations
            ids = view.received_report_ids.reshape(-1, 6)
            valid = view.received_report_quantities_valid.reshape(-1, 5)
            qty = view.received_report_quantities.reshape(-1, 5)
            expected = {1: (5, 0, 5, 0, 0)}
            if at >= first:
                expected[2] = (5, 1, 4, 0, 1)
            if at >= 14:
                expected[3] = (5, 2, 3, 0, 2) if at >= first else None
            if at >= 18:
                expected[4] = (5, 2, 0, 3, 2) if at >= first else None
            assert sorted(ids[:, 0]) == sorted(expected)
            for row, flags, counts in zip(ids, valid, qty, strict=True):
                values = expected[row[0]]
                assert flags.tolist() == [values is not None] * 5
                assert tuple(counts) == (values or (0,) * 5)
            known = int(at >= first) + int(at >= 14)
            release = 2990 if at >= 18 else 0
            assert [
                ctx.known_balance_count(0, c, b) for c in (0, 1) for b in (0, 1)
            ] == [95000 + release, 5000 - 1005 * known - release, 100 * known, 0]

    out = rec.endpoint(mode="strategy").simulate(
        financial_request=req, strategy=Observer()
    )
    assert {12, 15, 20, 30} <= times
    assert out.nav == 999.9
    assert len(commands(out)) == 2
    assert out.native.order_execution.original_fill_count == 2
