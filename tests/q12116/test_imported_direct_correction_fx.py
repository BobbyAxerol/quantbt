"""Use the original fill's FX fixing for a corrected foreign fee."""

from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryEvent
from quantbt.core.financial_replay import FinancialOperation, FinancialPrice
from quantbt.core.financial_stream_binding import FinancialInputClockV2

from .test_imported_action_transfer_fx_fees import _currency_scope
from .test_imported_cash_receipt_fx import _views
from .test_imported_direct_corrections import corrected, successor
from .test_imported_product_claim_settlement import config
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_imported_receipts import _first_owner
from .test_physical_action_receipts import _actions, _metrics
from .test_physical_imported_root_restore import _restore
from .test_physical_late_product_restatement import _balances


def foreign_fee(horizon, cross):
    request, plan = corrected(horizon, cross)
    quote = CarryEvent(604, 'fx', (1, 100), 7, 7, 604, 0, reference='3', revision=2)
    request = _currency_scope(request, 0, FinancialPrice(2., 0, 0, revision=1, maximum_age_ns=100),
                              ((100, 0), (100, 0)), (quote,))
    data = request.financial
    first, second, raw_exit, revision = data.operations
    raw_exit = replace(raw_exit, fees=((1, 2, 901),))
    revision = replace(revision, replacement=replace(revision.replacement, fees=((1, 3, 902),)))
    conversions = tuple(FinancialOperation(i, i, 'spot_fill', (owner, 1, 0, -count), 20, 20,
                                           price='3', definition_revision=1)
                        for i, owner, count in ((51, 0, 97), (52, 1, 100)))
    operations = (first, second, raw_exit, revision, *(op for op in conversions if op.available_at <= horizon))
    return replace(request, financial=replace(data, operations=operations)), plan


def after_cut(prior, request):
    root = successor(prior, request, 11)
    data = root.financial
    quotes = (data.fx[0], FinancialPrice(3., 7, 7, revision=2, maximum_age_ns=100))
    bundle = data.order_bundle
    risk = replace(bundle.initial_risk, frame=replace(bundle.initial_risk.frame, fx=quotes))
    return replace(root, financial=replace(data, fx=quotes, order_bundle=replace(bundle, initial_risk=risk)))


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_revised_foreign_fee_uses_the_original_fill_fx_after_restore(cross):
    whole, plan = foreign_fee(35, cross)
    with NativeFinancialStreamSessionV2(whole, execution_source='recorded_reports', outcome_plan=plan) as owner:
        views = _views(owner)
        expected = owner.result(finalize=True).with_action_fx_basis((whole,))
    assert {row[0]: row[1:3] for row in views if row[0] in (10, 15)} == {10: (111, 98), 15: (94, 97)}
    source, _ = foreign_fee(11, cross)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    root, tail = after_cut(prior, source), after_cut(prior, whole)
    options = config(prior, plan)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _advance(owner) == []
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        clocks = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (51, 52))
        owner.append(tail, financial_clocks=clocks, expected_generation=0)
        assert _views(owner) == [view for view in views if view[0] > 11]
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))

    assert _balances(result) == _balances(expected) == {
        (0, 0): (385, 0, 0, 0), (0, 1): (0, 0, 0, 0), (1, 0): (392, 0, 0, 0), (1, 1): (0, 0, 0, 0),
    }
    assert _metrics(result) == _metrics(expected)
    metrics = _metrics(result)
    assert tuple(metrics[key] for key in ('closed_count', 'net_pnl', 'allocated_fee', 'win_rate')) == (2, 177, 9, 1.)
    assert [row['completion']['terminal_at_ns'] for row in _actions(result).values()] == [26, 31]
    fixings = result.closed_outcomes()['closed_action']['source']['fx_basis']['fixings']
    fee, = (row for row in fixings if row['kind'] == 'CURRENT_FEE')
    assert (fee['operation_id'], fee['native_count'], fee['reporting_count'], fee['fixing_at_ns']) == (32, 3, 6, 4)
