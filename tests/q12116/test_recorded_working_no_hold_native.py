"""Correct native working reduce-only orders with empty or newly funded holds."""

from dataclasses import replace

import pytest

from quantbt.core.financial_replay import FinancialOperation

from .test_recorded_working_quantity_native import linear_account, simulate, working_linear_request


def no_hold_request(side, lots, *, new_long_price=None, opening_cash=100):
    request = working_linear_request(lots, 0, horizon=11)
    financial = request.financial
    bundle = financial.order_bundle
    long = side == "long"
    direction = -1 if long else 1
    original_price, revised_price, limit = (115, 114, 110) if long else (85, 86, 90)
    scheduled, = bundle.scheduled_commands
    command = replace(scheduled.command, side=direction, price_ticks=limit)
    original, correction = bundle.recorded_reports
    fill = replace(original.operation, payload=(0, 0, direction), price=str(original_price), fees=())
    revised = replace(correction.operation.replacement, payload=(0, 0, direction * lots),
        price=str(revised_price), fees=())
    reports = (replace(original, operation=fill, price_ticks=original_price),
        replace(correction, operation=replace(correction.operation, replacement=revised), price_ticks=revised_price))
    binding, = bundle.instruments
    binding = replace(binding, maker_fees=(), taker_fees=())
    operations = ()
    if new_long_price is not None:
        operations = (FinancialOperation(14, 14, "position_fill", (0, 0, 1), 6, 6,
            price=str(new_long_price), definition_revision=1),)
    updated = replace(financial, opening_positions=((0, 0, -4 * direction, 100., 0),),
        opening_balances=((0, 1, (opening_cash, 0, 0, 0, 0, 0, 0)),), operations=operations,
        order_bundle=replace(bundle, scheduled_commands=(replace(scheduled, command=command),),
            instruments=(binding,), recorded_reports=reports))
    return replace(request, financial=updated, handshake=replace(request.handshake, required_capabilities=(
        *request.handshake.required_capabilities, "order_recorded_working_linear_no_hold_correction_v1")))


@pytest.mark.parametrize("side,sign", [("long", 1), ("short", -1)])
@pytest.mark.parametrize("lots,pnl", [(2, 28), (1, 14), (0, 0)])
def test_profitable_linear_working_correction_leaves_no_empty_hold(side, sign, lots, pnl):
    native = simulate(no_hold_request(side, lots)).native
    assert linear_account(native) == (sign * (4 - lots), pnl, 100 + pnl, 0)
    assert (native.order_execution.original_fill_count, native.order_execution.correction_count) == (1, 1)
    operations = native.financial_audit_page_v1("account.operations", 0, 16, 4096)["rows"]
    assert all(row["kind"] not in {"Reserve", "Release"} for row in operations)


def test_working_correction_atomically_creates_a_new_required_hold():
    native = simulate(no_hold_request("long", 2, new_long_price=150)).native
    assert linear_account(native) == (3, 28, 121, 7)
    assert native.order_execution.correction_count == 1


def test_working_correction_without_funds_preserves_the_original_zero_hold():
    with pytest.raises(ValueError, match="InsufficientSpendable") as failure:
        simulate(no_hold_request("long", 2, new_long_price=300, opening_cash=0))
    native = failure.value.quantbt_financial_partial
    assert linear_account(native) == (4, 15, 15, 0)
    assert native.order_execution.correction_count == 0
