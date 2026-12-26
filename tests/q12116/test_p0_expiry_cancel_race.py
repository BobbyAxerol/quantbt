"""An expiry and its late cancel ACK release the remaining owner lots once."""

from dataclasses import replace

import pytest

from quantbt.alpha_portfolio._reduction_rights import validate_received_rights
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.outcome_source import OutcomeInvalid

from .test_oma_risk_recovery import cancel
from .test_p0_received_release import replay


def race(side=1, sent=8, **kwargs):
    plan = replay(side, **kwargs)
    financial = plan.financial_request.financial
    orders = financial.order_bundle
    first, _, follow = orders.scheduled_commands
    first = replace(first, command=replace(first.command, tif="gtd", expires_at=9))
    book = replace(orders, scheduled_commands=(first, cancel(20, 10, sent), follow))
    return replace(plan, financial_request=FinancialExecutionRequestV1(
        financial=replace(financial, order_bundle=book)
    ))


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("sent", [7, 8])
@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
def test_expiry_and_cancel_share_one_refund(side, sent, mode):
    out = race(side, sent, mode=mode).simulate()
    assert [(r.report.kind, r.report.received_at, r.report.filled)
            for r in out.receipts if r.order_id == 10 and r.report.terminal] == [
        ("Expired", 12, 2), ("Canceled", sent + 5, 2),
    ]
    assert out.received_lots(23) == {
        (0, 0, "net", "a"): 0, (0, 0, "net", "b"): 3 * side,
    }


@pytest.mark.parametrize("at,size", [(12, 3), (13, 4), (14, 4)])
def test_second_ack_cannot_fund_early_or_excess_lots(at, size):
    with pytest.raises(OutcomeInvalid, match="insufficient received"):
        race(at=at, size=size).simulate()


@pytest.mark.parametrize("fault", [None, "duplicate", "revision_id", "filled", "command_id", "economic_at", "working", "fill_delta"])
def test_unordered_terminal_evidence_requires_same_revision_and_authority(fault):
    plan = race()
    _, (roots, _, initial, _, reductions, budgets) = plan._prepare()
    reports = {r.report.report_id: r for r in reversed(plan.simulate().receipts)}
    ack, = [r for r in reports.values() if r.report.kind == "Canceled"]
    if fault == "duplicate":
        reports[99] = replace(ack, report=replace(ack.report, report_id=99))
    elif fault:
        value = 8 if fault == "economic_at" else 99
        reports[ack.report.report_id] = replace(ack, report=replace(ack.report, **{fault: value}))
    args = (plan.financial_request.financial.order_bundle.scheduled_commands,
            roots, initial, reports, reductions, budgets)
    if fault:
        with pytest.raises(OutcomeInvalid, match="duplicate terminal|inconsistent terminal"):
            validate_received_rights(*args, release_terminal=True)
    else:
        validate_received_rights(*args, release_terminal=True)


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("at", [7, 12, 13])
def test_amend_down_never_releases_inventory_before_terminal_ack(side, mode, at):
    """Inject the amendment into the rights sweep only, holding native facts fixed."""
    plan = race(side, mode=mode)
    _, (roots, _, initial, _, reductions, budgets) = plan._prepare()
    reports = {r.report.report_id: r for r in plan.simulate().receipts}
    first, cancel_row, follow = plan.financial_request.financial.order_bundle.scheduled_commands
    amend = replace(
        first,
        command=type(first.command)(
            command_id=15, action="amend", order_id=10,
            revision_id=first.command.revision_id + 1,
            demand_unit=first.command.demand_unit, demand_count=3,
        ),
        economic_at=at, available_at=at, received_at=at,
    )

    def check(when, size=3):
        next_order = replace(
            follow, command=replace(follow.command, demand_count=size),
            economic_at=when, available_at=when, received_at=when,
        )
        validate_received_rights(
            (first, amend, cancel_row, next_order), roots, initial, reports,
            reductions, budgets, release_terminal=True,
        )

    if at == 13:
        with pytest.raises(OutcomeInvalid, match="amendment after terminal"):
            check(14)
        return
    # The earliest of the two terminal reports arrives at 12. A command
    # stamped 12 still precedes that receipt. At 13 all three lots are available.
    with pytest.raises(OutcomeInvalid, match="insufficient received"):
        check(12, size=1)
    check(13)


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
def test_actual_reduction_must_reconcile_even_if_both_terminals_agree(side, mode):
    plan = race(side, mode=mode)
    _, (roots, _, initial, _, reductions, budgets) = plan._prepare()
    reports = {r.report.report_id: r for r in plan.simulate().receipts}
    fill, = [r for r in reports.values() if r.order_id == 10 and r.signed_lots]
    reports[fill.report.report_id] = replace(
        fill, report=replace(fill.report, fill_delta=3, filled=3),
    )
    with pytest.raises(OutcomeInvalid, match="terminal reduction and actual fills disagree"):
        validate_received_rights(
            plan.financial_request.financial.order_bundle.scheduled_commands,
            roots, initial, reports, reductions, budgets, release_terminal=True,
        )
