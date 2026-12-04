"""Compare detached native settlement corrections with an uninterrupted account."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_replay import FinancialPrice
from quantbt.core.financial_stream_binding import FinancialInputClockV2

from .test_imported_product_claim_settlement import config, successor
from .test_imported_working_order_handoff import working_successor
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_imported_receipts import _first_owner
from .test_physical_action_receipts import _actions, _metrics, _run
from .test_physical_imported_root_restore import _restore
from .test_physical_late_product_restatement import _assert_terminal, _balances, _claim, _rows, request_at


def _tail(prior, whole, horizon):
    opening = 21
    target = successor(prior, whole, opening=opening, horizon=horizon)
    prefix_book = working_successor(prior, whole, opening).financial
    data = target.financial
    fx = data.fx[0], FinancialPrice(2.5, 9, 9, revision=2, maximum_age_ns=100)
    risk = data.order_bundle.initial_risk
    reports = tuple(row for row in whole.financial.order_bundle.recorded_reports
                    if opening < row.available_at <= horizon)
    orders = replace(data.order_bundle, recorded_reports=reports,
        initial_risk=replace(risk, frame=replace(risk.frame, fx=fx)))
    return replace(target, financial=replace(data, fx=fx, order_bundle=orders,
        opening_reservations=prefix_book.opening_reservations))


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('overpaid', (False, True), ids=('receivable', 'payable'))
def test_original_fill_and_paid_expiry_restate_across_detachment_and_restore(cross, overpaid):
    original, plan = request_at(21, cross=cross, overpaid=overpaid, include_correction=False)
    whole, _ = request_at(35, cross=cross, overpaid=overpaid)
    direct = _run(whole, plan).with_action_fx_basis(whole)
    _assert_terminal(direct, cross=cross, overpaid=overpaid)
    prior = _first_owner(original, plan).with_action_fx_basis((original,))
    claim_initial = (10, 2, 0) if overpaid else (16, 11, 0)
    assert _claim(prior) == claim_initial
    root, midpoint, tail = (_tail(prior, whole, horizon) for horizon in (21, 23, 35))
    options = config(prior, plan)
    assert options['imported_action_prefix'].correction_history()
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _advance(owner) == []
        assert _claim(owner.result()) == claim_initial
        first = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, first, options) as owner:
        owner.append(midpoint, expected_generation=0)
        _advance(owner)
        assert _claim(owner.result()) == ((5, -3, 1) if overpaid else (8, 3, 1))
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        second = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, second, options) as owner:
        clocks = tuple(FinancialInputClockV2(operation_id=key, source_id=key, source_sequence=0)
                       for key in (50, 51))
        owner.append(tail, expected_generation=1, financial_clocks=clocks)
        receives = _advance(owner)
        assert (24 in receives) and (28 in receives)
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 2
        result = owner.result(finalize=True).with_action_fx_basis((root, midpoint, tail))
    assert _claim(result) == ((5 if overpaid else 8), 0, 1)
    assert _balances(result) == _balances(direct)
    assert _metrics(result) == _metrics(direct)
    assert [row['completion']['terminal_at_ns'] for row in _actions(result).values()] == [32, 33]
    operations = [r for r in _rows(result, 'account.operations') if r['parent_row'] is None]
    assert not any(row['kind'] in ('PositionFill', 'PositionSettlement', 'SettledCashflow') for row in operations)
    adjustment, = (r for r in operations if r['kind'] == 'ModeledSettlementRevisionV3')
    control, = (r for r in _rows(direct, 'account.operations') if r['kind'] == 'ModeledSettlementRevisionV3')
    fields = ('operation_id', 'causation_id', 'settlement_operation_id', 'previous_total', 'revised_total',
              'previous_remaining', 'revised_remaining')
    assert [adjustment[key] for key in fields] == [control[key] for key in fields]


@pytest.mark.parametrize('violation', ('missing_authorization', 'different_original_fill'))
def test_detached_after_expiry_revision_requires_the_original_fill_and_authority(violation):
    original, plan = request_at(21, cross=False, overpaid=False, include_correction=False)
    whole, _ = request_at(35, cross=False, overpaid=False)
    prior = _first_owner(original, plan).with_action_fx_basis((original,))
    root = _tail(prior, whole, 21)
    valid = _tail(prior, whole, 23)
    data = valid.financial
    if violation == 'missing_authorization':
        invalid = replace(data, product_bundle=None)
    else:
        report, = data.order_bundle.recorded_reports
        unrelated = original.financial.operations[0]
        operation = replace(report.operation, payload=(unrelated.operation_id,),
            replacement=replace(report.operation.replacement, operation_id=unrelated.operation_id))
        invalid = replace(data, order_bundle=replace(data.order_bundle,
            recorded_reports=(replace(report, operation=operation),)))
    with NativeFinancialStreamSessionV2(root, **config(prior, plan)) as owner:
        _advance(owner)
        before = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        with pytest.raises(ValueError, match='after the imported native product trading boundary'):
            owner.append(replace(valid, financial=invalid), expected_generation=0)
        assert owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES) == before
        assert _claim(owner.result()) == (16, 11, 0)
