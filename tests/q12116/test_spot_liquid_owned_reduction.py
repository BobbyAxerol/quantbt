"""Native spot reduce-only separates liquid owned inventory from base debt."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.liquidity_execution import (
    LiquidityExecutionBundle, LiquidityExecutionEvent, LiquidityExecutionLevel, LiquidityExecutionProfile,
)
from quantbt.core.order_execution import OrderExecutionOpportunity

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_recorded_spot_reduce_integrity import _inputs, _native_rows
from .test_recorded_working_quantity_native import simulate


def _financial(owned, *, liability='accrue_interest', base_fee=False):
    request = _inputs(opening_base=owned, late_fee_currency=int(base_fee))
    quote, base = request.currencies
    return replace(request, currencies=(quote, replace(base, principal_limit=4)), operations=(
        FinancialOperation(70, 70, 'borrow', (0, 1, 2), 0, 0),
        FinancialOperation(71, 71, liability, (0, 1, 1), 3, 3),
    ))


def _native_book(native):
    by_currency = {row['currency']: row for row in _native_rows(native, 'account.terminal_balances')}
    base = by_currency[1]
    ops = _native_rows(native, 'account.operations')
    sales = [(r['operation_id'], r['base_count'], r['price'], r['economic_at'], r['available_at'])
             for r in ops if r['kind'] == 'SpotFill']
    return (by_currency[0]['available'], base['available'], base['reserved'],
            base['principal'], base['interest'], base['payable']), sales


@pytest.mark.parametrize('liability', ('accrue_interest', 'accrue_payable'))
def test_recorded_spot_reduction_leaves_base_for_accrued_liabilities(liability):
    held_debt = (1, 0) if liability == 'accrue_interest' else (0, 1)
    clean, sales = _native_book(simulate(_financial(3, liability=liability)).native)
    assert clean == (309, 3, 0, 2, *held_debt)
    assert sales == [(21, -1, '105', 8, 8), (22, -1, '106', 10, 15)]

    with pytest.raises(ValueError, match='recorded spot reduce-only execution exceeds owned base') as failed:
        simulate(_financial(2, liability=liability))
    stopped, sales = _native_book(failed.value.quantbt_financial_partial)
    assert stopped == (204, 3, 0, 2, *held_debt)
    assert sales == [(21, -1, '105', 8, 8)]


@pytest.mark.parametrize('owned,base_fee,expected', (
    (0, False, (100, 2, 0, 2, 1, 0)),
    (2, False, (205, 3, 0, 2, 1, 0)),
    (3, False, (310, 3, 0, 2, 1, 0)),
    (3, True, (206, 3, 0, 2, 1, 0)),
))
def test_modeled_spot_reduction_caps_lots_by_owned_base_and_fill_fee(owned, base_fee, expected):
    request = _financial(owned)
    orders = request.order_bundle
    entry = replace(orders.scheduled_commands[0], economic_at=4, available_at=4, received_at=4)
    binding, = orders.instruments
    if base_fee:
        fee = replace(binding.taker_fees[0], currency=1)
        binding = replace(binding, maker_fees=(fee,), taker_fees=(fee,))
    opportunity = OrderExecutionOpportunity(event_id=800, source_id=800, source_sequence=1,
        economic_at=5, available_at=5, received_at=5, liquidity_id=800, symbol=0, side=-1,
        price_ticks=106, lots=2, role='taker', maximum_age_ns=0)
    request = replace(request, order_bundle=replace(orders, scheduled_commands=(entry,),
        opportunities=(opportunity,), recorded_reports=(), instruments=(binding,)))
    holdings, sales = _native_book(simulate(request).native)
    assert holdings == expected
    expected_lots = 0 if owned == 0 else 2 if owned == 3 and not base_fee else 1
    assert [(count, price, at, known) for _, count, price, at, known in sales] == (
        [(-expected_lots, '106', 5, 5)] if expected_lots else [])


@pytest.mark.parametrize('owned,tif,quote,base,prices', (
    (4, 'ioc', 206, 4, ['106']),
    (4, 'fok', 100, 6, []),
    (5, 'fok', 311, 3, ['106', '105']),
))
def test_depth_spot_reduction_sums_base_fees_and_preserves_fok_atomicity(owned, tif, quote, base, prices):
    request = _financial(owned)
    order = request.order_bundle
    entry = order.scheduled_commands[0]
    entry = replace(entry, economic_at=4, available_at=4, received_at=4, command=replace(entry.command, tif=tif))
    binding, = order.instruments
    fee = replace(binding.taker_fees[0], currency=1)
    binding = replace(binding, maker_fees=(fee,), taker_fees=(fee,))
    profile = LiquidityExecutionProfile(revision=1, model_id=1, fidelity='synthetic', maximum_age_ns=100)
    event = LiquidityExecutionEvent(event_id=800, source_id=800, source_sequence=1, economic_at=1,
        available_at=1, received_at=1, symbol=0, epoch=1, sequence=1, kind='snapshot', levels=tuple(
            LiquidityExecutionLevel(side=1, price_ticks=price, lots=1) for price in (106, 105)))
    request = replace(request, order_bundle=replace(order, scheduled_commands=(entry,), recorded_reports=(),
        instruments=(binding,), liquidity_bundle=LiquidityExecutionBundle(profile=profile, events=(event,))))
    native = simulate(request).native
    holdings, sales = _native_book(native)
    assert holdings == (quote, base, 0, 2, 1, 0)
    assert [(count, px, at, known) for _, count, px, at, known in sales] == [(-1, px, 4, 4) for px in prices]
    book = native.order_execution.liquidity
    assert dict(zip(book.counter_names, book.counters, strict=True))['lots_consumed'] == len(prices)


def test_cash_fee_revision_cannot_reduce_base_backing_below_accrued_debt():
    original = _financial(4)
    fee = FinancialOperation(65, 65, 'fee', (0,), 4, 4, fees=((1, 1, 900),), definition_revision=1)
    original = replace(original, operations=(*original.operations, fee))
    assert _native_book(simulate(original).native)[0] == (309, 3, 0, 2, 1, 0)

    revised = replace(fee, available_at=16, fees=((1, 2, 900),), revision=1)
    correction = FinancialOperation(270, 65, 'correction', (65,), 16, 16, revision=1,
        definition_revision=1, replacement=revised)
    with pytest.raises(ValueError, match='fill correction would invalidate an owned spot reduce-only execution') as error:
        simulate(FinancialExecutionRequestV1(financial=replace(original, operations=(*original.operations, correction))))
    holdings, sales = _native_book(error.value.quantbt_financial_partial)
    assert holdings == (309, 3, 0, 2, 1, 0)
    assert sales == [(21, -1, '105', 8, 8), (22, -1, '106', 10, 15)]


@pytest.mark.parametrize('owned,base_fee', ((2, False), (3, True), (3, False)))
def test_base_debt_and_fee_survive_restore_before_late_recorded_fill(owned, base_fee):
    full = _financial(owned, base_fee=base_fee)
    initial = replace(full.order_bundle, recorded_reports=full.order_bundle.recorded_reports[:1])
    request = FinancialExecutionRequestV1(financial=replace(full, as_of=14, order_bundle=initial))
    config = dict(execution_source='recorded_reports')
    with NativeFinancialStreamSessionV2(request, **config) as original:
        _advance(original)
        checkpoint = original.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    restored, caller = NativeFinancialStreamSessionV2.restore(request, checkpoint,
        expected_sha256=sha256(checkpoint).hexdigest(), caller_schema=CALLER_SCHEMA, **config)
    with restored:
        assert caller == CALLER_BYTES
        assert restored.continuation_work()['inherited_nonzero_fills'] == 1
        restored.append(FinancialExecutionRequestV1(financial=full), expected_generation=0)
        if owned == 2 or base_fee:
            with pytest.raises(ValueError, match='recorded spot reduce-only execution exceeds owned base'):
                _advance(restored)
            assert restored.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        else:
            assert _advance(restored) == [17, 30]
            assert restored.continuation_work()['physical_suffix'].original_nonzero_fills == 1
            assert _native_book(restored.result(finalize=True).native)[0] == (309, 3, 0, 2, 1, 0)
