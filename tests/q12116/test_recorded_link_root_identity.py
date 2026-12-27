"""An order fill's source number is free; the link names the original operation.

Account 0 buys 1 lot at 100 and order 10 sells it at 110 with fee 2: 108 cents, net 8.
Account 1 buys 1 lot at 100 and order 20 sells it at 95 with fee 3: 92 cents, net -8.
"""
from dataclasses import replace
from itertools import permutations
from types import SimpleNamespace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_action_receipts import _recorded_roots
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.outcome_source import OutcomeInvalid

from .test_imported_direct_corrections import successor
from .test_imported_product_claim_settlement import config
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_receipts import _inputs, _metrics
from .test_physical_imported_root_restore import _restore
from .test_physical_late_product_restatement import _balances, _rows

SOURCES = (210, 33, 1032, 2**53 + 1)
SCALARS = ('closed_count', 'net_pnl', 'allocated_fee', 'win_rate')


def tape(horizon, source, *, correction=None, legacy=False):
    """Order 10's fill is operation 210; `source` is its source event. A correction is (fee, time)."""
    request, plan = _inputs(horizon, with_fees=True, legacy=legacy)
    data = request.financial
    bundle = data.order_bundle
    sale, other = bundle.recorded_reports
    sale = replace(sale, operation=replace(sale.operation, source_event_id=source))
    reports = [sale, other]
    if correction is not None:
        fee, at = correction
        fact = sale.operation
        amended = replace(fact, revision=1, available_at=at, fees=((0, fee, 703),))
        operation = FinancialOperation(33 if source != 33 else 34, source, 'correction', (210,), fact.economic_at, at,
                                       correlation_id=10, revision=1, definition_revision=1, replacement=amended)
        reports.append(replace(sale, event_id=330, source_id=330, report_id=430, previous_report_id=sale.report_id,
                               report_revision=1, available_at=at, received_at=at + 2, operation=operation))
    known = tuple(row for row in reports if row.available_at <= horizon)
    commands = tuple(row for row in bundle.scheduled_commands if row.available_at <= horizon)
    handshake = request.handshake
    if any(row.report_revision for row in known):
        handshake = replace(handshake, required_capabilities=tuple(sorted({
            *handshake.required_capabilities, 'order_recorded_working_linear_reduction_correction_v1'})))
    return replace(request, handshake=handshake, financial=replace(data, order_bundle=replace(
        bundle, scheduled_commands=commands, recorded_reports=known))), plan


def play(request, options, restored=False):
    with NativeFinancialStreamSessionV2(request, **options) as owner:
        _advance(owner)
        if not restored:
            return owner.result(finalize=True)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(request, packet, options) as owner:
        return owner.result(finalize=True)


def first(horizon, source, restored=False, **how):
    request, plan = tape(horizon, source, **how)
    return request, plan, play(request, dict(execution_source='recorded_reports', outcome_plan=plan), restored)


def cash(result):
    return {account: sum(row[:3]) for (account, _), row in _balances(result).items()}


def report(result):
    metrics = _metrics(result)
    return tuple(metrics[name] for name in SCALARS)


@pytest.mark.parametrize('source', SOURCES)
@pytest.mark.parametrize('legacy,restored', ((False, False), (False, True), (True, False)), ids=('V6', 'V6 restored', 'V2'))
def test_the_report_does_not_depend_on_the_source_number(source, legacy, restored):
    request, _, result = first(35, source, restored, legacy=legacy)
    if not legacy:
        result = result.with_action_fx_basis((request,))
    assert cash(result) == {0: 108, 1: 92}
    assert report(result) == (2, 0, 5, .5)
    row, = [row for row in _rows(result, 'account.operations') if row['operation_id'] == 210]
    assert row['source_event_id'] == source
    link, = [row for row in _rows(result, 'carry.execution_links') if row['order_id'] == 10]
    assert (link['operation_id'], link['source_id']) == (210, 210)


@pytest.mark.parametrize('source', SOURCES)
@pytest.mark.parametrize('cut', (None, 9, 17), ids=('one owner', 'cut before the correction', 'cut after it'))
def test_a_corrected_fee_reaches_the_report_across_a_cut(source, cut):
    """Fee 2 becomes 3 at t15: 107 cents and net 7, so the book nets -1 with fees 6."""
    whole, plan = tape(35, source, correction=(3, 15))
    if cut is None:
        result = play(whole, dict(execution_source='recorded_reports', outcome_plan=plan)).with_action_fx_basis((whole,))
    else:
        start, _, prior = first(cut, source, correction=(3, 15))
        prior = prior.with_action_fx_basis((start,))
        tail = successor(prior, whole, cut)
        result = play(tail, config(prior, plan)).with_action_fx_basis((tail,))
    assert cash(result) == {0: 107, 1: 92}
    assert report(result) == (2, -1, 6, .5)


@pytest.mark.parametrize('numbers', tuple(permutations((210, 33, 1032), 2)))
def test_exchanged_source_numbers_never_move_a_fee_between_orders(numbers):
    request, plan = tape(35, numbers[0])
    bundle = request.financial.order_bundle
    one, two = bundle.recorded_reports
    two = replace(two, operation=replace(two.operation, source_event_id=numbers[1]))
    request = replace(request, financial=replace(request.financial, order_bundle=replace(
        bundle, recorded_reports=(one, two))))
    result = play(request, dict(execution_source='recorded_reports', outcome_plan=plan)).with_action_fx_basis((request,))
    assert cash(result) == {0: 108, 1: 92} and report(result) == (2, 0, 5, .5)
    names = {row['row']: row['operation_id'] for row in _rows(result, 'account.operations')}
    assert sorted((names[row['operation_row']], row['count']) for row in _rows(result, 'account.fees')) == [(210, 2), (220, 3)]


FORGED = {'source number in place of the root': dict(source_id=33), 'root of the other order': dict(source_id=220),
          'operation of the other order': dict(operation_id=220), 'unknown operation': dict(operation_id=33)}


@pytest.mark.parametrize('change', FORGED.values(), ids=FORGED)
def test_a_forged_link_is_still_refused(change):
    _, _, result = first(35, 33)
    sections = {name: tuple(_rows(result, name)) for name in ('account.operations', 'carry.execution_links')}
    clock = SimpleNamespace(roots=lambda: tuple(
        dict(operation_id=identity, binding='RECORDED_REPORT', kind='PositionFill', event_id=event, dispatch_ordinal=event)
        for identity, event in ((210, 310), (220, 320))))
    genuine = _recorded_roots(SimpleNamespace(rows=sections.__getitem__), clock)
    assert genuine == {(310, 10): (10, 0, 'PositionFill'), (320, 20): (20, 1, 'PositionFill')}
    links = tuple({**row, **change} if row['order_id'] == 10 else row for row in sections['carry.execution_links'])
    forged = {**sections, 'carry.execution_links': links}
    with pytest.raises(OutcomeInvalid, match='original unique order link'):
        _recorded_roots(SimpleNamespace(rows=forged.__getitem__), clock)
