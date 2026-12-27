"""One receipt for two cumulative corrections spanning accepted revisions."""

from dataclasses import replace

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionCommand
from quantbt.core.order_recorded import OrderExecutionRecordedCorrectionGroupV1
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.orders_q12108.test_public_recorded_reports import endpoint, scheduled
from tests.q12116.test_recorded_correction_group import member
from tests.q12116.test_recorded_working_quantity_native import make_request
from tests.q12116.test_retry_recorded_lineage import resume


def tape(
    cut=60,
    first=1,
    last=2,
    terminal=False,
    retry=True,
    third=False,
    front=101,
    wrong=False,
    received=33,
    older=12,
    extra=False,
):
    f = make_request(10000, 6, 2, 2)
    b = f.order_bundle
    (entry,) = b.scheduled_commands
    r = b.recorded_reports[0]
    edit = OrderExecutionCommand(
        command_id=11,
        order_id=10,
        action="amend",
        revision_id=2,
        price_ticks=90,
        demand_unit="lots",
        demand_count=5,
    )
    cmds = [entry, scheduled(edit, 202, 7)]
    if third:
        cmds.append(
            scheduled(
                replace(edit, revision_id=3, command_id=13, price_ticks=95), 203, 14
            )
        )
    if terminal:
        cmds.append(
            scheduled(
                OrderExecutionCommand(command_id=12, order_id=10, action="cancel"),
                204,
                16,
            )
        )

    def trade(i, at, price, total, qty, recv):
        op = replace(
            r.operation,
            operation_id=21 + i,
            source_event_id=21 + i,
            payload=(0, 1, 0, qty),
            price=str(price),
            economic_at=at,
            available_at=at,
            fees=((0, qty, 700 + i),),
        )
        return replace(
            r,
            mode="cumulative",
            event_id=301 + i,
            source_id=501 + i,
            economic_at=at,
            available_at=at,
            received_at=recv,
            report_id=100 + i,
            order_revision_id=1 + i,
            price_ticks=None,
            fill_id=None,
            cumulative_sequence=100 + i,
            quantity_lots=total,
            operation=op,
        )

    x = trade(0, 5, 100, 2, 2, older)
    y = trade(1, 10, 90, 3, 1, 15)

    def revised(row, price, fee, size):
        o = row.operation
        new = replace(
            o,
            payload=(0, 1, 0, size),
            price=str(price),
            revision=1,
            available_at=25,
            fees=((0, fee, 700 + row.report_id),),
        )
        return FinancialOperation(
            1000 + row.report_id,
            o.source_event_id,
            "correction",
            (o.operation_id,),
            o.economic_at,
            25,
            revision=1,
            correlation_id=10,
            definition_revision=1,
            replacement=new,
        )

    a = member(x, 110, first, revised(x, 99, -1, first))
    c = member(y, 111, last, revised(y, 89, 2, last - first))
    if wrong:
        c = replace(c, order_revision_id=1)
    grp = OrderExecutionRecordedCorrectionGroupV1(
        event_id=400,
        source_id=400,
        source_sequence=0,
        economic_at=10,
        available_at=25,
        received_at=received,
        through_report_id=front,
        through_quantity_lots=last,
        members=(a, c),
    )
    rows = [x, y, grp]
    if retry:
        rows.append(replace(grp, event_id=401, source_id=401))
    if extra:
        rows.append(
            replace(
                trade(2, 30, 90, 5, 5 - last, 38), order_revision_id=3 if third else 2
            )
        )

    def prefix(items):
        return tuple(i for i in items if i.available_at <= cut)

    b = replace(
        b,
        profile=replace(
            b.profile, report_mode="cumulative", maximum_reports_per_order=20
        ),
        scheduled_commands=prefix(cmds),
        recorded_reports=prefix(rows),
    )
    return FinancialExecutionRequestV1(
        financial=replace(f, order_bundle=b, as_of=cut, carry_bundle=CarryBundle(()))
    )


