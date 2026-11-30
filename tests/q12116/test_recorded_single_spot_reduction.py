"""A single recorded correction must fund the revised spot reduce-only remainder."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.orders_q12108.test_public_recorded_reports import endpoint

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance, _restore
from .test_recorded_cumulative_restatement import restatement
from .test_recorded_spot_reduction_group import book, reduction
from .test_recorded_spot_reduce_integrity import _native_rows


def single(
    horizon=40, *, amount=2, fee=5, older=False, opening_base=315, liability=None,
    competing=False, suffix=False,
):
    typed = reduction(opening_base=opening_base, filled=amount, liability=liability,
                      competing=competing, suffix=suffix)
    financial = typed.financial
    bundle = financial.order_bundle
    first, second, group, retry, *later = bundle.recorded_reports
    index = 0 if older else 1
    original = (first, second)[index]
    template = group.members[index].operation
    replacement = replace(original.operation, available_at=20, revision=1,
                          payload=(0, 1, 0, -100 * (amount - 1)),
                          price="11", fees=((1, fee, 701),) if fee else ())
    correction = replace(original, event_id=group.event_id, source_id=group.source_id,
                         report_id=110 + index, previous_report_id=original.report_id,
                         report_revision=1, quantity_lots=amount - 1 if older else amount,
                         available_at=20, received_at=29,
                         operation=replace(template, replacement=replacement))
    if older and amount != 2:
        correction = restatement(correction, through=second.report_id, total=amount)
    rows = (first, second, correction, replace(correction, event_id=retry.event_id, source_id=retry.source_id), *later)
    return FinancialExecutionRequestV1(financial=replace(
        financial, as_of=horizon, operations=tuple(op for op in financial.operations if op.available_at <= horizon),
        order_bundle=replace(bundle, recorded_reports=tuple(row for row in rows if row.available_at <= horizon))))


@pytest.mark.parametrize("older", [False, True], ids=["latest", "restated-older"])
@pytest.mark.parametrize(("opening_base", "amount", "fee", "cash", "held"), [
    (316, 2, 6, 102100, 105),
    (315, 1, 0, 101000, 210),
    (315, 3, 10, 103200, 0),
], ids=["fee-top-up", "bust", "terminal"])
def test_single_reduction_reserves_the_entire_revised_remainder(older, opening_base, amount, fee, cash, held):
    native = endpoint().simulate(financial_request=single(
        opening_base=opening_base, amount=amount, fee=fee, older=older)).native
    assert book(native) == ((cash, 0, held, 0, 0, 0), [(10, held)] if held else [])
    order = native.order_execution
    assert tuple(order.order_quantities.reshape(-1, 8)[0][:5]) == (3, 3, amount, 3 - amount, 3 - amount)
    assert (order.original_fill_count, order.correction_count) == (2, 1)
    assert order.report_fill_delta_lots[-1] == amount - 2
    assert sum(order.report_fee_counts) == 5 + fee
    assert order.report_times.reshape(-1, 3)[-1].tolist() == [10 if older else 11, 20, 29]


@pytest.mark.parametrize(("options", "balances", "owners"), [
    (dict(fee=6), (102000, 0, 105, 0, 0, 0), [(10, 105)]),
    (dict(fee=6, opening_base=420, competing=True), (102000, 0, 210, 0, 0, 0), [(10, 105), (20, 105)]),
    (dict(fee=6, liability="accrue_interest"), (102000, 100, 105, 100, 1, 0), [(10, 105)]),
    (dict(fee=6, liability="accrue_payable"), (102000, 100, 105, 100, 0, 1), [(10, 105)]),
], ids=["taker-bound", "competing-reserve", "interest", "payable"])
def test_single_reduction_refuses_an_unfunded_remainder(options, balances, owners):
    with pytest.raises(ValueError, match="working spot correction exceeds owned working spot inventory") as failure:
        endpoint().simulate(financial_request=single(**options))
    native = failure.value.quantbt_financial_partial
    assert book(native) == (balances, owners)
    assert (native.order_execution.original_fill_count, native.order_execution.correction_count) == (2, 0)
    assert {row["operation_id"] for row in _native_rows(native, "account.operations")}.isdisjoint({1200, 1201})


def test_single_reduction_refuses_an_off_grid_working_remainder():
    request = single(opening_base=420, amount=3, fee=10)
    financial = request.financial
    bundle = financial.order_bundle
    instrument, = bundle.instruments
    quote, base = financial.currencies
    place, = bundle.scheduled_commands
    maker = replace(instrument.maker_fees[0], rate="0.005", minimum_count=0)
    orders = replace(bundle, instruments=(replace(instrument, maker_fees=(maker,)),),
                     scheduled_commands=(replace(place, command=replace(place.command, demand_count=4)),))
    request = FinancialExecutionRequestV1(financial=replace(financial, order_bundle=orders,
        currencies=(quote, replace(base, rounding="exact"))))
    with pytest.raises(ValueError, match="working spot correction has off-grid working spot remainder") as failure:
        endpoint().simulate(financial_request=request)
    native = failure.value.quantbt_financial_partial
    assert book(native) == ((102000, 0, 210, 0, 0, 0), [(10, 210)])
    assert (native.order_execution.original_fill_count, native.order_execution.correction_count) == (2, 0)


@pytest.mark.parametrize("horizon", [19, 20])
def test_single_reduction_restores_one_correction_receipt_and_later_actual_fill(horizon):
    options = dict(opening_base=316, fee=6, suffix=True, older=True)
    request = single(horizon, **options)
    with NativeFinancialStreamSessionV2(request, execution_source="recorded_reports") as owner:
        _advance(owner)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(request, None, packet) as owner:
        assert owner.continuation_work()["inherited_nonzero_fills"] == 2
        owner.append(single(**options), expected_generation=0)
        clocks = _advance(owner)
        assert list(clocks).count(29) == 1 and clocks[-1] == 34
        result = owner.result(finalize=True)
        assert book(result.native) == ((103300, 0, 0, 0, 0, 0), [])
        assert owner.continuation_work()["physical_suffix"].original_nonzero_fills == 1
        assert result.native.order_execution.correction_count == 1
        assert sum(result.native.order_execution.report_fee_counts) == 16


def test_single_incremental_bust_rebuilds_the_actual_inventory_hold():
    financial = single(amount=1, fee=0).financial
    bundle = financial.order_bundle
    rows = tuple(
        replace(row, mode="incremental", cumulative_sequence=None,
                fill_id=row.previous_report_id or row.report_id,
                quantity_lots=0 if row.report_revision else 1,
                price_ticks=1100 if row.report_revision else 1000)
        for row in bundle.recorded_reports
    )
    request = FinancialExecutionRequestV1(financial=replace(
        financial, order_bundle=replace(bundle, profile=replace(bundle.profile, report_mode="incremental"),
                                        recorded_reports=rows)))
    native = endpoint().simulate(financial_request=request).native
    assert book(native) == ((101000, 0, 210, 0, 0, 0), [(10, 210)])
    assert (native.order_execution.original_fill_count, native.order_execution.correction_count) == (2, 1)
