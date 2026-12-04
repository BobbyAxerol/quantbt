"""Transfer registered exchange inputs without dispatching them at the cut."""

from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_stream_binding import FinancialInputClockV2

from .test_predeclared_submission_handoff import (
    CALLER_BYTES, CALLER_SCHEMA, _balances, _client_views, _fills, _first_owner, _metrics, _restore, _rows, _run,
    capture_predecessor, config, predeclared, recorded_request, restore, seed_options, submitted_clocks, working_successor,
)


def market_request(at, cross, *, commands=True):
    request = predeclared(8, cross)
    data = request.financial
    first, second = data.order_bundle.opportunities
    first = replace(first, economic_at=4, received_at=6)
    orders = replace(data.order_bundle, opportunities=(first, second),
                     scheduled_commands=data.order_bundle.scheduled_commands if commands else ())
    carry = replace(data.carry_bundle, events=tuple(row for row in data.carry_bundle.events if row.available_at <= at))
    return replace(request, financial=replace(data, as_of=at, order_bundle=orders, carry_bundle=carry,
        risk_request=replace(data.risk_request, frame=replace(data.risk_request.frame, as_of=at))))


def recorded_tape(at, cross):
    request, plan = recorded_request(at, cross)
    complete, _ = recorded_request(35, cross)
    data = request.financial
    source = complete.financial.order_bundle
    return replace(request, financial=replace(data, order_bundle=replace(data.order_bundle,
                   scheduled_commands=source.scheduled_commands, recorded_reports=source.recorded_reports))), plan


def suffix(prior, request, cut, *, new_orders=False):
    data = request.financial
    orders = replace(data.order_bundle, scheduled_commands=data.order_bundle.scheduled_commands if new_orders else (),
                     opportunities=(), recorded_reports=())
    return working_successor(prior, replace(request, financial=replace(data, order_bundle=orders)), cut)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('cut', (1, 3), ids=('market-only', 'orders-and-market'))
def test_future_modeled_quotes_keep_capacity_and_clock_across_two_cuts(cross, cut):
    new_orders = cut == 1
    opening = market_request(cut, cross, commands=not new_orders)
    midway, whole = (market_request(at, cross) for at in (6, 8))
    prior = capture_predecessor(opening)
    assert _fills(prior) == []
    prefix = prior.action_prefix_for_import()
    assert prefix.working_order_ids() == (() if new_orders else (101, 102))
    assert {row for row in prefix.terminal_order_receipts().scheduled if row[1] is None} == {
        (30_001, None, None), (30_002, None, None)}
    root = suffix(prior, opening, cut)
    middle = suffix(prior, midway, cut, new_orders=new_orders)
    with NativeFinancialStreamSessionV2(root, **seed_options(prefix)) as owner:
        assert _client_views(owner) == {}
        assert _fills(owner.result()) == []
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with restore(root, packet, prefix) as owner:
        owner.append(middle, expected_generation=0)
        early = _client_views(owner)
        first = owner.result(finalize=True).with_action_fx_basis((root, middle))
    assert _fills(first) == [(101, 0, 5, 4, '100')]
    assert submitted_clocks(first, {30_001, 30_002}) == [(30_001, 40_001, 0, 4, 5, 6, 0, 'Exchange')]
    second = first.action_prefix_for_import()
    assert (30_002, None, None) in second.terminal_order_receipts().scheduled
    tail = suffix(first, whole, 6)
    expected, continuous = _run(whole)
    with NativeFinancialStreamSessionV2(tail, **seed_options(second)) as owner:
        assert early | _client_views(owner) == expected
        result = owner.result(finalize=True).with_action_fx_basis((tail,))
    assert submitted_clocks(result, {30_001, 30_002}) == [(30_002, 40_002, 0, 7, 7, 7, 0, 'Exchange')]
    assert _fills(continuous) == [(101, 0, 5, 4, '100'), (102, 1, 7, -1, '100')]
    assert _fills(result) == [(102, 1, 7, -1, '100')]
    assert _balances(result) == _balances(continuous) == {
        (0, 1): (217, 0, 0, 0), (1, 0): (10, 0, 0, 0), (1, 1): (46, 0, 0, 0)}


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('cut', (3, 9), ids=('before-both-fills', 'booked-unreceived-and-future'))
def test_predeclared_recorded_fill_posts_once_and_uses_original_receipt(cross, cut):
    opening, plan = recorded_tape(cut, cross)
    whole, _ = recorded_tape(35, cross)
    prior = _first_owner(opening, plan).with_action_fx_basis((opening,))
    options = config(prior, plan)
    sealed = options['imported_action_prefix'].terminal_order_receipts()
    planned = {(row.event_id, row.order_id, row.operation.payload[0])
               for row in opening.financial.order_bundle.recorded_reports if row.available_at > cut}
    assert planned <= set(sealed.scheduled)
    if cut == 9:
        assert [(row[3], row[5]) for row in sealed.pending if row[3] == 10] == [(10, 13), (10, 14)]
    root, tail = (suffix(prior, req, cut) for req in (opening, whole))
    with NativeFinancialStreamSessionV2(whole, execution_source='recorded_reports', outcome_plan=plan) as owner:
        expected = _client_views(owner, after=cut)
        continuous = owner.result(finalize=True).with_action_fx_basis((whole,))
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _client_views(owner) == {}
        assert _fills(owner.result()) == []
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=0)
        assert _client_views(owner) == expected
        expected_fills = [row for row in _fills(continuous) if row[2] > cut]
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == len(expected_fills)
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
    ids = {event for event, _, _ in planned}
    assert submitted_clocks(result, ids) == submitted_clocks(continuous, ids)
    assert _fills(result) == expected_fills
    assert _balances(result) == _balances(continuous) == {(0, 0): (108, 0, 0, 0), (1, 0): (92, 0, 0, 0)}
    assert not _rows(result, 'account.terminal_reservations')
    metrics = _metrics(result)
    assert metrics == _metrics(continuous)
    assert [metrics[key] for key in ('closed_count', 'net_pnl', 'allocated_fee', 'win_rate')] == [2, 0, 5, .5]


