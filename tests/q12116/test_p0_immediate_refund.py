"""Native IOC combines a fill and a remainder cancellation in one receipt."""
from dataclasses import replace

import pytest

from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.outcome_source import OutcomeInvalid
from tests.q12116.test_modeled_immediate_match_frontier import _quote
from tests.q12116.test_p0_received_release import replay


def immediate(side, mode, *, at=7, size=3, tif="ioc", depth=2):
    plan = replay(side, at=at, size=size, mode=mode)
    financial = plan.financial_request.financial
    book = financial.order_bundle
    first, _, follow = book.scheduled_commands
    first = replace(first, command=replace(first.command, tif=tif))
    book = replace(book, scheduled_commands=(first, follow),
                   opportunities=(_quote(1, 3, -side, depth, 100), book.opportunities[-1]))
    return replace(plan, command_owners=((10, "a"), (30, "a")),
                   financial_request=FinancialExecutionRequestV1(financial=replace(financial, order_bundle=book)))


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("depth", [1, 2, 4])
def test_ioc_refund_is_exact_and_strictly_after_combined_receipt(side, mode, depth):
    plan = immediate(side, mode, size=5 - depth, depth=depth)
    out = plan.simulate()
    terminal, = [row for row in out.receipts if row.order_id == 10 and row.report.terminal]
    assert (terminal.report.kind, terminal.report.received_at, terminal.report.filled, terminal.reason) == (
        "Filled", 6, depth, "IMMEDIATE_REMAINDER_CANCELED")
    assert out.received_lots(5)[0, 0, "net", "a"] == side * 5
    assert out.received_lots(6)[0, 0, "net", "a"] == side * (5 - depth)
    assert out.received_lots(23) == {(0, 0, "net", "a"): 0, (0, 0, "net", "b"): side * 3}
    assert plan.reconcile(out.physical, expected_plan_identity=plan.identity).receipts == out.receipts
    with pytest.raises(OutcomeInvalid, match="insufficient received"):
        replace(plan, reduction_policy="received_fills_v1").simulate()


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("at,size,depth", [(6, 3, 2), (7, 4, 2), (7, 1, 5)])
def test_equal_clock_overdraft_and_full_execution_do_not_create_rights(side, at, size, depth):
    with pytest.raises(OutcomeInvalid, match="insufficient received"):
        immediate(side, "incremental", at=at, size=size, depth=depth).simulate()


@pytest.mark.parametrize("side", [-1, 1])
def test_fok_no_fill_releases_all_five_after_cancel(side):
    out = immediate(side, "cumulative", tif="fok", size=5).simulate()
    assert [(r.order_id, r.signed_lots) for r in out.receipts if r.signed_lots] == [(30, -side * 5)]
    assert out.received_lots(23)[0, 0, "net", "b"] == side * 3
