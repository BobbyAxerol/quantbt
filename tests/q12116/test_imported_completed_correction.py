"""Reinstate a claim from a fully paid linear expiry and terminal order history."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_replay import FinancialPrice
from quantbt.core.financial_stream_binding import FinancialInputClockV2

from .test_imported_product_claim_settlement import config, successor
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_imported_receipts import _first_owner
from .test_physical_action_receipts import _actions, _metrics, _run
from .test_physical_imported_root_restore import _restore
from .test_physical_late_product_restatement import _balances, _claim, _rows
from .test_product_order_expiry import expiry_request


def completed_request(horizon, *, cross, originally_payable, pending_report=False):
    whole, plan = expiry_request(35, cross=cross)
    data = whole.financial
    definition, fixing, expiry, first, authority, final = data.product_bundle.events
    fixing = replace(fixing, value='92' if originally_payable else '108')
    first = replace(first, payload=(2003, 16))
    final = replace(final, payload=(2003, 8))
    orders = data.order_bundle
    reports = tuple(replace(r, received_at=20) if r.order_id == 40 and not pending_report else r
                    for r in orders.recorded_reports if r.available_at <= horizon)
    operations = tuple(replace(op, payload=(0, 1, 0, -74))
                       if op.operation_id == 50 and originally_payable else op
                       for op in data.operations if op.available_at <= horizon)
    return replace(whole, financial=replace(data, as_of=horizon, operations=operations,
        order_bundle=replace(orders, recorded_reports=reports),
        product_bundle=replace(data.product_bundle, events=tuple(event for event in
            (definition, fixing, expiry, first, authority, final) if event.available_at <= horizon)),
        carry_bundle=replace(data.carry_bundle, events=tuple(event for event in data.carry_bundle.events
            if event.available_at <= horizon)))), plan


def completed_tail(prior, whole, horizon, *, opening=21):
    request = successor(prior, whole, opening=opening, horizon=horizon)
    data = request.financial
    foreign = (FinancialPrice(2.5, 9, 9, revision=2, maximum_age_ns=100) if opening == 21 else
               FinancialPrice(3., 22, 22, revision=3, maximum_age_ns=100))
    fx = data.fx[0], foreign
    risk = data.order_bundle.initial_risk
    reports = tuple(row for row in whole.financial.order_bundle.recorded_reports
                    if opening < row.available_at <= horizon)
    orders = replace(data.order_bundle, recorded_reports=reports,
        initial_risk=replace(risk, frame=replace(risk.frame, fx=fx)))
    return replace(request, financial=replace(data, fx=fx, order_bundle=orders))


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('originally_payable', (False, True), ids=('was-receivable', 'was-payable'))
def test_paid_expiry_can_reopen_claim_with_terminal_orders_across_restore(cross, originally_payable):
    original, plan = completed_request(21, cross=cross, originally_payable=originally_payable)
    whole, _ = completed_request(35, cross=cross, originally_payable=originally_payable)
    sign = -1 if originally_payable else 1
    prior = _first_owner(original, plan).with_action_fx_basis((original,))
    assert _claim(prior) == (sign * 16, 0, 0)
    assert not _rows(prior, 'account.terminal_reservations')
    original_orders = prior.native.order_execution
    assert original_orders.order_quantities.reshape(-1, 8)[:, 4].tolist() == [0, 0]
    direct = _run(whole, plan).with_action_fx_basis(whole)
    assert _claim(direct) == (sign * 8, 0, 1)
    assert _balances(direct) == {(0, 0): (1221 if originally_payable else 1269, 0, 0, 0),
                                 (0, 1): (0, 0, 0, 0), (1, 0): (1104, 0, 0, 0), (1, 1): (0, 0, 0, 0)}
    assert _metrics(direct)['net_pnl'] == (-75 if originally_payable else -27)
    root, midpoint, tail = (completed_tail(prior, whole, horizon) for horizon in (21, 23, 35))
    options = config(prior, plan)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _advance(owner) == []
        assert _claim(owner.result()) == (sign * 16, 0, 0)
        owner.append(midpoint, expected_generation=0)
        _advance(owner)
        assert _claim(owner.result()) == (sign * 8, -sign * 8, 1)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        clocks = tuple(FinancialInputClockV2(operation_id=n, source_id=n, source_sequence=0) for n in (50, 51))
        owner.append(tail, expected_generation=1, financial_clocks=clocks)
        assert {24, 28, 32, 33}.issubset(_advance(owner))
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 2
        result = owner.result(finalize=True).with_action_fx_basis((root, midpoint, tail))
    assert _claim(result) == (sign * 8, 0, 1)
    assert _balances(result) == _balances(direct)
    assert _metrics(result) == _metrics(direct)
    assert [a['completion']['terminal_at_ns'] for a in _actions(result).values()] == [32, 33]
    assert result.native.order_execution.order_quantities.reshape(-1, 8)[:, 4].tolist() == [0, 0]
    assert not _rows(result, 'account.terminal_reservations')
    operations = [row for row in _rows(result, 'account.operations') if row['parent_row'] is None]
    assert not any(row['kind'] in ('PositionFill', 'PositionSettlement', 'SettledCashflow') for row in operations)
    payment, = (row for row in operations if row['kind'] in ('SettlePayable', 'SettleReceivable'))
    assert (payment['kind'], payment['count']) == ('SettleReceivable' if originally_payable else 'SettlePayable', 8)


def test_terminal_orders_and_reopened_claim_cross_two_detachments_with_pending_reports():
    original, plan = completed_request(21, cross=True, originally_payable=True, pending_report=True)
    whole, _ = completed_request(35, cross=True, originally_payable=True, pending_report=True)
    prior = _first_owner(original, plan).with_action_fx_basis((original,))
    first_tail = completed_tail(prior, whole, 23)
    with NativeFinancialStreamSessionV2(first_tail, **config(prior, plan)) as owner:
        _advance(owner)
        middle = owner.result(finalize=True).with_action_fx_basis((first_tail,))
    assert _claim(middle) == (-8, 8, 1)
    assert not middle.action_prefix_for_import().working_order_ids()
    final_tail = completed_tail(middle, whole, 35, opening=23)
    with NativeFinancialStreamSessionV2(final_tail, **config(middle, plan)) as owner:
        assert {24, 28, 31, 32, 33}.issubset(_advance(owner))
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 2
        result = owner.result(finalize=True).with_action_fx_basis((final_tail,))
    direct = _run(whole, plan).with_action_fx_basis(whole)
    assert _claim(result) == (-8, 0, 1)
    assert _balances(result) == _balances(direct)
    assert _metrics(result) == _metrics(direct)
    assert not any(row['kind'] == 'Correction' for row in _rows(result, 'account.operations'))


def test_fully_paid_claim_rejects_an_additional_payment_without_the_revision():
    original, plan = completed_request(21, cross=False, originally_payable=False)
    whole, _ = completed_request(25, cross=False, originally_payable=False)
    prior = _first_owner(original, plan).with_action_fx_basis((original,))
    root = completed_tail(prior, whole, 21)
    tail = completed_tail(prior, whole, 25)
    data = tail.financial
    invalid = replace(tail, financial=replace(data,
        order_bundle=replace(data.order_bundle, recorded_reports=()),
        product_bundle=replace(data.product_bundle, events=data.product_bundle.events[1:])))
    with NativeFinancialStreamSessionV2(root, **config(prior, plan)) as owner:
        _advance(owner)
        before = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        with pytest.raises(ValueError, match='imported product settlement overpayment'):
            owner.append(invalid, expected_generation=0)
        assert owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES) == before
        assert _claim(owner.result()) == (16, 0, 0)
