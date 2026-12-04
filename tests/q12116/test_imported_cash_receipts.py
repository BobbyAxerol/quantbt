"""Native handoff of mixed booked funding, product and transfer receipts."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryEvent
from quantbt.core.financial_action_receipts import ImportedActionReceiptsV1
from quantbt.core.financial_replay import FinancialOperation

from .test_imported_product_claim_settlement import config
from .test_imported_product_receipts import delayed_receipts, receipt_successor
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_funding_completion import _funding_request
from .test_physical_action_imported_receipts import _first_owner
from .test_physical_action_receipts import _actions, _metrics
from .test_physical_imported_root_restore import _restore
from .test_physical_late_product_restatement import _balances, _rows


EARLY_VIEWS = [(33, 96, 104, 30), (34, 95, 114, 20), (36, 115, 114, 0),
               (37, 115, 112, 0), (40, 113, 112, 0), (43, 113, 118, 0)]
LAST_VIEW = (44, 112, 118, 0)


def mixed_request(horizon=32, *, cross=False):
    request, plan = delayed_receipts(horizon, cross=cross)
    data = request.financial
    carry = tuple(replace(event, received_at=37) if event.event_id == 1004 else event
                  for event in data.carry_bundle.events)
    carry += (CarryEvent(1100, 'funding_correction', (1002,), 27, 27, 1100, 0,
                         rate='0.03', revision=1, received_at=44, causes=(1002,)),)
    transfers = (
        FinancialOperation(701, 701, 'transfer_pending', (7, 0, 1, 0, 30), 27, 27),
        FinancialOperation(702, 702, 'settle_transfer', (7, 10), 28, 28, fees=((0, 1, 900),)),
        FinancialOperation(703, 703, 'return_transfer', (7, 20), 30, 30),
    )
    return replace(request, financial=replace(data, operations=(*data.operations, *transfers),
        carry_bundle=replace(data.carry_bundle, events=carry))), plan


def mixed_predecessor(*, cross=False):
    request, plan = mixed_request(cross=cross)
    result = _first_owner(request, plan).with_action_fx_basis((request,))
    assert _balances(result) == {(0, 0): (112, 0, 0, 0), (1, 0): (118, 0, 0, 0)}
    assert _metrics(result)['closed_count'] == 0
    return request, result, plan


def cash_views(owner):
    views = []
    while (view := owner.advance_orders()) is not None:
        views.append((int(view.received_at), view.known_balance_count(0, 0, 0),
                      view.known_balance_count(1, 0, 0), view.known_balance_count(0, 0, 5)))
        owner.submit_orders(())
    return views


def assert_mixed_outcome(result, closed):
    actions = tuple(_actions(result).values())
    assert [row['completion']['terminal_at_ns'] for row in actions] == [44 if closed else None, 43]
    assert [row['native_capital_counts'] for row in actions] == [{0: -10}, {0: 10}]
    assert [row['reporting_net_count'] for row in actions] == [22 if closed else None, 8]
    metrics = _metrics(result)
    assert tuple(metrics[k] for k in ('closed_count', 'net_pnl', 'allocated_fee', 'allocated_funding_cost', 'win_rate')) == (
        (2, 30, 5, 5, 1.) if closed else (1, 8, 0, 2, 1.))
    assert _rows(result, 'account.operations') == []


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_mixed_receipts_restore_and_preserve_both_transfer_participants(cross):
    request, prior, plan = mixed_predecessor(cross=cross)
    root, early, final = (receipt_successor(prior, request, opening=32, horizon=at) for at in (32, 43, 45))
    options = config(prior, plan)
    prefix = options['imported_action_prefix']
    assert [row.source_event for row in prefix.cash_receipts()] == [701, 702, 703, 1004, 1100]
    assert [row.affected for row in prefix.cash_receipts()] == [(0, 1), (0, 1), (0, 1), (1,), (0,)]
    assert [row.account for row in prefix.cash_receipts()[:3]] == [0, None, 0]
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _advance(owner) == []
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(early, expected_generation=0)
        assert cash_views(owner) == EARLY_VIEWS
        mid = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        current = owner.result(finalize=True).with_action_fx_basis((root, early))
        assert_mixed_outcome(current, False)
    with _restore(root, mid, options) as owner:
        owner.append(final, expected_generation=1)
        assert cash_views(owner) == [LAST_VIEW]
        result = owner.result(finalize=True).with_action_fx_basis((root, early, final))
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        assert_mixed_outcome(result, True)
    uninterrupted, _ = mixed_request(45, cross=cross)
    assert _metrics(_first_owner(uninterrupted, plan).with_action_fx_basis((uninterrupted,))) == _metrics(result)


def test_shared_transfer_receipt_blocks_both_actions_across_multiple_handoffs():
    request, prior, plan = mixed_predecessor(cross=True)
    cutoff = receipt_successor(prior, request, opening=32, horizon=34)
    with NativeFinancialStreamSessionV2(cutoff, **config(prior, plan)) as owner:
        assert cash_views(owner) == EARLY_VIEWS[:2]
        middle = owner.result(finalize=True).with_action_fx_basis((cutoff,))
    pending = tuple(row['completion']['pending_obligation_ids'] for row in _actions(middle).values())
    shared, = set(pending[0]) & set(pending[1])
    assert shared.startswith('client-receipt:')
    assert [row.source_event for row in middle.action_prefix_for_import().cash_receipts()] == [703, 1004, 1100]
    tail = receipt_successor(middle, request, opening=34, horizon=45)
    with NativeFinancialStreamSessionV2(tail, **config(middle, plan)) as owner:
        assert cash_views(owner) == [*EARLY_VIEWS[2:], LAST_VIEW]
        final = owner.result(finalize=True).with_action_fx_basis((tail,))
    assert_mixed_outcome(final, True)
    assert len(final.closed_outcomes()['closed_action']['source']['history']['segments']) == 3


@pytest.mark.parametrize('kind', ('payment', 'correction'))
def test_zero_funding_with_a_real_fee_transfers_only_its_actual_receipt(kind):
    request, plan = _funding_request(32, cross=False, rate='0.004', revised_rate='0.003' if kind == 'correction' else None)
    data = request.financial
    events = data.carry_bundle.events
    request = replace(request, financial=replace(data, carry_bundle=replace(data.carry_bundle,
        events=(*events[:-1], replace(events[-1], fees=((0, 1, 901),), received_at=40)))))
    result = _first_owner(request, plan).with_action_fx_basis((request,))
    prefix = result.action_prefix_for_import()
    receipt, = prefix.cash_receipts()
    source = 1003 if kind == 'correction' else 1002
    assert receipt.source_event == source and receipt.operations == ((1 << 62) + source * 16 + 14,)
    assert receipt.effects == ((0, 0, (-1, 0, 0, 0, 0, 0, 0)),)
    current = receipt_successor(result, request, opening=32, horizon=41)
    with NativeFinancialStreamSessionV2(current, **config(result, plan)) as owner:
        assert cash_views(owner) == [(40, 107, 92, 0)]
        tail = owner.result(finalize=True).with_action_fx_basis((current,))
    assert [row['completion']['terminal_at_ns'] for row in _actions(tail).values()] == [40, 31]
    assert _metrics(tail)['allocated_funding_cost'] == 0
    assert _metrics(tail)['net_pnl'] == -1


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('kind', ('payment', 'correction'))
def test_funding_credit_equal_to_fee_keeps_receipt_and_gross_cost(cross, kind):
    revised = kind == 'correction'
    rate = '-0.01'
    request, plan = _funding_request(32, cross=cross, rate='0.004' if revised else rate,
                                     revised_rate=rate if revised else None)
    data = request.financial
    events = data.carry_bundle.events
    source = events[-1].event_id
    request = replace(request, financial=replace(data, carry_bundle=replace(data.carry_bundle,
        events=(*events[:-1], replace(events[-1], fees=((0, 1, 901),), received_at=40)))))
    first = _first_owner(request, plan)
    receipts = first.native.financial_action_receipt_frontier_v1()['rows']
    assert [(row[4], row[5], row[6]) for row in receipts if row[1] == source] == [(0, 40, None)]
    prior = first.with_action_fx_basis((request,))
    assert _metrics(prior)['closed_count'] == 1
    receipt, = prior.action_prefix_for_import().cash_receipts()
    assert receipt.effects == ()
    assert receipt.operations == ((1 << 62) + source * 16, (1 << 62) + source * 16 + 14)
    root, last = (receipt_successor(prior, request, opening=32, horizon=at) for at in (32, 41))
    options = config(prior, plan)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert cash_views(owner) == []
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(last, expected_generation=0)
        assert cash_views(owner) == [(40, 108, 92, 0)]
        tail = owner.result(finalize=True).with_action_fx_basis((root, last))
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
    assert [row['completion']['terminal_at_ns'] for row in _actions(tail).values()] == [40, 31]
    assert _rows(tail, 'account.operations') == [] and _balances(tail) == _balances(prior)
    metrics = _metrics(tail)
    assert tuple(metrics[k] for k in ('closed_count', 'net_pnl', 'allocated_fee', 'allocated_funding_cost', 'win_rate')) == (2, 0, 6, -1, .5)


@pytest.mark.parametrize('change', ('clock', 'owners'))
def test_shared_cash_receipt_rejects_altered_clock_or_affected_owner(change):
    _, prior, _ = mixed_predecessor()
    prefix = prior.action_prefix_for_import()
    (identity, receipts), = prefix.receipts.rows
    first, settlement, *later = receipts.cash_payments
    if change == 'clock':
        settlement = replace(settlement, received_at=35)
        reason = 'cash receive clock differs'
    else:
        settlement = replace(settlement, affected=(0,))
        reason = 'transfer receipt ownership changed'
    changed = ImportedActionReceiptsV1(rows=((identity, replace(receipts, cash_payments=(first, settlement, *later))),))
    with pytest.raises(ValueError, match=reason):
        replace(prefix, receipts=changed)
