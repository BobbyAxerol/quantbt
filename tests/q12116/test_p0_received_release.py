"""Reuse manual reduction rights only after the native terminal receipt."""
from dataclasses import replace

import pytest

from quantbt.alpha_portfolio import SharedNettingV1
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.outcome_source import OutcomeInvalid

from .test_modeled_immediate_match_frontier import _command, _quote
from .test_oma_ordinary_margin import gross
from .test_oma_risk_recovery import cancel
from .test_shared_owned_orders import BRACKETS, fills, twins, wallets
from .test_shared_reduction_authority import shared_stress


def replay(side, *, at=13, size=3, owner="a", mode="incremental", expiry=False):
    first = _command(10, 1, 0, -side, 5, 100, reduce_only=True)
    if expiry:
        first = replace(first, command=replace(first.command, tif="gtd", expires_at=9))
    follow = _command(30, at, 0, -side, size, 100, reduce_only=True)
    request = gross(
        (first, follow) if expiry else (first, cancel(20, 10, 7), follow),
        (_quote(1, 6, -side, 2, 100), _quote(2, 20, -side, 5, 100)),
        opening_lots=8 * side,
    )
    book = request.financial.order_bundle
    book = replace(book, profile=replace(book.profile, report_mode=mode))
    return SharedNettingV1.from_orders(
        financial_request=FinancialExecutionRequestV1(financial=replace(request.financial, order_bundle=book)),
        command_owners=((10, "a"), (30, owner)) if expiry else ((10, "a"), (20, "a"), (30, owner)),
        opening_splits=((0, 0, "a", 5 * side), (0, 0, "b", 3 * side)),
        reduction_policy="received_release_v1",
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
def test_partial_cancel_refunds_only_remainder_after_receipt(side, mode):
    plan = replay(side, mode=mode)
    out = plan.simulate()
    ack, = [r.report for r in out.receipts if r.report.kind == "Canceled"]
    assert (ack.economic_at, ack.received_at, ack.filled) == (9, 12, 2)
    assert [r.signed_lots for r in fills(out)] == [-2 * side, -3 * side]
    assert out.received_lots(22)[0, 0, "net", "a"] == 3 * side
    assert out.received_lots(23) == {
        (0, 0, "net", "a"): 0,
        (0, 0, "net", "b"): 3 * side,
    }
    assert wallets(out) == {(0, 1): (20000, 0)}
    old = replace(plan, reduction_policy="received_fills_v1")
    assert old.identity != plan.identity
    with pytest.raises(OutcomeInvalid, match="insufficient received"):
        old.simulate()
    with pytest.raises(ValueError, match="identity"):
        old.reconcile(out.physical, expected_plan_identity=plan.identity)


@pytest.mark.parametrize("at, size, owner", [(11, 3, "a"), (12, 3, "a"), (13, 4, "a"), (13, 4, "b")])
def test_delayed_same_tick_already_filled_or_peer_lots_cannot_finance_reduction(at, size, owner):
    with pytest.raises(OutcomeInvalid, match="insufficient received"):
        replay(1, at=at, size=size, owner=owner).simulate()


@pytest.mark.parametrize("size", [2, 3])
def test_shared_liquidation_does_not_release_mandate_budget(size):
    data = shared_stress().financial
    book = data.order_bundle
    orders = (
        _command(70, 9, 0, -1, 2, 110, reduce_only=True),
        cancel(71, 70, 11),
        _command(72, 17, 0, -1, size, 100, reduce_only=True),
    )
    book = replace(book, scheduled_commands=orders, opportunities=(*book.opportunities, _quote(9, 20, -1, 5, 100)))
    plan = SharedNettingV1.from_orders(
        financial_request=FinancialExecutionRequestV1(financial=replace(data, order_bundle=book)),
        command_owners=((70, "a"), (71, "a"), (72, "a")),
        opening_splits=((0, 0, "a", 6), (0, 0, "b", 4)),
        opening_owners=((1, 1, "c"),),
        pooled_maintenance=(50,),
        reduction_policy="received_release_v1",
    )
    if size == 3:
        with pytest.raises(OutcomeInvalid, match="insufficient received"):
            plan.simulate()
        return
    out = plan.simulate()
    forced, manual = fills(out)
    assert forced.forced and [(p.owner, p.signed_lots) for p in forced.portions] == [("a", -2), ("b", -2)]
    assert (manual.owner, manual.signed_lots) == ("a", -2)
    assert out.received_lots(30) == {
        (0, 0, "net", "a"): 2, (0, 0, "net", "b"): 2, (1, 1, "net", "c"): -6,
    }


def test_bracket_exit_and_sibling_cancel_do_not_grant_manual_rights():
    request = twins()
    cmd = _command(55, 35, 0, -1, 1, 120, reduce_only=True)
    book = replace(request.financial.order_bundle, scheduled_commands=(cmd,))
    plan = SharedNettingV1.from_orders(
        financial_request=FinancialExecutionRequestV1(financial=replace(request.financial, order_bundle=book)),
        command_owners=BRACKETS + ((55, "a"),),
        reduction_policy="received_release_v1",
    )
    with pytest.raises(OutcomeInvalid, match="insufficient received"):
        plan.simulate()

@pytest.mark.parametrize("at", [12, 13])
def test_expiry_releases_after_receipt_only(at):
    plan = replay(1, at=at, expiry=True)
    if at == 12:
        with pytest.raises(OutcomeInvalid, match="insufficient received"):
            plan.simulate()
        return
    out = plan.simulate()
    expiry, = [r.report for r in out.receipts if r.report.kind == "Expired"]
    assert (expiry.economic_at, expiry.received_at, expiry.filled) == (9, 12, 2)
    assert [r.signed_lots for r in fills(out)] == [-2, -3]


@pytest.mark.parametrize("fault", ["duplicate", "missing_fills", "over_max"])
def test_inconsistent_terminal_ack_cannot_recreate_inventory(fault):
    from quantbt.alpha_portfolio._reduction_rights import validate_received_rights

    plan = replay(1)
    _, (roots, _, initial, _, reductions, budgets) = plan._prepare()
    reports = {receipt.report.report_id: receipt for receipt in plan.simulate().receipts}
    ack, = [row for row in reports.values() if row.report.kind == "Canceled"]
    if fault == "duplicate":
        reports[99] = replace(ack, report=replace(ack.report, report_id=99))
        reason = "duplicate terminal"
    else:
        reports[ack.report.report_id] = replace(
            ack, report=replace(ack.report, filled=1 if fault == "missing_fills" else 6)
        )
        reason = "actual fills disagree" if fault == "missing_fills" else "invalid terminal"
    with pytest.raises(OutcomeInvalid, match=reason):
        validate_received_rights(
            plan.financial_request.financial.order_bundle.scheduled_commands,
            roots, initial, reports, reductions, budgets, release_terminal=True,
        )
