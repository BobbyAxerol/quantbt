"""Retire a recorded owner's working orders in the native product expiry transaction."""
import builtins
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_replay import native_financial_module
from quantbt.core.financial_stream_binding import FinancialInputClockV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_risk_observations import RECORDED_LINEAR_PRODUCT_RETIREMENT_CAPABILITY

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance, _restore
from .test_physical_action_receipts import _run
from .test_physical_late_product_restatement import _assert_terminal, _balances, _claim, _rows, request_at
from .test_recorded_spot_reduce_integrity import _native_rows

RETIRE = "expiry_retire_orders_v1"


def expiry_request(horizon, *, cross, overpaid=False, legacy=False, late=False, second_live=False,
                   report_limit=None):
    source, plan = request_at(horizon, cross=cross, overpaid=overpaid)
    financial = source.financial
    bundle = financial.order_bundle
    alpha, beta = bundle.scheduled_commands
    alpha = replace(alpha, command=replace(alpha.command, demand_count=4))
    operations = list(financial.operations)
    if second_live:
        beta = replace(beta, command=replace(beta.command, demand_count=2))
        operations[1] = replace(operations[1], payload=(1, 0, 2))
    profile = bundle.profile if report_limit is None else replace(bundle.profile, maximum_reports_per_order=report_limit)
    products = financial.product_bundle
    events = tuple(
        replace(event, kind=event.kind if legacy else RETIRE,
                available_at=event.available_at + 1 if late else event.available_at)
        if event.kind == "expiry" else event
        for event in products.events
    )
    finance = replace(financial, operations=tuple(operations), product_bundle=replace(products, events=events),
        order_bundle=replace(bundle, profile=profile, scheduled_commands=(alpha, beta)))
    request = FinancialExecutionRequestV1(financial=finance)
    caps = tuple(sorted({*source.handshake.required_capabilities, *request.handshake.required_capabilities}))
    return replace(request, handshake=replace(request.handshake, required_capabilities=caps)), plan


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize("omission", ["order-bundle", "risk-plan"])
@pytest.mark.parametrize("form", ["bare", "typed", "mapping"])
def test_missing_retirement_authority_is_refused_at_every_ingress(monkeypatch, cross, omission, form):
    request, _ = expiry_request(21, cross=cross)
    financial = request.financial
    orders = financial.order_bundle
    broken = replace(financial, order_bundle=None if omission == "order-bundle" else
                     replace(orders, risk_observation_plan=None))
    original_import = builtins.__import__

    def check_import(name, *args, **kwargs):
        if name == "_quantbt_native":
            pytest.fail("retirement authority must be checked before importing _quantbt_native")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", check_import)
    message = ("cross gross order margin requires live V2 ordinary or depth orders"
               if cross and omission == "risk-plan" else
               "product expiry retirement requires recorded gross order risk authority")
    with pytest.raises(ValueError, match=message):
        if form == "typed":
            supplied = replace(request, financial=broken)
        elif form == "mapping":
            supplied = {"schema_version": 1, "handshake": request.handshake, "financial": broken}
        else:
            supplied = broken
        native_financial_module(supplied)


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize("late", [False, True], ids=["on-time", "late"])
def test_product_expiry_retires_open_leaves_and_releases_native_cash(cross, late):
    request, plan = expiry_request(21, cross=cross, late=late)
    assert RECORDED_LINEAR_PRODUCT_RETIREMENT_CAPABILITY in request.handshake.required_capabilities
    result = _run(request, plan)
    assert _balances(result)[0, 1] == (90, 0, 11, 0)
    assert _claim(result) == (16, 11, 0)
    assert all(row["lots"] == 0 for row in _rows(result, "account.terminal_positions"))
    order = result.native.order_execution
    assert order.order_quantities.reshape(-1, 8)[0].tolist()[:6] == [4, 4, 2, 2, 0, 0]
    assert order.order_quantities.reshape(-1, 8)[0][6] == 2
    select = [i for i, reason in enumerate(order.report_reasons) if reason == "PRODUCT_EXPIRY_RETIREMENT"]
    assert len(select) == 1
    row, = select
    assert order.report_ids.reshape(-1, 6)[row][1] == 10
    assert order.report_times.reshape(-1, 3)[row].tolist() == [16, 17 if late else 16, 18]
    assert (order.original_fill_count, order.correction_count) == (3, 0)
    receipts = result.native.financial_action_receipt_frontier_v1()["rows"]
    assert sorted((row[3], row[4], row[5]) for row in receipts if row[1] == 2003 and row[3] is not None) == [(10, 0, 18)]
    ops = [r for r in _rows(result, "account.operations") if r["parent_row"] is None]
    expiry, = [r for r in ops if r["kind"] == "PositionSettlement"]
    release, = [r for r in ops if r["kind"] == "Release" and r["causation_id"] == expiry["operation_id"]]
    assert release["available_at"] == expiry["available_at"]


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize("overpaid", [False, True], ids=["receivable", "overpayment"])
def test_historical_fill_correction_does_not_reopen_expired_remainder(cross, overpaid):
    request, plan = expiry_request(35, cross=cross, overpaid=overpaid)
    result = _run(request, plan).with_action_fx_basis(request)
    _assert_terminal(result, overpaid=overpaid, cross=cross)
    order = result.native.order_execution
    assert order.order_quantities.reshape(-1, 8)[0][2:7].tolist() == [3, 1, 0, 0, 1]
    assert order.correction_count == 1
    assert order.report_reasons.count("PRODUCT_EXPIRY_RETIREMENT") == 1


