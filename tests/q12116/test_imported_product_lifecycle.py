"""The V6 imported action cannot trade an expired contract as an unmanaged future."""
from dataclasses import replace

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_replay import FinancialOperation, FinancialPrice
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.outcome_source import OutcomeInvalid

from .test_physical_action_expiry_admission import _all_expiry_request
from .test_physical_action_imported_receipts import _values
from .test_physical_action_receipts import _inputs, _run


def _pair(cross, *, distinct=False):
    prefix, plan = _all_expiry_request(35, cross=cross)
    prototype, _ = _inputs(55, cross=cross, with_fees=True)
    first = prefix.financial
    if distinct:
        old_orders = first.order_bundle
        new_symbol = replace(old_orders.instruments[0], symbol=1, instrument=1)
        risk = old_orders.initial_risk
        marks = (*first.marks, first.marks[0])
        risk = replace(risk, frame=replace(risk.frame, marks=marks))
        first = replace(first, instruments=(*first.instruments, first.instruments[0]), marks=marks,
                        order_bundle=replace(old_orders, instruments=(*old_orders.instruments, new_symbol), initial_risk=risk))
        prefix = replace(prefix, financial=first)
    old = first.order_bundle
    template = prototype.financial.order_bundle
    cash = tuple((a, c, (n, 0, 0, 0, 0, 0, 0)) for a, c, n in ((0, 0, 1335), (0, 1, 0), (1, 0, 1104), (1, 1, 0)))
    fx = tuple(FinancialPrice(1., 26, 26, revision=4, maximum_age_ns=100) for _ in range(2))
    risk = replace(old.initial_risk, frame=replace(old.initial_risk.frame, as_of=35, fx=fx))
    instrument = int(distinct)
    placement = template.scheduled_commands[0]
    command = replace(placement, command=replace(placement.command, symbol=instrument),
                      economic_at=38, available_at=38, received_at=38)
    report = template.recorded_reports[0]
    op = replace(report.operation, economic_at=40, available_at=40, payload=(0, instrument, -1),
                 price='120', fees=((0, 1, 9010),))
    report = replace(report, economic_at=40, available_at=40, received_at=46, price_ticks=120, operation=op)
    orders = replace(old, started_at=35, scheduled_commands=(command,), recorded_reports=(report,), initial_risk=risk)
    operations = (
        FinancialOperation(71, 71, 'spot_fill', (0, 1, 0, 50), 36, 36, price='1', definition_revision=1),
        FinancialOperation(70, 70, 'position_fill', (0, instrument, 1), 37, 37, price='110', definition_revision=1),
        FinancialOperation(72, 72, 'spot_fill', (0, 1, 0, -60), 43, 43, price='1', definition_revision=1),
    )
    current = replace(first, as_of=55, fx=fx, audit_plan=replace(first.audit_plan, opening_at=35),
                      carry_bundle=CarryBundle(()), product_bundle=None, order_bundle=orders, opening_balances=cash,
                      opening_positions=((0, 0, 0, 0., 20), (1, 0, 0, 0., 5)), operations=operations)
    request = FinancialExecutionRequestV1(financial=current)
    caps = tuple(sorted(set(request.handshake.required_capabilities) | set(prototype.handshake.required_capabilities)))
    return prefix, replace(request, handshake=replace(request.handshake, required_capabilities=caps)), plan


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
def test_import_rejects_fill_in_an_instrument_already_expired(cross):
    prefix, suffix, plan = _pair(cross)
    prior = _run(prefix, plan).with_action_fx_basis(prefix)
    assert _values(prior.closed_outcomes()['closed_action']) == [2, 39, 2, .5]
    successor = _run(suffix, plan)
    assert successor.native.order_execution.original_fill_count == 1
    with pytest.raises(OutcomeInvalid, match='fill after the native product trading boundary'):
        successor.with_action_history(prior)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
def test_import_does_not_inherit_expiry_for_a_distinct_instrument(cross):
    prefix, suffix, plan = _pair(cross, distinct=True)
    prior = _run(prefix, plan).with_action_fx_basis(prefix)
    successor = _run(suffix, plan)
    joined = successor.with_action_history(prior).with_action_fx_basis(suffix)
    assert joined.native is successor.native
    assert _values(joined.closed_outcomes()['closed_action']) == [2, 48, 3, .5]
    assert [r['available'] for r in joined.financial_audit_page('account.terminal_balances', 0)['rows']] == [1344, 0, 1104, 0]


def test_original_product_cutoff_survives_an_intermediate_owner_without_the_profile():
    prefix, middle, plan = _pair(True, distinct=True)
    prior = _run(prefix, plan).with_action_fx_basis(prefix)
    bridge = _run(middle, plan).with_action_history(prior).with_action_fx_basis(middle)
    assert _values(bridge.closed_outcomes()['closed_action']) == [2, 48, 3, .5]

    old = middle.financial
    orders = old.order_bundle
    placement, = orders.scheduled_commands
    report, = orders.recorded_reports
    entry, exposure, exit_cash = old.operations
    risk = replace(orders.initial_risk, frame=replace(orders.initial_risk.frame, as_of=55))
    command = replace(placement, command=replace(placement.command, symbol=0),
                      economic_at=58, available_at=58, received_at=58)
    close = replace(report.operation, payload=(0, 0, -1), economic_at=60, available_at=60)
    receipt = replace(report, economic_at=60, available_at=60, received_at=66, operation=close)
    next_orders = replace(orders, started_at=55, initial_risk=risk, scheduled_commands=(command,), recorded_reports=(receipt,))
    funds = ((0, 0, (1344, 0, 0, 0, 0, 0, 0)), *old.opening_balances[1:])
    positions = (*old.opening_positions, (0, 1, 0, 0., 10))
    operations = (replace(entry, economic_at=56, available_at=56),
                  replace(exposure, economic_at=57, available_at=57, payload=(0, 0, 1)),
                  replace(exit_cash, economic_at=63, available_at=63))
    tail = replace(middle, financial=replace(old, as_of=75, audit_plan=replace(old.audit_plan, opening_at=55),
                   opening_balances=funds, opening_positions=positions, operations=operations, order_bundle=next_orders))
    successor = _run(tail, plan)
    with pytest.raises(OutcomeInvalid, match='fill after the native product trading boundary'):
        successor.with_action_history(bridge)
