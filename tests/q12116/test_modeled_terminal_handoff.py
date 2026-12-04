"""Carry generated terminal receipts through independently owned modeled streams."""

from dataclasses import replace
from hashlib import sha256
import pickle

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_action_receipts import ImportedActionReceiptsV1
from quantbt.core.financial_imported_order_receipts import MODELED_TERMINAL_CAPABILITY
from quantbt.core.financial_replay import FinancialPrice
from quantbt.core.financial_stream_binding import prepare_financial_stream_before
from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable

from .test_modeled_action_fx_conversion import _cash, conversion_request
from .test_modeled_immediate_match_frontier import _quote
from .test_modeled_physical_action_receipts import (
    CALLER_BYTES, CALLER_SCHEMA, PLAN, _actions, _client_views, _metrics, _position_facts, _rows,
    _run, action_request,
)


def terminal_request(request):
    capabilities = tuple(sorted({*request.handshake.required_capabilities, MODELED_TERMINAL_CAPABILITY}))
    return replace(request, handshake=replace(request.handshake, required_capabilities=capabilities))


def terminal_successor(prior, original, *, opening, horizon):
    data = original.financial
    bundle = data.order_bundle
    balances = tuple((r['account'], r['currency'], tuple(r[key] for key in
        ('available', 'reserved', 'locked', 'principal', 'interest', 'receivable', 'payable')))
        for r in _rows(prior, 'account.terminal_balances'))
    positions = tuple((r['account'], r['instrument'], r['lots'], r['average_entry'], r['realized_native_count'])
                      for r in _rows(prior, 'account.terminal_positions'))
    mark, = (event for event in data.carry_bundle.events if event.kind == 'mark')
    marks = (FinancialPrice(60., 8, 8, revision=mark.revision, maximum_age_ns=1000),)
    fx = data.fx[:1]
    if len(data.currencies) > 1:
        quote, = (event for event in data.carry_bundle.events if event.kind == 'fx')
        fx += (FinancialPrice(3., 10, 10, revision=quote.revision, maximum_age_ns=1000),)
    initial = replace(bundle.initial_risk, frame=replace(bundle.initial_risk.frame, as_of=opening, marks=marks, fx=fx))
    report = replace(data.risk_request, frame=replace(data.risk_request.frame, as_of=horizon, marks=marks, fx=fx))
    orders = replace(bundle, started_at=opening, initial_risk=initial, scheduled_commands=(), opportunities=(),
                     business_response_plan=None)
    component = replace(data, as_of=horizon, fx=fx, marks=marks, risk_request=report, order_bundle=orders,
        audit_plan=replace(data.audit_plan, opening_at=opening), opening_positions=positions,
        opening_balances=balances, carry_bundle=replace(data.carry_bundle, events=()))
    return replace(original, financial=component)


def capture_predecessor(request):
    return _run(request)[1].with_action_fx_basis((request,))


def read_successor(owner, requests):
    assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
    result = owner.result(finalize=True).with_action_fx_basis(requests)
    assert _rows(result, 'account.operations') == [] and result.native.order_execution.original_fill_count == 0
    return result


def report_metrics(result):
    metrics = _metrics(result)
    return [metrics[key] for key in ('closed_count', 'net_pnl', 'allocated_fee', 'win_rate')]