def expected(first, last, third, terminal, extra):
    # Cumulative totals are not signed fill deltas. The price of the
    # unfilled portion follows the current revision, independently.
    paid = 99 * first + 89 * (last - first) + (-1 + 2)
    if extra:
        paid += 91 * (5 - last)
    held = 0 if terminal or extra else (96 if third else 91) * (5 - last)
    return (10000 - paid - held, held, 5 if extra else last)


def check(out, first, last, third, terminal, extra, received):
    available, held, lots = expected(first, last, third, terminal, extra)
    assert balances(out)[0, 0][:2] == (available, held)
    assert balances(out)[0, 1][:2] == (lots, 0)
    assert out.nav == available + held + lots * 100
    audit = out.native.order_execution
    assert (audit.original_fill_count, audit.correction_count) == (2 + int(extra), 1)
    assert audit.report_fee_counts.tolist() == [2, 1, -2] + (
        [5 - last] if extra else []
    )
    (correction,) = [r for r in reports(out) if r["available_at"] == 25]
    assert (correction["command_id"], correction["revision_id"]) == (
        (13, 3) if third else (11, 2)
    )
    assert (
        correction["fill_delta_lots"],
        correction["filled_count"],
        correction["received_at"],
    ) == (last - 3, last, received)
    assert correction["working_count"] == (0 if terminal else 5 - last)
    links = out.financial_audit_page("carry.execution_links", 0)["rows"]
    assert {
        (r["operation_id"], r["source_id"])
        for r in links
        if r["operation_id"] in (1100, 1101)
    } == {(1100, 21), (1101, 22)}


@pytest.mark.parametrize("first,last", [(0, 2), (1, 2), (2, 2), (2, 3), (3, 4), (1, 5)])
@pytest.mark.parametrize("third", [False, True])
@pytest.mark.parametrize(
    "terminal,extra", [(False, False), (False, True), (True, False)]
)
@pytest.mark.parametrize("older,received", [(12, 33), (45, 26), (36, 47)])
def test_two_member_restatement_rebuilds_cash_and_only_the_current_hold(
    first, last, third, terminal, extra, older, received
):
    if extra and last == 5:
        first, last = 4, 4  # void the second fill, then finish on the current revision
    config = dict(
        first=first,
        last=last,
        third=third,
        terminal=terminal,
        extra=extra,
        older=older,
        received=received,
    )
    out = endpoint().simulate(financial_request=tape(**config))
    single = endpoint().simulate(financial_request=tape(**config, retry=False))
    check(out, first, last, third, terminal, extra, received)
    assert reports(single) == reports(out)
    assert balances(single) == balances(out)


@pytest.mark.parametrize("first,last", [(0, 2), (2, 3), (3, 4)])
@pytest.mark.parametrize("cut", [7, 10, 14, 16, 25, 28, 30, 34, 46])
@pytest.mark.parametrize("terminal", [True, False])
def test_restore_between_revisions_preserves_one_correction_and_late_receipts(
    first, last, cut, terminal
):
    def scenario(at=60):
        return tape(
            cut=at,
            third=True,
            terminal=terminal,
            first=first,
            last=last,
            older=45,
            extra=not terminal,
        )

    out = resume(scenario(cut), scenario())
    check(out, first, last, True, terminal, not terminal, 33)
    assert reports(out) == reports(endpoint().simulate(financial_request=scenario()))


@pytest.mark.parametrize("invalid", [dict(front=110), dict(wrong=True), dict(last=6)])
@pytest.mark.parametrize("third", [True, False])
@pytest.mark.parametrize("terminal", [True, False])
def test_group_failure_cannot_commit_one_member_or_return_a_hold(
    invalid, third, terminal
):
    params = dict(**invalid, third=third, terminal=terminal)
    before = endpoint().simulate(financial_request=tape(24, **params))
    with pytest.raises(ValueError, match="invalid order lifecycle transition") as err:
        endpoint().simulate(financial_request=tape(**params))
    partial = err.value.quantbt_financial_partial
    assert partial.order_execution.correction_count == 0
    assert partial.order_execution.report_fee_counts.tolist() == [2, 1]
    assert partial.balance_counts.tolist() == before.native.balance_counts.tolist()
