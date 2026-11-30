"""Actual direct position reductions can close a V6 physical action."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance, _restore
from .test_physical_action_receipts import _actions, _inputs, _metrics, _run


def _direct_reductions(horizon, *, cross):
    request, plan = _inputs(35, cross=cross, with_fees=True)
    financial = request.financial
    alpha_open, beta_open = financial.operations
    bundle = financial.order_bundle
    _, beta_order = bundle.scheduled_commands
    alpha_report, beta_report = bundle.recorded_reports
    first = replace(alpha_report.operation, correlation_id=0)
    final = replace(first, operation_id=2100, source_event_id=2100,
                    economic_at=14, available_at=14, price="90", fees=((0, 1, 705),))
    operations = (
        replace(alpha_open, payload=(0, 0, 2)),
        replace(beta_open, payload=(1, 0, -1)),
        first,
        final,
    )
    beta_order = replace(beta_order, command=replace(beta_order.command, side=1, price_ticks=100))
    beta_report = replace(beta_report, operation=replace(beta_report.operation, payload=(1, 0, 1)))
    bundle = replace(
        bundle,
        scheduled_commands=(beta_order,) if beta_order.available_at <= horizon else (),
        recorded_reports=(beta_report,) if beta_report.available_at <= horizon else (),
    )
    financial = replace(financial, as_of=horizon, order_bundle=bundle,
                        operations=tuple(row for row in operations if row.available_at <= horizon))
    return replace(request, financial=financial), plan


def _assert_book(result, *, cross):
    balances = result.financial_audit_page("account.terminal_balances", 0)["rows"]
    assert [(row["available"], row["reserved"]) for row in balances] == [(97, 0), (102, 0)]
    positions = result.financial_audit_page("account.terminal_positions", 0)["rows"]
    assert [row["lots"] for row in positions] == [0, 0]
    postings = result.financial_audit_page("account.position_postings", 0)["rows"]
    assert [(row["account"], row["before_lots"], row["after_lots"]) for row in postings] == [
        (0, 0, 2), (1, 0, -1), (0, 2, 1), (1, -1, 0), (0, 1, 0),
    ]
    risk = result.native.risk_summary()["actual"]
    assert [row["eligible_collateral"] for row in risk["units"]] == [97, 102]
    if cross:
        assert risk["margin_pools"][0]["eligible_collateral"] == 199


def _assert_snapshot(result, horizon, *, cross):
    _assert_book(result, cross=cross)
    alpha, beta = _actions(result).values()
    assert alpha["completion"]["terminal_at_ns"] == (20 if horizon >= 20 else None)
    assert beta["completion"]["terminal_at_ns"] == (31 if horizon >= 31 else None)
    if horizon == 15:
        pending, = alpha["completion"]["pending_obligation_ids"]
        assert pending.startswith("client-receipt:")
    metrics = _metrics(result)
    assert [metrics[name] for name in ("closed_count", "net_pnl", "allocated_fee", "win_rate")] == {
        15: [0, 0, 0, None],
        20: [1, -3, 3, 0.],
        35: [2, -1, 6, .5],
    }[horizon]


@pytest.mark.parametrize("cross", (False, True), ids=("isolated", "pooled-cross"))
@pytest.mark.parametrize("horizon", (15, 20, 35))
def test_direct_partial_reductions_wait_for_the_actual_account_receipt(cross, horizon):
    _assert_snapshot(_run(*_direct_reductions(horizon, cross=cross)), horizon, cross=cross)


@pytest.mark.parametrize("cross", (False, True), ids=("isolated", "pooled-cross"))
def test_direct_exit_receipt_survives_durable_restore_without_rebooking(cross):
    root, plan = _direct_reductions(15, cross=cross)
    with NativeFinancialStreamSessionV2(root, execution_source="recorded_reports", outcome_plan=plan) as owner:
        _advance(owner)
        prefix = owner.result()
        _assert_book(prefix, cross=cross)
        receipt, = (row for row in prefix.native.financial_action_receipt_frontier_v1()["rows"]
                    if row[3:6] == (None, 0, 20))
        assert receipt[-1] is None
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, plan, packet) as owner:
        suffix, _ = _direct_reductions(35, cross=cross)
        owner.append(suffix, expected_generation=0)
        assert _advance(owner) == [20, 31]
        _assert_snapshot(owner.result(finalize=True), 35, cross=cross)
        assert owner.continuation_work()["physical_suffix"].original_nonzero_fills == 0