def _restore(root, packet, prefix):
    owner, caller = NativeFinancialStreamSessionV2.restore(root, packet, outcome_plan=PLAN,
        imported_action_prefix=prefix, expected_sha256=sha256(packet).hexdigest(), caller_schema=CALLER_SCHEMA)
    assert caller == CALLER_BYTES
    return owner


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('foreign_fee', (False, True), ids=('reporting-fee', 'foreign-fee'))
def test_detached_spot_receipts_restore_with_original_money_and_two_clocks(cross, foreign_fee):
    original = terminal_request(conversion_request(25, cross, foreign_fee=foreign_fee))
    prior = capture_predecessor(original)
    expected_cash = {(0, 0): (150 if foreign_fee else 158, 0, 0, 0),
                     (1, 0): (198 if foreign_fee else 199, 0, 0, 0)}
    assert _cash(prior) == expected_cash and report_metrics(prior) == ([1, 94, 8, 1.] if foreign_fee else [1, 95, 6, 1.])
    prefix = pickle.loads(pickle.dumps(prior.action_prefix_for_import(), protocol=5))
    orders = prefix.terminal_order_receipts()
    assert [(r[3], r[4], r[5]) for r in orders.pending] == [(109, 0, 26), (109, 0, 28)]
    assert orders.monetary_exit_reports == ()
    root, middle = (terminal_successor(prior, original, opening=25, horizon=at) for at in (25, 27))
    with NativeFinancialStreamSessionV2(root, outcome_plan=PLAN, imported_action_prefix=prefix) as owner:
        assert _client_views(owner) == {}
        checkpoint = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, checkpoint, prefix) as owner:
        owner.append(middle, expected_generation=0)
        first_views = _client_views(owner)
        current = read_successor(owner, (root, middle))
    assert _cash(current) == expected_cash
    assert report_metrics(current) == report_metrics(prior)
    assert _actions(current)['alpha']['completion']['terminal_at_ns'] is None
    second = current.action_prefix_for_import()
    assert [r[5] for r in second.terminal_order_receipts().pending] == [28]
    tail = terminal_successor(current, original, opening=27, horizon=30)
    with NativeFinancialStreamSessionV2(tail, outcome_plan=PLAN, imported_action_prefix=second) as owner:
        second_views = _client_views(owner)
        final = read_successor(owner, (tail,))
    entire = terminal_request(conversion_request(30, cross, foreign_fee=foreign_fee))
    known, continuous = _run(entire)
    assert first_views | second_views == {at: row for at, row in known.items() if at > 25}
    assert _cash(final) == expected_cash and _position_facts(final) == [(0, 0, -148), (1, 0, 40)]
    assert [row['completion']['terminal_at_ns'] for row in _actions(final).values()] == [28, 23]
    assert report_metrics(final) == ([2, -192, 25, .5] if foreign_fee else [2, -183, 19, .5])
    assert report_metrics(final) == report_metrics(continuous.with_action_fx_basis((entire,)))
    settled = final.action_prefix_for_import()
    assert settled.terminal_order_receipts().pending == ()
    after = terminal_successor(final, original, opening=30, horizon=34)
    with NativeFinancialStreamSessionV2(after, outcome_plan=PLAN, imported_action_prefix=settled) as owner:
        assert _client_views(owner) == {}
        later = read_successor(owner, (after,))
    assert report_metrics(later) == report_metrics(final)
    assert [row['completion']['terminal_at_ns'] for row in _actions(later).values()] == [28, 23]


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_detached_linear_exit_and_amendment_are_distinct_original_receipts(cross):
    original = terminal_request(action_request(19, cross))
    prior = capture_predecessor(original)
    prefix = prior.action_prefix_for_import()
    packet = prefix.terminal_order_receipts()
    fill, amend = sorted(packet.pending, key=lambda row: row[5])
    assert (fill[5], amend[5]) == (21, 22) and packet.monetary_exit_reports == (fill[2],)
    tail = terminal_successor(prior, original, opening=19, horizon=24)
    with NativeFinancialStreamSessionV2(tail, outcome_plan=PLAN, imported_action_prefix=prefix) as owner:
        views = _client_views(owner)
        final = read_successor(owner, (tail,))
    live, _ = _run(terminal_request(action_request(24, cross)))
    assert views == {at: row for at, row in live.items() if at > 19}
    assert report_metrics(final) == [2, -134, 6, .5]
    assert _actions(final)['alpha']['completion']['terminal_at_ns'] == 22

    (identity, receipts), = prefix.receipts.rows
    for change in (replace(packet, monetary_exit_reports=()),
                   replace(packet, pending=tuple(replace_pending_owner(row) if row == fill else row
                                                 for row in packet.pending))):
        substituted = ImportedActionReceiptsV1(rows=((identity, replace(receipts, terminal_order_feedback=change)),))
        with pytest.raises(OutcomeInvalid, match='terminal order receipt monetary exit lineage|original native segment'):
            replace(prefix, receipts=substituted)


def replace_pending_owner(row):
    event, cause, report, order, _, at = row
    return event, cause, report, order, 1, at


def test_working_modeled_order_cannot_detach_through_terminal_receipts():
    source = terminal_request(conversion_request(24, False))
    prior = capture_predecessor(source)
    assert _cash(prior)[(0, 1)] == (0, 16, 0, 0)
    with pytest.raises(OutcomeUnavailable, match='require the original owner checkpoint'):
        prior.action_prefix_for_import()


def test_detached_modeled_root_checks_sealed_inputs_and_rejects_new_matching_atomically():
    original = terminal_request(conversion_request(25, True))
    prior = capture_predecessor(original)
    prefix = prior.action_prefix_for_import()
    root, tail = (terminal_successor(prior, original, opening=25, horizon=at) for at in (25, 30))
    financial = tail.financial
    bad_fx = replace(tail, financial=replace(financial, fx=(financial.fx[0], replace(financial.fx[1], value=4.))))
    with pytest.raises(OutcomeInvalid, match='opening FX differs from sealed predecessor'):
        NativeFinancialStreamSessionV2(bad_fx, outcome_plan=PLAN, imported_action_prefix=prefix)
    orders = replace(financial.order_bundle, opportunities=(_quote(271, 28, 1, 1, 100),))
    injected = replace(tail, financial=replace(financial, order_bundle=orders))
    with NativeFinancialStreamSessionV2(root, outcome_plan=PLAN, imported_action_prefix=prefix) as owner:
        assert _client_views(owner) == {}
        before = owner.state()
        with pytest.raises(OutcomeInvalid, match='only already-booked client receipts'):
            owner.append(injected, expected_generation=0)
        native = owner._open()
        witness = prepare_financial_stream_before(injected, expected_generation=0,
            previous=native.financial_stream_admission_v2(0))
        with pytest.raises(ValueError, match='only already-booked client receipts'):
            native.append_financial_inputs_v2(injected, witness, (), 0)
        assert owner.state() == before
        owner.append(tail, expected_generation=0)
        assert sorted(_client_views(owner)) == [26, 28]
        assert report_metrics(read_successor(owner, (root, tail))) == [2, -183, 19, .5]
