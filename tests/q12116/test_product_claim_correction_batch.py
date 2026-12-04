"""Actual grouped corrections restate both native expiry claims atomically."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryEvent
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.product_lifecycle import ProductBundle, ProductEvent, ProductProfile

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance, _restore
from .test_physical_action_receipts import _actions, _inputs, _metrics, _run
from .test_physical_late_product_restatement import _balances, _rows
from .test_recorded_correction_batch import correction_leg, make_batch
from .test_recorded_cumulative_working_correction import cumulative
from .test_recorded_spot_reduce_integrity import _native_rows
from .test_recorded_working_quantity_native import LINEAR_CORRECTION

CAPABILITY = 'order_recorded_product_claim_correction_batch_v1'


def claim_batch(horizon=35, *, cross=False, authority=True, invalid=None, report_limit=None):
    source, plan = _inputs(horizon, cross=cross, with_fees=True)
    original = source.financial
    bundle = original.order_bundle
    commands = tuple(replace(row, command=replace(row.command, demand_count=2))
                     for row in bundle.scheduled_commands)
    fills = tuple(cumulative(row, 10, 1) for row in bundle.recorded_reports)
    legs = [
        correction_leg(fills[0], operation_id=410, updated_quantity=2, through_quantity=2,
                       price='115', fees=((0, 4, 700),), payload=(0, 0, -2)),
        correction_leg(fills[1], operation_id=411, updated_quantity=0, through_quantity=0,
                       price='93', fees=(), payload=(1, 0, 0)),
    ]

    def bind(leg, cause):
        member, = leg.members
        return replace(leg, members=(replace(member, operation=replace(member.operation, causation_id=cause)),))

    if authority:
        legs[0] = bind(legs[0], 2050)
        if invalid != 'missing-second':
            legs[1] = bind(legs[1], 2050 if invalid == 'wrong-second' else 2051)
    if invalid == 'stale-order':
        legs[1] = replace(legs[1], through_report_id=490)
    group = replace(make_batch(tuple(legs)), event_id=350, source_id=350)
    reports = (*fills, group, replace(group, event_id=351, source_id=351))
    profile = replace(bundle.profile, report_mode='cumulative', maximum_reports_per_order=(
        bundle.profile.maximum_reports_per_order if report_limit is None else report_limit))
    bundle = replace(bundle, scheduled_commands=commands, profile=profile,
                     recorded_reports=tuple(row for row in reports if row.available_at <= horizon))

    def carry(event, kind, payload, at, **fields):
        return CarryEvent(event, kind, payload, at, at, event, 0, **fields)

    events = (
        carry(1001, 'funding_entitlement', (0, 0, 1), 10, reference='100'),
        carry(1002, 'funding_payment', (1001,), 11, rate='0.02', received_at=13, causes=(1001,)),
        carry(1003, 'funding_entitlement', (1, 0, 1), 13, reference='100'),
        carry(1004, 'funding_payment', (1003,), 14, rate='0.02', received_at=15, causes=(1003,)),
    )

    def product(event, kind, payload, at, **fields):
        return ProductEvent(event, kind, payload, at, at, event, 0, **fields)

    products = [
        product(2000, 'definition', (), 0, profile=ProductProfile(0, 'linear_future', 0, 0, 15, 16, 16, 16, 16)),
        product(2001, 'fixing', (0, 16, 16, 1), 16, value='105'),
        product(2002, 'expiry_retire_orders_v1', (0, 0, 2001, 1), 16, received_at=18),
        product(2003, 'expiry_retire_orders_v1', (1, 0, 2001, 1), 16, received_at=18),
        product(2004, 'payment', (2002, 2), 17, received_at=21),
        product(2005, 'payment', (2003, 4), 19, received_at=22),
    ]
    if authority:
        products.append(product(2050, 'authorize_fill_restatement_v3', (410,), 20))
        if invalid != 'missing-second':
            products.append(product(2051, 'authorize_fill_restatement_v3', (411,), 20))
    products.extend((product(2052, 'payment', (2002, 2), 25, received_at=31),
                     product(2053, 'payment', (2003, 6), 26, received_at=32)))
    financial = replace(original,
        operations=tuple(replace(row, payload=(a, 0, 2)) for a, row in enumerate(original.operations)),
        order_bundle=bundle, carry_bundle=replace(original.carry_bundle,
            events=tuple(row for row in events if row.available_at <= horizon)),
        product_bundle=ProductBundle(tuple(row for row in products if row.available_at <= horizon)))
    typed = FinancialExecutionRequestV1(financial=financial)
    return replace(typed, handshake=replace(typed.handshake, required_capabilities=tuple(sorted({
        *typed.handshake.required_capabilities, *source.handshake.required_capabilities, LINEAR_CORRECTION,
    })))), plan


def claims(result):
    return {row['claim_id']: (row['amount'], row['remaining'], row['revision'])
            for row in _rows(result, 'carry.products.claims')}


def assert_claim_batch(result, *, horizon):
    assert claims(result) == ({2002: (0, 0, 1), 2003: (10, 0, 1)} if horizon >= 26
                              else {2002: (0, -2, 1), 2003: (10, 6, 1)})
    assert _balances(result) == ({(0, 0): (124, 0, 0, 0), (1, 0): (108, 0, 0, 0)} if horizon >= 26
                                 else {(0, 0): (126, 0, 0, 2), (1, 0): (102, 0, 6, 0)})
    orders = result.native.order_execution
    assert (orders.original_fill_count, orders.correction_count) == (2, 2)
    assert orders.order_quantities.reshape(-1, 8)[:, 2].tolist() == [2, 0]
    assert orders.order_quantities.reshape(-1, 8)[:, 4].tolist() == [0, 0]
    assert [(row['entitlement_id'], row['lots']) for row in _rows(result, 'carry.entitlements')] == [(1001, 1), (1003, 1)]
    assert [row['amount'] for row in _rows(result, 'carry.funding_payments')] == [-2, -2]
    operations = [row for row in _rows(result, 'account.operations') if row['parent_row'] is None]
    changes = sorted((r['causation_id'], r['settlement_id'], r['previous_total'], r['revised_total'],
                      r['previous_remaining'], r['revised_remaining'])
                     for r in operations if r['kind'] == 'ModeledSettlementRevisionV3')
    assert changes == [(410, 2002, 5, 0, 3, -2), (411, 2003, 5, 10, 1, 6)]
    assert sorted((row['operation_id'], row['causation_id']) for row in operations if row['kind'] == 'Correction') == [
        (410, 350), (411, 350)]
    trace = result.native.product_trace_metadata.reshape(-1, 10)
    assert [(int(row[0]), int(row[4])) for row in trace if row[3] == 9] == [(2050, 410), (2051, 411)]
    by_action = list(_actions(result).values())
    assert [row['native_net_counts'] for row in by_action] == [{0: 24}, {0: 8}]
    assert [row['completion']['terminal_at_ns'] for row in by_action] == [
        31 if horizon >= 31 else None, 32 if horizon >= 32 else None]
    metrics = _metrics(result)
    assert tuple(metrics[key] for key in ('closed_count', 'net_pnl', 'allocated_fee',
                                          'allocated_funding_cost', 'win_rate')) == (
        (2, 32, 4, 4, 1.) if horizon >= 32 else (1, 24, 4, 2, 1.) if horizon >= 31 else (0, 0, 0, 0, None))


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('horizon', (20, 31, 35))
def test_claim_batch_keeps_expiry_funding_and_actual_receipt_authority(cross, horizon):
    request, plan = claim_batch(horizon, cross=cross)
    assert CAPABILITY in request.handshake.required_capabilities
    assert_claim_batch(_run(request, plan), horizon=horizon)


@pytest.mark.parametrize('invalid', ('missing-second', 'wrong-second', 'stale-order'))
def test_one_invalid_member_leaves_both_positions_claims_and_cash_untouched(invalid):
    original = _run(*claim_batch(19, cross=True))
    with pytest.raises(ValueError, match='UnsupportedCorrection|invalid order lifecycle transition') as failure:
        _run(*claim_batch(20, cross=True, invalid=invalid))
    native = failure.value.quantbt_financial_partial
    assert native.order_execution.correction_count == 0
    for table in ('account.terminal_balances', 'account.terminal_positions'):
        assert _native_rows(native, table) == _rows(original, table)
    assert native.product_pending_claims.tolist() == original.native.product_pending_claims.tolist()
    assert all(row['kind'] not in ('Correction', 'ModeledSettlementRevisionV3')
               for row in _native_rows(native, 'account.operations'))


def test_receipt_capacity_failure_after_staged_claims_does_not_commit_the_group():
    original = _run(*claim_batch(19, report_limit=3))
    with pytest.raises(ValueError, match='Capacity') as failure:
        _run(*claim_batch(20, report_limit=3))
    native = failure.value.quantbt_financial_partial
    assert native.order_execution.correction_count == 0
    assert native.product_pending_claims.tolist() == original.native.product_pending_claims.tolist()
    assert _native_rows(native, 'account.terminal_balances') == _rows(original, 'account.terminal_balances')


def test_unrelated_product_authority_does_not_change_the_batch_capability():
    request, _ = claim_batch(20, authority=False)
    finance = request.financial
    unrelated = ProductEvent(2050, 'authorize_fill_restatement_v3', (499,), 20, 20, 2050, 0)
    finance = replace(finance, product_bundle=replace(finance.product_bundle,
        events=(*finance.product_bundle.events, unrelated)))
    assert CAPABILITY not in FinancialExecutionRequestV1(financial=finance).handshake.required_capabilities


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('horizon', (19, 20))
def test_claim_batch_restores_pending_receipts_and_compensation_without_new_fills(cross, horizon):
    root, plan = claim_batch(horizon, cross=cross)
    with NativeFinancialStreamSessionV2(root, execution_source='recorded_reports', outcome_plan=plan) as owner:
        _advance(owner)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, plan, packet) as owner:
        assert owner.continuation_work()['inherited_nonzero_fills'] == 4
        final, _ = claim_batch(cross=cross)
        owner.append(final, expected_generation=0)
        receipts = _advance(owner)
        assert receipts.count(29) == 2 and receipts[-1] == 32
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        assert_claim_batch(owner.result(finalize=True), horizon=35)
