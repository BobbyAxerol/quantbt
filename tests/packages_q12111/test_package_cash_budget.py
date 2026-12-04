"""Internal cash allocation and physical venue admission are separate limits."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionScheduledCommand
from quantbt.core.package_execution import (
    PACKAGE_CASH_BUDGET_CAPABILITY,
    PackageCashBudgetV1,
    PackageExecutionBundleV3,
    PackagePlan,
    PackageTrade,
)
from tests.accounting_q12104.test_oma_fixed_valuation import audited
from tests.algorithms_q12110.test_q12110_public import reports
from tests.packages_q12111.test_events_boundary import assert_raw_guard
from tests.packages_q12111.test_public_packages import balances, command, instrument, opportunity, rows, request, run
from tests.q12116.test_physical_action_durable_receipts import _advance


def market_request(lots, opportunities, *, starts=None, opening=100_000):
    if starts is None:
        starts = (2,) * len(lots)
    plans = tuple(
        PackagePlan(
            package_id=i + 1, account=0, profile_revision=1, starts_at=at,
            deadline_at=90, policy="concurrent",
            nodes=(PackageTrade(node_id=1, command=command(i, 0, 1, quantity, price=2)),),
        )
        for i, (quantity, at) in enumerate(zip(lots, starts, strict=True))
    )
    return request(plans, (instrument(0, 1, 0),), opportunities,
                   balances=((0, 0, (opening, 0, 0, 0, 0, 0, 0)),))


def apply_budgets(value, *budgets):
    bundle = value.order_bundle
    return replace(value, order_bundle=replace(bundle, package_bundle=PackageExecutionBundleV3(
        plans=bundle.package_bundle.plans, cash_budgets=budgets,
    )))


def budget(scope, maximum, packages):
    return PackageCashBudgetV1(scope_id=scope, account=0, currency=0,
                               maximum_count=maximum, package_ids=packages)


def rejections(result):
    return {row["order_id"]: row["reason"] for row in reports(result) if row["report_kind"] == 2}


def filled_package_lots(result):
    output = result.native.order_execution.packages
    ids = rows(output, "leg_ids")
    amounts = rows(output, "leg_values")
    return {key["package_id"]: value["actual_fill_lots"] for key, value in zip(ids, amounts, strict=True)}


def test_fifty_thousand_internal_limit_with_one_hundred_thousand_physical_cash():
    raw = market_request((15_000, 15_000, 10_000), (opportunity(0, 0, 1, 5, 2, 40_000),))
    limited = apply_budgets(raw, budget(7, 50_000, (1, 2, 3)))
    envelope = FinancialExecutionRequestV1(financial=limited)
    assert PACKAGE_CASH_BUDGET_CAPABILITY in envelope.handshake.required_capabilities
    assert PACKAGE_CASH_BUDGET_CAPABILITY not in FinancialExecutionRequestV1(financial=raw).handshake.required_capabilities

    before_fill = run(replace(limited, as_of=4))
    assert balances(before_fill)[(0, 0)][:2] == (50_000, 50_000)
    assert rejections(before_fill) == {200_000: "PACKAGE_INTERNAL_CASH_LIMIT"}

    control = run(raw)
    assert filled_package_lots(control) == {1: 15_000, 2: 15_000, 3: 10_000}
    assert balances(control)[(0, 0)][:2] == (20_000, 0)
    actual = run(limited)
    assert filled_package_lots(actual) == {1: 15_000, 2: 0, 3: 10_000}
    assert balances(actual)[(0, 0)][:2] == (50_000, 0)
    assert balances(actual)[(0, 1)][:2] == (25_000, 0)
    assert actual.metadata["package_cash_budget_v1"]["scopes"] == ((7, 0, 0, 50_000, (1, 2, 3)),)


def pending_cancel_budget():
    raw = market_request(
        (20_000, 6_000, 6_000), (opportunity(0, 0, 1, 5, 2, 5_000), opportunity(1, 0, 1, 12, 2, 6_000)),
        starts=(2, 8, 8),
    )
    cancel = OrderExecutionScheduledCommand(
        command=OrderExecutionCommand(command_id=90, action="cancel", order_id=100_000),
        event_id=7_001, source_id=700, source_sequence=1, economic_at=7, available_at=7, received_at=7,
    )
    original = raw.order_bundle.package_bundle
    early, competing, after_cancel = original.plans
    after_cancel = replace(after_cancel, nodes=(replace(after_cancel.nodes[0], not_before=10),))
    raw = replace(raw, order_bundle=replace(
        raw.order_bundle, scheduled_commands=(cancel,),
        package_bundle=replace(original, plans=(early, competing, after_cancel)),
    ))
    return apply_budgets(raw, budget(7, 50_000, (1, 2, 3)))


def test_partial_execution_and_pending_cancel_share_the_allocation_until_effective():
    value = pending_cancel_budget()
    pending = run(replace(value, as_of=8))
    assert balances(pending)[(0, 0)][:2] == (60_000, 30_000)
    assert filled_package_lots(pending)[1] == 5_000
    assert rejections(pending) == {200_000: "PACKAGE_INTERNAL_CASH_LIMIT"}

    result = run(value)
    assert filled_package_lots(result) == {1: 5_000, 2: 0, 3: 6_000}
    assert balances(result)[(0, 0)][:2] == (78_000, 0)
    assert rejections(result) == {200_000: "PACKAGE_INTERNAL_CASH_LIMIT"}


def test_overlapping_book_and_portfolio_limits_and_a_physical_wallet_refusal():
    tape = (opportunity(0, 0, 1, 5, 2, 50_000),)
    raw = market_request((10_000, 10_000, 10_000, 10_000), tape)
    value = apply_budgets(raw, budget(10, 50_000, (1, 2, 3, 4)), budget(11, 30_000, (1, 2)))
    result = run(value)
    assert rejections(result) == {200_000: "PACKAGE_INTERNAL_CASH_LIMIT", 400_000: "PACKAGE_INTERNAL_CASH_LIMIT"}
    assert filled_package_lots(result) == {1: 10_000, 2: 0, 3: 10_000, 4: 0}
    assert balances(result)[(0, 0)][:2] == (60_000, 0)

    unfunded = apply_budgets(market_request((10_000,), tape, opening=10_000), budget(10, 50_000, (1,)))
    assert rejections(run(unfunded)) == {100_000: "INSUFFICIENT_NATIVE_CURRENCY"}


def test_budget_binding_rejects_bad_account_legacy_schema_and_duplicate_scope():
    raw = market_request((10_000,), (opportunity(0, 0, 1, 5, 2, 10_000),))
    policy = budget(5, 50_000, (1,))
    with pytest.raises(ValueError, match="same account"):
        apply_budgets(raw, replace(policy, account=1))
    with pytest.raises(ValueError, match="scope_id"):
        apply_budgets(raw, policy, policy)

    forged = apply_budgets(raw, policy)
    object.__setattr__(forged.order_bundle.package_bundle, "schema_version", 1)
    assert_raw_guard(forged, match="package cash_budgets requires schema 3")


def test_budget_preserves_spent_cash_and_pending_release_after_cold_restore():
    value = replace(pending_cancel_budget(), carry_bundle=CarryBundle(()))
    orders = value.order_bundle
    prefix = replace(value, as_of=8, order_bundle=replace(
        orders, opportunities=tuple(row for row in orders.opportunities if row.available_at <= 8),
    ))
    root = FinancialExecutionRequestV1(financial=audited(prefix))
    full = FinancialExecutionRequestV1(financial=audited(value))
    with NativeFinancialStreamSessionV2(root) as stream:
        _advance(stream)
        checkpoint = stream.checkpoint(caller_schema="oma.cash-budget.v1", caller_state=b"cash")
    restored, state = NativeFinancialStreamSessionV2.restore(
        root, checkpoint, expected_sha256=sha256(checkpoint).hexdigest(), caller_schema="oma.cash-budget.v1",
    )
    with restored:
        assert state == b"cash"
        restored.append(full, expected_generation=0)
        _advance(restored)
        resumed = restored.result(finalize=True)
    fresh = run(value)
    assert balances(resumed) == balances(fresh)
    assert filled_package_lots(resumed) == {1: 5_000, 2: 0, 3: 6_000}
    assert rejections(resumed) == {200_000: "PACKAGE_INTERNAL_CASH_LIMIT"}
