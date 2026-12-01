"""Actual pre-fill physical position and STP side effects on the package route."""

from dataclasses import replace

import pytest

from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.liquidity_execution import (
    PACKAGE_STP_POSITION_CLOSE_CAPABILITY,
    LiquidityExecutionProfile,
    SyntheticDepthStpBundleV1,
    SyntheticStpAccountV1,
)
from quantbt.core.package_execution import PackageExecutionBundle, PackagePlan, PackageTrade
from tests.algorithms_q12110.test_q12110_public import reports
from tests.liquidity_q12109.test_public_depth import book_event
from tests.q12116.test_modeled_immediate_match_frontier import _command, _fills
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_physical_action_partial_cancel import _order_state


def joined_closes(first_lots, *, reduce_only, fok=False):
    other_lots = 13 - first_lots
    makers = (_command(10, 2, 0, 1, 2, 115), _command(11, 7, 0, 1, 2, 125))
    makers = tuple(replace(row, command=replace(row.command, post_only=True)) for row in makers)
    closes = (
        _command(10_000, 3, 0, -1, first_lots, 110),
        _command(20_000, 9, 0, -1, other_lots, 120, reduce_only=reduce_only,
                 tif="fok" if fok else "ioc"),
    )
    plans = tuple(
        PackagePlan(package_id=i, account=0, profile_revision=1, starts_at=row.economic_at,
                    deadline_at=50, policy="sequential",
                    nodes=(PackageTrade(node_id=1, command=row.command),))
        for i, row in enumerate(closes, 1)
    )
    book = SyntheticDepthStpBundleV1(
        profile=LiquidityExecutionProfile(revision=1, model_id=4, fidelity="synthetic",
                                         maximum_age_ns=100, maximum_levels=4),
        events=(book_event(1, 1, levels=((1, 110, first_lots), (-1, 200, 5))),
                book_event(2, 8, levels=((1, 120, other_lots), (-1, 200, 5)), previous=1)),
        stp_accounts=(SyntheticStpAccountV1(account=0, group=7, mode="cancel_maker"),),
    )
    raw = gross(makers, opening_lots=10).financial
    model = replace(raw.order_bundle, liquidity_bundle=book, package_bundle=PackageExecutionBundle(plans=plans))
    return FinancialExecutionRequestV1(financial=replace(raw, order_bundle=model))


@pytest.mark.parametrize("first_lots,realized", [(5, 150), (8, 120)])
@pytest.mark.parametrize("reduce_only", [False, True])
def test_package_stp_closes_against_actual_position_in_both_orders(first_lots, realized, reduce_only):
    request = joined_closes(first_lots, reduce_only=reduce_only)
    assert (PACKAGE_STP_POSITION_CLOSE_CAPABILITY in request.handshake.required_capabilities) is reduce_only
    result = _simulate(request)
    assert _fills(result) == [
        (10_000, 0, 5, -first_lots, "110"),
        (20_000, 0, 11, -(10 - first_lots if reduce_only else 13 - first_lots), "120"),
    ]
    assert _order_state(result, 10)[:3] == (0, 0, "Terminal")
    assert _order_state(result, 11)[:3] == (0, 0, "Terminal")
    dropped = [row for row in reports(result) if row["reason"] == "STP_CANCEL_MAKER"]
    assert [(row["order_id"], row["economic_at"]) for row in dropped] == [(10, 5), (11, 11)]
    terminal, = result.financial_audit_page("account.terminal_positions", 0)["rows"]
    assert terminal["lots"] == (0 if reduce_only else -3)
    assert terminal["realized_native_count"] == realized
    posting = result.financial_audit_page("account.position_postings", 0)["rows"]
    assert [(row["before_lots"], row["after_lots"]) for row in posting] == [
        (10, 10 - first_lots), (10 - first_lots, 0 if reduce_only else -3),
    ]
    if not reduce_only:
        assert terminal["average_entry"] == 120.


def test_reduce_only_package_fok_does_not_reverse_the_position():
    result = _simulate(joined_closes(8, reduce_only=True, fok=True))
    assert _fills(result) == [(10_000, 0, 5, -8, "110")]
    terminal, = result.financial_audit_page("account.terminal_positions", 0)["rows"]
    assert terminal["lots"] == 2 and terminal["realized_native_count"] == 80
    assert _order_state(result, 20_000)[:3] == (0, 0, "Terminal")
    assert _order_state(result, 11)[:3] == (0, 2, "Working")
