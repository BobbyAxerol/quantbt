"""Join real imported physical holdings to their final V6 client receipts."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryEvent
from quantbt.core.financial_action_receipts import RECEIPT_HISTORY_KEY
from quantbt.core.financial_replay import FinancialCurrency, FinancialOperation, FinancialPrice
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable
from quantbt.core.risk import CollateralSchedule, CollateralTier

from .test_physical_action_durable_receipts import _advance
from .test_physical_action_receipts import _actions, _inputs, _run


def _imported_requests(horizon, *, cross):
    template, plan = _inputs(horizon, cross=cross, with_fees=True)
    component = template.financial
    fx = tuple(FinancialPrice(rate, 0, 0, revision=1, maximum_age_ns=100) for rate in (1., 2.))
    cash = tuple((a, c, (100, 0, 0, 0, 0, 0, 0)) for a in (0, 1) for c in (0, 1))
    component = replace(component, currencies=(FinancialCurrency('1'), FinancialCurrency('1')),
                        instruments=(replace(component.instruments[0], settlement=1),),
                        fx=fx, opening_balances=cash)
    orders = component.order_bundle
    risk = orders.initial_risk
    collateral = CollateralSchedule(1, (CollateralTier(None, 1.),))
    risk = replace(risk, frame=replace(risk.frame, fx=fx), profiles=tuple(
        replace(profile, collateral=(*profile.collateral, collateral)) for profile in risk.profiles))
    alpha, beta = orders.scheduled_commands
    beta = replace(beta, command=replace(beta.command, side=1, price_ticks=99))
    reports = tuple(replace(report, operation=replace(report.operation, payload=(owner, 0, side),
                            fees=tuple((1, amount, source) for _, amount, source in report.operation.fees)))
                    for owner, side, report in zip((0, 1), (-1, 1), orders.recorded_reports, strict=True))
    current_orders = replace(orders, scheduled_commands=(alpha, beta), recorded_reports=reports, initial_risk=risk)
    prior_orders = replace(current_orders, scheduled_commands=(), recorded_reports=(),
                           profile=replace(current_orders.profile, feedback_latency_ns=0))
    carry = replace(component.carry_bundle, events=(
        CarryEvent(601, 'fx', (1, 100), 22, 22, 601, 0, reference='3', revision=2),
        CarryEvent(602, 'fx', (1, 100), 26, 26, 602, 0, reference='1', revision=3)))
    conversions = tuple(FinancialOperation(50 + a, 50 + a, 'spot_fill', (a, 1, 0, -count), at, at,
                        price=price, fees=((0, 1, 900 + a),), definition_revision=1)
                        for a, (count, at, price) in enumerate(((108, 23, '3'), (102, 27, '1'))))
    alpha, beta = component.operations
    prior = replace(component, as_of=3, operations=(alpha, replace(beta, payload=(1, 0, -1))), order_bundle=prior_orders)
    current = replace(component, opening_positions=((0, 0, 1, 100., 0), (1, 0, -1, 100., 0)),
                      operations=conversions, order_bundle=current_orders, carry_bundle=carry,
                      audit_plan=replace(component.audit_plan, opening_at=3))

    def envelope(financial):
        request = FinancialExecutionRequestV1(financial=financial)
        required = set(request.handshake.required_capabilities) | set(template.handshake.required_capabilities)
        return replace(request, handshake=replace(request.handshake, required_capabilities=tuple(sorted(required))))

    return envelope(prior), envelope(current), plan


def _first_owner(request, plan):
    with NativeFinancialStreamSessionV2(request, execution_source='recorded_reports', outcome_plan=plan) as owner:
        _advance(owner)
        return owner.result(finalize=True)


def _values(report):
    metrics = {r['metric_id'].rsplit('.', 1)[-1]: r['value'] for r in report['metrics']}
    return [metrics[name] for name in ('closed_count', 'net_pnl', 'allocated_fee', 'win_rate')]


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
@pytest.mark.parametrize('horizon', (29, 35))
def test_imported_actions_keep_actual_receipts_and_lifetime_fx(cross, horizon):
    prior_request, current_request, plan = _imported_requests(horizon, cross=cross)
    prior = _first_owner(prior_request, plan).with_action_fx_basis((prior_request,))
    assert _values(prior.closed_outcomes()['closed_action']) == [0, 0, 0, None]
    current = _run(current_request, plan)
    assert current.closed_outcomes()['closed_action']['status'] == 'unavailable'
    with pytest.raises(OutcomeUnavailable, match='imported opening positions'):
        current.with_action_fx_basis(current_request)
    result = current.with_action_history(prior).with_action_fx_basis(current_request)
    assert result.native is current.native
    actions = tuple(_actions(result).values())
    assert [row['completion']['terminal_at_ns'] for row in actions] == [29, 33 if horizon == 35 else None]
    assert [row['reporting_net_count'] for row in actions] == [123, -99 if horizon == 35 else None]
    group = result.closed_outcomes()['closed_action']
    assert _values(group) == ([1, 123, 5, 1.] if horizon == 29 else [2, 24, 12, .5])
    assert len(group['source']['history']['segments']) == 2
    retained = dict(result.metadata)
    retained.pop(RECEIPT_HISTORY_KEY)
    missing = replace(result, metadata=retained).closed_outcomes()['closed_action']
    assert missing['status'] == 'unavailable' and 'prior V6 receipt history' in missing['reason']
    cash = result.financial_audit_page('account.terminal_balances', 0)['rows']
    assert [row['available'] for row in cash] == [423, 0, 201, 0]
    for start, baseline in ((3, 600), (14, 620), (23, 830)):
        scoped = result.closed_outcomes(start_ns=start, end_ns=horizon)['closed_action']
        assert scoped['status'] == 'available', scoped
        assert scoped['source']['scope_opening_available_count'] == baseline
    if horizon == 35:
        scoped = result.closed_outcomes(start_ns=33, end_ns=35)['closed_action']
        assert _values(scoped) == [1, -99, 7, 0.]


@pytest.mark.parametrize('mismatch', ('basis', 'pending'))
def test_imported_action_rejects_lost_prior_authority(mismatch):
    prior, current, plan = _imported_requests(35, cross=True)
    data = prior.financial
    if mismatch == 'basis':
        first, last = data.operations
        data = replace(data, operations=(replace(first, price='101'), last))
        error, message = OutcomeInvalid, 'position/basis/realized continuity'
    else:
        orders = data.order_bundle
        data = replace(data, order_bundle=replace(orders, profile=replace(orders.profile, feedback_latency_ns=6)))
        error, message = OutcomeUnavailable, 'pending account receipts require a sealed native stream handoff'
    changed = replace(prior, financial=data)
    original = _first_owner(changed, plan).with_action_fx_basis((changed,))
    with pytest.raises(error, match=message):
        _run(current, plan).with_action_history(original)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
def test_closed_action_in_prior_owner_keeps_its_original_receipt(cross):
    request, plan = _inputs(35, cross=cross, with_fees=True)
    financial = request.financial
    bundle = financial.order_bundle
    alpha, beta = bundle.scheduled_commands
    alpha_report, beta_report = bundle.recorded_reports
    prior = replace(financial, as_of=15, order_bundle=replace(bundle, scheduled_commands=(alpha,),
                                                             recorded_reports=(alpha_report,)))
    prior_result = _run(replace(request, financial=prior), plan)
    assert [r['completion']['terminal_at_ns'] for r in _actions(prior_result).values()] == [14, None]

    beta = replace(beta, economic_at=16, available_at=16, received_at=16)
    beta_report = replace(beta_report, economic_at=20, available_at=20,
                          operation=replace(beta_report.operation, economic_at=20, available_at=20))
    current = replace(financial, opening_positions=((0, 0, 0, 0., 10), (1, 0, 1, 100., 0)),
                      opening_balances=((0, 0, (108, 0, 0, 0, 0, 0, 0)), financial.opening_balances[1]),
                      operations=(), audit_plan=replace(financial.audit_plan, opening_at=15),
                      order_bundle=replace(bundle, scheduled_commands=(beta,), recorded_reports=(beta_report,)))
    result = _run(replace(request, financial=current), plan).with_action_history(prior_result)
    actions = tuple(_actions(result).values())
    assert [row['completion']['terminal_at_ns'] for row in actions] == [14, 31]
    assert _values(result.closed_outcomes()['closed_action']) == [2, 0, 5, .5]
    for start, expected in ((14, [2, 0, 5, .5]), (15, [1, -8, 3, 0.])):
        scope = result.closed_outcomes(start_ns=start, end_ns=35)['closed_action']
        assert scope['source']['scope_opening_available_count'] == 208
        assert _values(scope) == expected