def test_relabeling_a_pending_quote_does_not_add_market_capacity():
    opening, whole = (market_request(at, True) for at in (3, 8))
    prior = capture_predecessor(opening)
    prefix = prior.action_prefix_for_import()
    root, tail = (suffix(prior, req, 3) for req in (opening, whole))
    quote = replace(whole.financial.order_bundle.opportunities[0], event_id=77_001, source_id=88_001)
    bad = replace(tail, financial=replace(tail.financial, order_bundle=replace(tail.financial.order_bundle, opportunities=(quote,))))
    with NativeFinancialStreamSessionV2(root, **seed_options(prefix)) as owner:
        _client_views(owner)
        before = owner.state()
        with pytest.raises(ValueError, match='pending market or recorded input is already owned'):
            owner.append(bad, expected_generation=0)
        assert owner.state() == before
        owner.append(tail, expected_generation=0)
        _client_views(owner)
        assert _fills(owner.result()) == [(101, 0, 5, 4, '100'), (102, 1, 7, -1, '100')]


@pytest.mark.parametrize('channel', ('relabel-report', 'raw-operation'))
def test_pending_recorded_money_cannot_be_submitted_through_another_channel(channel):
    opening, plan = recorded_tape(3, True)
    whole, _ = recorded_tape(35, True)
    prior = _first_owner(opening, plan).with_action_fx_basis((opening,))
    root, tail = (suffix(prior, req, 3) for req in (opening, whole))
    report = whole.financial.order_bundle.recorded_reports[0]
    data = tail.financial
    clocks = ()
    if channel == 'relabel-report':
        submitted = replace(report, event_id=77_002, source_id=88_002, report_id=9090, fill_id=9090)
        bad = replace(tail, financial=replace(data, order_bundle=replace(data.order_bundle, recorded_reports=(submitted,))))
    else:
        bad = replace(tail, financial=replace(data, operations=(report.operation,)))
        clocks = (FinancialInputClockV2(operation_id=report.operation.operation_id, source_id=88_003, source_sequence=0),)
    with NativeFinancialStreamSessionV2(root, **config(prior, plan)) as owner:
        _client_views(owner)
        before = owner.state()
        with pytest.raises(ValueError, match='pending market or recorded input is already owned'):
            owner.append(bad, financial_clocks=clocks, expected_generation=0)
        assert owner.state() == before
        owner.append(tail, expected_generation=0)
        _client_views(owner)
        assert len(_fills(owner.result())) == 2