def test_expiry_for_one_physical_owner_leaves_another_owners_order_live():
    request, plan = expiry_request(21, cross=True, second_live=True)
    result = _run(request, plan)
    order = result.native.order_execution
    assert order.order_quantities.reshape(-1, 8)[:2, 4].tolist() == [0, 1]
    positions = {row["account"]: row["lots"] for row in _rows(result, "account.terminal_positions")}
    assert positions == {0: 0, 1: 1}
    assert order.report_reasons.count("PRODUCT_EXPIRY_RETIREMENT") == 1


def test_expiry_receipt_capacity_failure_keeps_position_claim_and_hold_unmodified():
    previous, plan = expiry_request(15, cross=False, report_limit=3)
    control = _run(previous, plan)
    request, _ = expiry_request(21, cross=False, report_limit=3)
    with pytest.raises(ValueError, match="Capacity") as failure:
        _run(request, plan)
    partial = failure.value.quantbt_financial_partial
    for table in ("account.terminal_positions", "account.terminal_balances", "account.terminal_reservations"):
        assert _native_rows(partial, table) == _rows(control, table)
    assert partial.order_execution.order_quantities.reshape(-1, 8)[0, 4] == 2
    assert not any(row["kind"] == "PositionSettlement" for row in _native_rows(partial, "account.operations"))


def test_ordinary_expiry_keeps_recorded_legacy_hold_policy():
    request, plan = expiry_request(21, cross=False, legacy=True)
    assert RECORDED_LINEAR_PRODUCT_RETIREMENT_CAPABILITY not in request.handshake.required_capabilities
    result = _run(request, plan)
    assert _balances(result)[0, 1] == (70, 20, 11, 0)
    assert result.native.order_execution.order_quantities.reshape(-1, 8)[0, 4] == 2


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize("omit_bundle", [False, True], ids=["missing-risk-plan", "missing-order-bundle"])
def test_bare_expiry_requires_recorded_authority_before_native_import(monkeypatch, cross, omit_bundle):
    request, _ = expiry_request(21, cross=cross)
    bare = request.financial
    orders = None if omit_bundle else replace(bare.order_bundle, risk_observation_plan=None)
    incomplete = replace(bare, order_bundle=orders)
    import_module = builtins.__import__

    def forbid_native(name, *args, **kwargs):
        if name == "_quantbt_native":
            pytest.fail("expiry authority must be checked before loading the native module")
        return import_module(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", forbid_native)
    error = ("cross gross order margin requires live V2 ordinary or depth orders"
             if cross and not omit_bundle else
             "product expiry retirement requires recorded gross order risk authority")
    with pytest.raises(ValueError, match=error):
        native_financial_module(incomplete)


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
def test_restore_expiry_before_receipt_and_restates_claim_on_actual_suffix(cross):
    root, plan = expiry_request(17, cross=cross, overpaid=True)
    with NativeFinancialStreamSessionV2(root, execution_source="recorded_reports", outcome_plan=plan) as owner:
        clocks = _advance(owner)
        assert 18 not in clocks
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, plan, packet) as owner:
        assert owner.continuation_work()["inherited_nonzero_fills"] == 5
        final, _ = expiry_request(35, cross=cross, overpaid=True)
        known = tuple(FinancialInputClockV2(operation_id=index, source_id=index, source_sequence=0) for index in (50, 51))
        owner.append(final, financial_clocks=known, expected_generation=0)
        clocks = _advance(owner)
        assert clocks.count(18) == 3
        assert owner.continuation_work()["physical_suffix"].original_nonzero_fills == 2
        outcome = owner.result(finalize=True).with_action_fx_basis((root, final))
        _assert_terminal(outcome, overpaid=True, cross=cross)
        rows = [row for row in outcome.native.financial_action_receipt_frontier_v1()["rows"] if row[1] == 2003]
        assert [(row[3], row[4], row[5]) for row in rows] == [(10, 0, 18), (None, 0, 18)]
        assert all(row[6] is not None for row in rows) and rows[0][6] != rows[1][6]
