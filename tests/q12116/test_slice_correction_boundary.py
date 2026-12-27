"""Late revisions on two independent recorded spot orders sharing one wallet."""

from dataclasses import replace
from hashlib import sha256
from itertools import groupby

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionCommand
from tests.algorithms_q12110.test_q12110_public import orders, reports
from tests.orders_q12108.test_public_recorded_reports import endpoint, scheduled
from tests.q12116.test_physical_action_durable_receipts import (
    CALLER_BYTES,
    CALLER_SCHEMA,
    _advance,
)
from tests.q12116.test_recorded_algorithm_contract import bundle
from tests.q12116.test_recorded_cumulative_working_correction import cumulative
from tests.q12116.test_recorded_working_quantity_native import (
    balances,
    make_request,
    simulate,
)
from tests.q12116.test_twap_slice_boundary import race


def scenario(
    lots, second, mode, *, cut=25, initial=800, received=14, retry=False, cancel=True
):
    raw = make_request(initial, 4, lots, lots)
    b = raw.order_bundle
    (first,) = b.scheduled_commands
    cmds = [first]
    if cancel:
        cmds.append(
            scheduled(
                OrderExecutionCommand(action="cancel", command_id=11, order_id=10),
                402,
                6,
            )
        )
    cmds.append(
        scheduled(
            replace(first.command, command_id=12, order_id=12, demand_count=3), 403, 7
        )
    )
    fill, change = b.recorded_reports
    rev = replace(
        change.operation,
        available_at=10,
        replacement=replace(change.operation.replacement, available_at=10),
    )
    change = replace(change, operation=rev, available_at=10, received_at=received)
    rows = [fill]
    if second:
        op = replace(
            fill.operation,
            operation_id=23,
            source_event_id=23,
            correlation_id=12,
            economic_at=8,
            available_at=8,
            payload=(0, 1, 0, second),
            price="99",
            fees=((0, second, 700),),
        )
        rows.append(
            replace(
                fill,
                event_id=303,
                source_id=303,
                economic_at=8,
                available_at=8,
                received_at=13,
                report_id=102,
                order_id=12,
                fill_id=102,
                price_ticks=99,
                quantity_lots=second,
                operation=op,
            )
        )
    rows.append(change)
    if retry:
        rows.append(replace(change, event_id=304, source_id=304))
    if mode == "cumulative":
        rows = [cumulative(row, 10, row.quantity_lots) for row in rows]
    bundle = replace(
        b,
        scheduled_commands=tuple(c for c in cmds if c.available_at <= cut),
        recorded_reports=tuple(r for r in rows if r.available_at <= cut),
        profile=replace(b.profile, report_mode=mode),
    )
    return replace(raw, order_bundle=bundle, as_of=cut, carry_bundle=CarryBundle(()))


def wallet(lots, second, cancel, at):
    # The corrected trade replaces 1 @100 with lots @97. The other order
    # pays 99. Each filled lot costs 1 in fees, each open lot locks 100+1.
    first = lots if at >= 10 else int(at >= 5)
    other = second if at >= 8 else 0
    spent = first * (98 if at >= 10 else 101) + 100 * other
    open_first = 0 if cancel and at >= 6 else 4 - first
    open_second = 3 - other if at >= 7 else 0
    held = 101 * (open_first + open_second)
    return 800 - spent - held, held, first + other


def check_wallet(out, lots, second, cancel, cut, received=14):
    expected = wallet(lots, second, cancel, cut)
    assert balances(out.native) == expected
    available, reserved, base = expected
    assert out.nav == available + reserved + 100 * base
    corrected = cut >= 10
    first = lots if corrected else 1
    other = second if cut >= 8 else 0
    rows = orders(out)
    assert [
        (r["order_id"], r["filled"], r["working"], r["terminal_remainder"])
        for r in rows
    ] == [
        (10, first, 0 if cancel else 4 - first, 4 - first if cancel else 0),
        (12, other, 3 - other, 0),
    ]
    funds = out.financial_audit_page("account.terminal_reservation_resources", 0)[
        "rows"
    ]
    assert sorted(
        (r["reservation_id"], r["currency"], r["count"]) for r in funds
    ) == sorted(
        (r["reservation_id"], 0, 101 * r["working"]) for r in rows if r["working"]
    )
    execution = out.native.order_execution
    assert execution.original_fill_count == 1 + int(other > 0)
    assert execution.correction_count == int(corrected)
    assert list(execution.report_fee_counts) == [1] + ([other] if other else []) + (
        [lots - 1] if corrected and lots != 1 else []
    )
    changes = [r for r in reports(out) if r["report_kind"] == 4]
    assert len(changes) == int(corrected)
    if corrected:
        keys = (
            "command_id",
            "order_id",
            "revision_id",
            "actual_fill_lots",
            "fill_delta_lots",
            "economic_at",
            "available_at",
            "received_at",
        )
        assert tuple(changes[0][k] for k in keys) == (
            10,
            10,
            1,
            lots,
            lots - 1,
            5,
            10,
            received,
        )

    buckets = {(0, "Available"): 800, (0, "Reserved"): 0, (1, "Available"): 0}
    postings = out.financial_audit_page("account.cash_postings", 0)["rows"]
    times = []
    for at, group in groupby(postings, key=lambda r: r["available_at"]):
        times.append(at)
        for row in group:
            key = row["currency"], row["bucket"]
            assert buckets[key] == row["before_count"]
            buckets[key] = row["after_count"]
        assert tuple(buckets.values()) == wallet(lots, second, cancel, at)
    assert times == [1, 5] + ([6] if cancel else []) + [7] + ([8] if other else []) + (
        [10] if corrected else []
    )


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("lots", [0, 1, 2, 4])
@pytest.mark.parametrize("second", [0, 1, 3])
@pytest.mark.parametrize("cancel", [True, False])
@pytest.mark.parametrize("cut", [7, 8, 10, 13, 14])
def test_revision_after_second_hold_restores_once(mode, lots, second, cancel, cut):
    def request(at):
        return FinancialExecutionRequestV1(
            financial=scenario(lots, second, mode, cut=at, retry=True, cancel=cancel)
        )

    root = request(cut)
    with NativeFinancialStreamSessionV2(
        root, execution_source="recorded_reports"
    ) as owner:
        _advance(owner)
        check_wallet(owner.result(finalize=False), lots, second, cancel, cut)
        packet = owner.checkpoint(
            caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES
        )
    owner, caller = NativeFinancialStreamSessionV2.restore(
        root,
        packet,
        execution_source="recorded_reports",
        caller_schema=CALLER_SCHEMA,
        expected_sha256=sha256(packet).hexdigest(),
    )
    with owner:
        assert caller == CALLER_BYTES
        owner.append(request(25), expected_generation=0)
        _advance(owner)
        out = owner.result(finalize=True)
        check_wallet(out, lots, second, cancel, 25)
        single = simulate(scenario(lots, second, mode, cancel=cancel))
        check_wallet(single, lots, second, cancel, 25)
        assert reports(out) == reports(single)


