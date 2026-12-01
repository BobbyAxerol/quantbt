"""Modeled linear actions close at the actual receipt frontier of each owner."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt import FinancialActionPlanV6, FinancialActionScopeV1, QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_actual_clock import CAPABILITY as ACTUAL_CLOCK
from quantbt.core.financial_action_receipts import CAPABILITY as ACTION_RECEIPTS
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable

from .test_imported_terminal_order_receipts import _client_views
from .test_modeled_amend_business_ack import amendment_request, _position_facts
from .test_modeled_immediate_match_frontier import _command, _fills
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA
from .test_physical_action_receipts import _actions, _metrics
from .test_physical_late_product_restatement import _balances, _rows


MODELED_RECEIPTS = 'financial_modeled_action_receipts_v1'
PLAN = FinancialActionPlanV6(actions=(
    FinancialActionScopeV1(action_id='alpha', accounts=(0,), strategy_id='alpha'),
    FinancialActionScopeV1(action_id='beta', accounts=(1,), strategy_id='beta'),
), reporting_currency=0)


def action_request(horizon, cross, *, modeled=True, foreign=False):
    data = amendment_request(horizon, cross).financial
    bundle = data.order_bundle
    alpha, *commands = bundle.scheduled_commands
    open_alpha = replace(alpha, command=replace(alpha.command, demand_count=3))
    close_beta = _command(107, 10, 1, 1, 1, 60, reduce_only=True)
    quotes = tuple(replace(row, lots=3) if row.liquidity_id == 1 else row for row in bundle.opportunities)
    events = tuple(replace(row, payload=(0, 0, 3)) if row.event_id == 1701 else row
                   for row in data.carry_bundle.events if foreign or row.kind != 'fx')
    bundle = replace(bundle, scheduled_commands=(open_alpha, *commands, close_beta), opportunities=quotes)
    if not foreign:
        def local_risk(risk):
            return replace(risk, frame=replace(risk.frame, fx=risk.frame.fx[:1]),
                           profiles=tuple(replace(profile, collateral=profile.collateral[:1])
                                          for profile in risk.profiles))

        binding, = bundle.instruments
        fees = tuple(replace(fee, currency=0) for fee in binding.maker_fees)
        bundle = replace(bundle, initial_risk=local_risk(bundle.initial_risk),
                         instruments=(replace(binding, maker_fees=fees, taker_fees=fees),))
        data = replace(data, currencies=data.currencies[:1], fx=data.fx[:1],
                       risk_request=local_risk(data.risk_request),
                       instruments=(replace(data.instruments[0], settlement=0),),
                       opening_balances=((0, 0, (218, 0, 0, 0, 0, 0, 0)), (1, 0, (57, 0, 0, 0, 0, 0, 0))))
    request = FinancialExecutionRequestV1(financial=replace(data, order_bundle=bundle,
                                                           carry_bundle=replace(data.carry_bundle, events=events)))
    extra = (ACTUAL_CLOCK, ACTION_RECEIPTS, *((MODELED_RECEIPTS,) if modeled else ()))
    return replace(request, handshake=replace(request.handshake,
        required_capabilities=tuple(sorted(set(request.handshake.required_capabilities).union(extra)))))


def _run(request, *, plan=PLAN):
    with NativeFinancialStreamSessionV2(request, outcome_plan=plan) as owner:
        views = _client_views(owner)
        return views, owner.result(finalize=True)


def _amend_receipt(result):
    row, = (row for row in result.native.financial_action_receipt_frontier_v1()['rows'] if row[1] == 611)
    assert row[3:6] == (103, 0, 22)
    return row[0], row[-1]


def _assert_accounts(result):
    assert _fills(result) == [(101, 0, 5, 3, '100'), (102, 1, 7, -1, '100'),
        (103, 0, 11, -1, '50'), (107, 1, 14, 1, '60'), (103, 0, 14, -1, '49'),
        (103, 0, 18, -1, '53')]
    assert _position_facts(result) == [(0, 0, -148), (1, 0, 40)]
    assert _balances(result) == {(0, 0): (36, 0, 0, 0), (1, 0): (105, 0, 0, 0)}


def _assert_outcome(result, horizon):
    actions = _actions(result)
    alpha, beta = actions['alpha']['completion'], actions['beta']['completion']
    assert beta['terminal_at_ns'] == 17 and beta['status'] == 'closed'
    receipt, dispatch = _amend_receipt(result)
    if horizon < 22:
        assert alpha['status'] == 'open' and alpha['terminal_at_ns'] is None
        assert f'client-receipt:{receipt}' in alpha['pending_obligation_ids'] and dispatch is None
    else:
        assert (alpha['status'], alpha['terminal_at_ns'], alpha['terminal_sequence']) == ('closed', 22, dispatch)
        assert not alpha['pending_obligation_ids']
    metrics = _metrics(result)
    assert [metrics[name] for name in ('closed_count', 'net_pnl', 'allocated_fee', 'win_rate')] == (
        [1, 48, 2, 1.] if horizon < 22 else [2, -134, 6, .5])
    assert actions['alpha']['native_funding_counts'] == {0: -30}
    assert actions['beta']['native_funding_counts'] == {0: 10}


def _assert_pending_receipts(result, cutoff):
    rows = result.native.financial_action_receipt_frontier_v1()['rows']
    assert sorted((row[4], row[5]) for row in rows if row[-1] is None) == (
        [(0, 21), (0, 22)] if cutoff == 19 else [(0, 22)])
    action = result.closed_outcomes()['closed_action']
    assert action['status'] == 'unavailable' and 'explicit finalization' in action['reason']


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('horizon', (19, 21, 22, 24))
def test_flat_modeled_book_waits_for_its_actual_amendment_receipt(cross, horizon):
    _, result = _run(action_request(horizon, cross))
    _assert_accounts(result)
    _assert_outcome(result, horizon)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_modeled_action_restore_keeps_pending_owner_and_once_only_costs(cross):
    root = action_request(19, cross)
    with NativeFinancialStreamSessionV2(root, outcome_plan=PLAN) as owner:
        _client_views(owner)
        result = owner.result()
        _assert_accounts(result)
        _assert_pending_receipts(result, 19)
        body = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    owner, caller = NativeFinancialStreamSessionV2.restore(root, body, outcome_plan=PLAN,
        expected_sha256=sha256(body).hexdigest(), caller_schema=CALLER_SCHEMA)
    with owner:
        assert caller == CALLER_BYTES
        owner.append(action_request(21, cross), expected_generation=0)
        views = _client_views(owner)
        assert views[21][0] == (0, 0)
        _assert_pending_receipts(owner.result(), 21)
        owner.append(action_request(24, cross), expected_generation=1)
        _client_views(owner)
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        result = owner.result(finalize=True)
        _assert_accounts(result)
        _assert_outcome(result, 24)


def test_public_finite_backtest_can_bind_modeled_action_receipts():
    endpoint = QuantBTEndpoint.event_driven(input_mode='orders', backend='rust', profile='audit',
                                          accounting_backend='native_currency_v1')
    result = endpoint.simulate(financial_request=action_request(24, False), outcome_plan=PLAN)
    _assert_accounts(result)
    _assert_outcome(result, 24)


def test_receipt_outcome_requires_the_modeled_capability():
    with pytest.raises(OutcomeInvalid, match='recorded_reports execution source'):
        _run(action_request(24, False, modeled=False))


def test_stream_cannot_drop_the_receipt_capture_policy_after_admission():
    with NativeFinancialStreamSessionV2(action_request(19, False)) as owner:
        _client_views(owner)
        before = owner.state()
        with pytest.raises(ValueError, match='changed immutable observation/risk/audit/execution policy'):
            owner.append(action_request(24, False, modeled=False), expected_generation=0)
        assert owner.state() == before
        owner.append(action_request(24, False), expected_generation=0)
        _client_views(owner)
        assert _amend_receipt(owner.result(finalize=True))[1] is not None


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_observed_fx_costs_do_not_close_an_unconverted_foreign_balance(cross):
    request = action_request(24, cross, foreign=True)
    _, result = _run(request)
    assert result.closed_outcomes()['closed_action']['status'] == 'unavailable'
    view = result.with_action_fx_basis((request,))
    actions = _actions(view)
    for label, owner, fee, funding in (('alpha', 0, 11, -90), ('beta', 1, 5, 30)):
        action = actions[label]
        assert action['completion']['status'] == 'open'
        assert action['completion']['pending_obligation_ids'] == [f'balance:{owner}:1:available']
        assert action['fx_basis_counts']['fee_count'] == fee
        assert action['fx_basis_counts']['funding_count'] == funding
    assert _metrics(view)['closed_count'] == 0 and _metrics(view)['win_rate'] is None


def test_modeled_outcomes_require_an_owned_checkpoint_for_continuation():
    from quantbt.core.financial_action_import import prepare_action_import

    _, result = _run(action_request(19, False))
    with pytest.raises(OutcomeUnavailable, match='require the original owner checkpoint'):
        prepare_action_import((result,))


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_one_match_event_keeps_distinct_receipts_for_two_physical_owners(cross):
    request = action_request(24, cross)
    data = request.financial
    bundle = data.order_bundle
    alpha, beta, close_alpha, amend, close_beta = bundle.scheduled_commands
    commands = (
        replace(alpha, command=replace(alpha.command, demand_count=2)),
        replace(beta, command=replace(beta.command, side=1)),
        replace(close_alpha, command=replace(close_alpha.command, demand_count=2)),
        amend,
        replace(close_beta, command=replace(close_beta.command, side=-1, price_ticks=48)),
    )
    quotes = tuple(replace(row, lots=2) if row.liquidity_id in (1, 96) else
                   replace(row, side=1) if row.liquidity_id == 2 else row for row in bundle.opportunities)
    events = tuple(replace(row, payload=(0, 0, 2)) if row.event_id == 1701 else
                   replace(row, payload=(1, 0, 1)) if row.event_id == 1702 else row
                   for row in data.carry_bundle.events)
    request = replace(request, financial=replace(data, opening_balances=(data.opening_balances[0],
        (1, 0, (110, 0, 0, 0, 0, 0, 0))),
        order_bundle=replace(bundle, scheduled_commands=commands, opportunities=quotes),
        carry_bundle=replace(data.carry_bundle, events=events)))
    _, result = _run(request)
    fills = [row for row in _rows(result, 'account.operations') if row['parent_row'] is None
             and row['kind'] == 'PositionFill' and row['economic_at'] == 14]
    assert [(row['account'], row['correlation_id'], row['price']) for row in fills] == [(0, 103, '49'), (1, 107, '49')]
    cause, = {row['causation_id'] for row in fills}
    receipts = result.native.financial_action_receipt_frontier_v1()['rows']
    assert [(row[3], row[4], row[5]) for row in receipts if row[1] == cause] == [(103, 0, 17), (107, 1, 17)]
    actions = _actions(result)
    assert actions['alpha']['completion']['terminal_at_ns'] == 22
    assert actions['beta']['completion']['terminal_at_ns'] == 17
    assert _balances(result) == {(0, 0): (94, 0, 0, 0), (1, 0): (47, 0, 0, 0)}
    assert [_metrics(result)[key] for key in ('closed_count', 'net_pnl', 'allocated_fee', 'win_rate')] == [2, -187, 5, 0.]
