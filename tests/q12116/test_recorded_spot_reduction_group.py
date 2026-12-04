"""A working spot reduction must keep its entire remainder backed after correction."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionFee
from tests.orders_q12108.test_public_recorded_reports import endpoint, fact, report

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance, _restore
from .test_recorded_correction_group import spot
from .test_recorded_spot_reduce_integrity import _native_rows


def reduction(
    horizon=40, *, opening_base=315, filled=2, corrected_fee=10, suffix=False, liability=None, competing=False,
):
    source = spot().financial
    orders = source.order_bundle
    first, second, correction, retry = orders.recorded_reports
    originals = tuple(replace(row, operation=replace(row.operation,
        payload=(0, 1, 0, -100), fees=((1, 5, 701),))) for row in (first, second))
    updated = []
    for index, member in enumerate(correction.members):
        replacement = replace(member.operation.replacement, payload=(0, 1, 0, -100 * filled if not index else 0),
                              price="11" if not index else "10",
                              fees=((1, corrected_fee, 701),) if not index and corrected_fee else ())
        updated.append(replace(member, quantity_lots=filled, operation=replace(member.operation, replacement=replacement)))
    correction = replace(correction, members=tuple(updated), through_quantity_lots=filled)
    rows = (*originals, correction, replace(correction, event_id=retry.event_id, source_id=retry.source_id))
    if suffix:
        sale = fact(1002, 22, lots=filled - 3, ticks=1200, fees=((1, 5 * (3 - filled), 701),))
        rows = (*rows, report(102, 22, 3, operation=sale, received=34))
    place, = orders.scheduled_commands
    place = replace(place, command=replace(place.command, side=-1, reduce_only=True))
    commands = (place,)
    if competing:
        commands += (replace(place, event_id=9, source_id=109, economic_at=2,
            available_at=2, received_at=2, command=replace(place.command, command_id=20,
                order_id=20, task_id=20, demand_count=1)),)
    fee = OrderExecutionFee(currency=1, basis="native_per_lot", rate="0.05", minimum_count=5)
    maker = replace(fee, rate="0.04", minimum_count=4)
    instrument, = orders.instruments
    instrument = replace(instrument, maker_fees=(maker,), taker_fees=(fee,), upper_price_ticks=1200)
    orders = replace(orders, scheduled_commands=commands, instruments=(instrument,),
                     recorded_reports=tuple(row for row in rows if row.available_at <= horizon))
    operations = ()
    currencies = source.currencies
    if liability:
        currencies = (currencies[0], replace(currencies[1], principal_limit=100))
        operations = (FinancialOperation(70, 70, "borrow", (0, 1, 100), 3, 3),
                      FinancialOperation(71, 71, liability, (0, 1, 1), 17, 17))
    opening = (*source.opening_balances, (0, 1, (opening_base, 0, 0, 0, 0, 0, 0)))
    return FinancialExecutionRequestV1(financial=replace(source, as_of=horizon, order_bundle=orders,
        opening_balances=opening, currencies=currencies, operations=tuple(op for op in operations if op.available_at <= horizon)))


def book(native):
    balances = {row["currency"]: row for row in _native_rows(native, "account.terminal_balances")}
    base = balances[1]
    reservations = _native_rows(native, "account.terminal_reservations")
    resources = _native_rows(native, "account.terminal_reservation_resources")
    held = {row["reservation_id"]: row["count"] for row in resources if row["currency"] == 1}
    owners = sorted((row["parent_id"], held[row["reservation_id"]]) for row in reservations if row["reservation_id"] in held)
    return (balances[0]["available"], base["available"], base["reserved"],
            base["principal"], base["interest"], base["payable"]), owners


@pytest.mark.parametrize(("opening_base", "filled", "fee", "quote", "reserved"), [
    (315, 2, 10, 102200, 105),
    (316, 2, 11, 102200, 105),
    (315, 1, 5, 101100, 210),
    (315, 3, 15, 103300, 0),
], ids=["own-token", "refill-with-free-base", "restore-busted-lot", "terminal"])
def test_reduction_group_reconciles_the_entire_working_remainder(opening_base, filled, fee, quote, reserved):
    result = endpoint().simulate(financial_request=reduction(
        opening_base=opening_base, filled=filled, corrected_fee=fee))
    assert book(result.native) == ((quote, 0, reserved, 0, 0, 0), [(10, reserved)] if reserved else [])
    order = result.native.order_execution
    assert tuple(order.order_quantities.reshape(-1, 8)[0][:5]) == (3, 3, filled, 3 - filled, 3 - filled)
    assert (order.original_fill_count, order.correction_count) == (2, 1)
    assert order.report_fill_delta_lots[-1] == filled - 2
    assert sum(order.report_fee_counts) == fee
    assert order.report_times.reshape(-1, 3)[-1].tolist() == [11, 20, 29]


@pytest.mark.parametrize(("case", "expected", "owners"), [
    ("interest", (102000, 100, 105, 100, 1, 0), [(10, 105)]),
    ("payable", (102000, 100, 105, 100, 0, 1), [(10, 105)]),
    ("competing-order", (102000, 0, 210, 0, 0, 0), [(10, 105), (20, 105)]),
    ("split-fee", (102000, 0, 105, 0, 0, 0), [(10, 105)]),
])
def test_reduction_group_refuses_unbacked_working_base_and_preserves_previous_state(case, expected, owners):
    options = {
        "interest": {"liability": "accrue_interest"},
        "payable": {"liability": "accrue_payable"},
        "competing-order": {"opening_base": 420, "corrected_fee": 11, "competing": True},
        "split-fee": {"corrected_fee": 11},
    }
    request = reduction(**options[case])
    with pytest.raises(ValueError, match="recorded correction group exceeds owned working spot inventory") as failure:
        endpoint().simulate(financial_request=request)
    native = failure.value.quantbt_financial_partial
    assert book(native) == (expected, owners)
    assert (native.order_execution.original_fill_count, native.order_execution.correction_count) == (2, 0)
    assert {row["operation_id"] for row in _native_rows(native, "account.operations")}.isdisjoint({1200, 1201})


def test_reduction_group_does_not_treat_unpriced_remainder_as_a_zero_reserve():
    request = reduction(opening_base=420, filled=3, corrected_fee=15)
    financial = request.financial
    bundle = financial.order_bundle
    instrument, = bundle.instruments
    quote, base = financial.currencies
    place, = bundle.scheduled_commands
    # The maker fee is half a native quantum per lot, so maker fills need even lot counts.
    fee = replace(instrument.maker_fees[0], rate="0.005", minimum_count=0)
    orders = replace(bundle, instruments=(replace(instrument, maker_fees=(fee,)),),
        scheduled_commands=(replace(place, command=replace(place.command, demand_count=4)),))
    request = FinancialExecutionRequestV1(financial=replace(financial, order_bundle=orders,
        currencies=(quote, replace(base, rounding="exact"))))
    with pytest.raises(ValueError, match="recorded correction group has off-grid working spot remainder") as failure:
        endpoint().simulate(financial_request=request)
    native = failure.value.quantbt_financial_partial
    assert book(native) == ((102000, 0, 210, 0, 0, 0), [(10, 210)])
    assert (native.order_execution.original_fill_count, native.order_execution.correction_count) == (2, 0)


@pytest.mark.parametrize("horizon", [19, 20])
def test_reduction_group_restores_owned_inventory_and_executes_one_suffix_fill(horizon):
    request = reduction(horizon, opening_base=316, corrected_fee=11, suffix=True)
    with NativeFinancialStreamSessionV2(request, execution_source="recorded_reports") as owner:
        _advance(owner)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(request, None, packet) as owner:
        assert owner.continuation_work()["inherited_nonzero_fills"] == 2
        owner.append(reduction(opening_base=316, corrected_fee=11, suffix=True), expected_generation=0)
        clocks = _advance(owner)
        assert list(clocks).count(29) == 1 and clocks[-1] == 34
        result = owner.result(finalize=True)
        assert book(result.native) == ((103400, 0, 0, 0, 0, 0), [])
        assert owner.continuation_work()["physical_suffix"].original_nonzero_fills == 1
        assert result.native.order_execution.correction_count == 1
        assert sum(result.native.order_execution.report_fee_counts) == 16