class Observer:
    def __init__(self):
        self.views = []

    def on_order_event(self, c):
        self.views.append(
            (
                c.received_at,
                (
                    c.known_balance_count(0, 0),
                    c.known_balance_count(0, 0, 1),
                    c.known_balance_count(0, 1),
                ),
            )
        )


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("lots", [0, 1, 2, 4])
@pytest.mark.parametrize("second", [0, 1, 3])
@pytest.mark.parametrize("cancel", [True, False])
@pytest.mark.parametrize("received", [14, 17])
def test_no_client_credit_or_debit_before_revision_receipt(
    mode, lots, second, cancel, received
):
    raw = scenario(lots, second, mode, cancel=cancel, retry=True, received=received)
    raw = replace(
        raw, order_bundle=replace(raw.order_bundle, decision_times=tuple(range(7, 19)))
    )
    ob = Observer()
    out = endpoint(mode="strategy").simulate(
        financial_request=FinancialExecutionRequestV1(financial=raw), strategy=ob
    )
    check_wallet(out, lots, second, cancel, 25, received)
    assert set(range(7, 19)) <= {t for t, _ in ob.views}
    for time, visible in ob.views:
        known = (
            10
            if time >= received
            else 8
            if time >= 13
            else 6
            if time >= 12
            else 5
            if time >= 11
            else 1
        )
        assert visible == wallet(lots, second, cancel, known)


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("cash", [404, 498, 598, 599])
def test_authoritative_correction_is_not_new_credit(mode, cash):
    raw = scenario(2, 1, mode, initial=cash, retry=True)
    b = raw.order_bundle
    new = scheduled(
        replace(
            b.scheduled_commands[0].command, command_id=13, order_id=13, demand_count=1
        ),
        404,
        11,
    )
    out = simulate(
        replace(
            raw,
            order_bundle=replace(b, scheduled_commands=(*b.scheduled_commands, new)),
        )
    )
    accepted = cash >= 599
    extra = 101 * int(accepted)
    assert balances(out.native) == (cash - 498 - extra, 202 + extra, 3)
    assert out.nav == cash + 4
    last = reports(out)[-1]
    assert last["order_id"] == 13
    assert (last["report_kind"], last["reason"]) == (
        (1, None) if accepted else (2, "INSUFFICIENT_NATIVE_CURRENCY")
    )


def test_recorded_algorithm_cannot_masquerade_as_twap_replay():
    with pytest.raises(ValueError, match="only ActualFillBracket"):
        bundle(algorithm_bundle=race(1, 14, 1).order_bundle.algorithm_bundle)


@pytest.mark.parametrize("lots", [0, 1, 2, 4])
@pytest.mark.parametrize("second", [0, 1, 3])
@pytest.mark.parametrize("cancel", [True, False])
def test_late_confirmation_of_pre_revision_total_posts_no_money(lots, second, cancel):
    from tests.q12116.test_recorded_cumulative_confirmation import reconciliation
    from tests.q12116.test_recorded_cumulative_working_correction import confirmation

    raw = scenario(lots, second, "cumulative", cancel=cancel)
    b = raw.order_bundle
    *before, change = b.recorded_reports
    row = replace(confirmation(before[0]), available_at=9, received_at=16)
    repeated = replace(row, event_id=321, source_id=321)
    full = replace(
        raw, order_bundle=replace(b, recorded_reports=(*before, row, repeated, change))
    )
    output = simulate(full)
    assert reconciliation(output.native.order_execution) == [((5, 9, 16), 0)]
    check_wallet(output, lots, second, cancel, 25)
    prefix = replace(
        raw, as_of=9, order_bundle=replace(b, recorded_reports=(*before, row, repeated))
    )
    root = FinancialExecutionRequestV1(financial=prefix)
    with NativeFinancialStreamSessionV2(
        root, execution_source="recorded_reports"
    ) as owner:
        _advance(owner)
        packet = owner.checkpoint(
            caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES
        )
    owner, caller = NativeFinancialStreamSessionV2.restore(
        root,
        packet,
        execution_source="recorded_reports",
        caller_schema=CALLER_SCHEMA,
        expected_sha256=sha256(packet).hexdigest(),
    )
    with owner:
        assert caller == CALLER_BYTES
        owner.append(FinancialExecutionRequestV1(financial=full), expected_generation=0)
        _advance(owner)
        continued = owner.result(finalize=True)
        check_wallet(continued, lots, second, cancel, 25)
        assert reports(continued) == reports(output)
