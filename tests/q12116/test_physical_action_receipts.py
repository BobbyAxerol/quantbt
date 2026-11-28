"""Integration controls against the actual native client receipt frontier."""
from dataclasses import replace

import pytest

def _inputs(horizon, *, cross=False, beta_receipt=31, legacy=False, with_fees=False):
    from quantbt import FinancialActionPlanV2, FinancialActionPlanV6, FinancialActionScopeV1
    from quantbt.core.carry import CarryBundle
    from quantbt.core.financial_actual_clock import CAPABILITY as CLOCK_CAPABILITY
    from quantbt.core.financial_action_receipts import CAPABILITY
    from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
    from quantbt.core.financial_replay import (FinancialCurrency, FinancialInstrument, FinancialOperation,
        FinancialPrice, FinancialReplayRequest)
    from quantbt.core.financial_transport import FinancialExecutionRequestV1
    from quantbt.core.order_execution import (OrderExecutionBundle, OrderExecutionCommand, OrderExecutionInstrument,
        OrderExecutionProfile, OrderExecutionScheduledCommand)
    from quantbt.core.order_recorded import OrderExecutionRecordedReport
    from quantbt.core.order_risk_observations import RecordedOrderRiskObservationPlanV1
    from quantbt.core.risk import (
        CollateralSchedule, CollateralTier, CrossMarginRiskProfileV1, MarginParameters, RiskFrame, RiskProfile, RiskRequest,
    )

    def order(account, identifier, submit, limit, fill, available, received):
        command=OrderExecutionCommand(action='place',command_id=identifier,order_id=identifier,task_id=identifier,
            revision_id=1,account=account,symbol=0,side=-1,style='limit',price_ticks=limit,tif='gtc',
            demand_unit='lots',demand_count=1,reduce_only=True,post_only=False)
        scheduled=OrderExecutionScheduledCommand(command=command,event_id=identifier+100,source_id=identifier+100,
            source_sequence=0,economic_at=submit,available_at=submit,received_at=submit)
        fees = ((0, 2 + account, 700 + account),) if with_fees else ()
        op=FinancialOperation(identifier+200,identifier+200,'position_fill',(account,0,-1),available,available,
            correlation_id=identifier,price=str(fill),definition_revision=1,fees=fees)
        report=OrderExecutionRecordedReport(event_id=identifier+300,source_id=identifier+300,source_sequence=0,
            economic_at=available,available_at=available,received_at=received,order_id=identifier,report_id=identifier+400,
            order_revision_id=1,mode='incremental',quantity_lots=1,fill_id=identifier+400,price_ticks=fill,operation=op)
        return scheduled,report

    scheduled,reports=zip(order(0,10,4,105,110,8,14),order(1,20,5,90,95,12,beta_receipt),strict=True)
    binding=OrderExecutionInstrument(symbol=0,definition_revision=1,kind='position',instrument=0,
        price_quantum='1',quantity_quantum='1',minimum_lots=1,maximum_lots=8,minimum_quote_notional_count=0,
        lower_price_ticks=1,upper_price_ticks=1000)
    profile=OrderExecutionProfile(revision=1,maximum_orders=8,maximum_reports_per_order=8,maximum_commands_per_callback=1,
        submit_latency_ns=0,cancel_latency_ns=0,amend_latency_ns=0,feedback_latency_ns=6)
    fx=(FinancialPrice(1.,0,0,maximum_age_ns=100),)
    marks=(FinancialPrice(100.,0,0,maximum_age_ns=100),)
    profiles = []
    for account in (0, 1):
        policy = dict(account=account, profile_id=1, revision=1, effective_at=0, available_at=0,
                      maximum_age_ns=100, margin=MarginParameters(.1, .05),
                      collateral=(CollateralSchedule(0, (CollateralTier(None, 1.),)),))
        profiles.append(CrossMarginRiskProfileV1(pool_id=1, **policy) if cross else RiskProfile(method='gross', **policy))
    risk = RiskRequest(RiskFrame(0, 0, fx, marks), tuple(profiles))
    bundle=OrderExecutionBundle(profile=profile,instruments=(binding,),scheduled_commands=scheduled,recorded_reports=reports,
        initial_risk=risk,risk_observation_plan=RecordedOrderRiskObservationPlanV1())
    opening_fills=tuple(FinancialOperation(30+a,30+a,'position_fill',(a,0,1),1+a,1+a,price='100',definition_revision=1)
        for a in (0,1))
    request=FinancialReplayRequest(accounts=(0,1),currencies=(FinancialCurrency('1'),), instruments=(FinancialInstrument(0,'1'),),
        as_of=horizon,reporting_currency=0,fx=fx,marks=marks,opening_balances=tuple((a,0,(100,0,0,0,0,0,0)) for a in (0,1)),
        operations=opening_fills,retention='audit',admission='model_proposal',order_bundle=bundle,carry_bundle=CarryBundle(()))
    audit=FinancialAuditPlanV1(opening_at=0,maximum_operations=48,maximum_cash_postings=128,
        maximum_position_postings=64,maximum_state_cells=256,maximum_auxiliary_rows=2048)
    typed=FinancialExecutionRequestV1(financial=FinancialAuditedReplayRequestV2.from_financial(request,audit_plan=audit))
    typed=replace(typed,handshake=replace(typed.handshake,required_capabilities=(*typed.handshake.required_capabilities,CLOCK_CAPABILITY, *((CAPABILITY,) if not legacy else ()))))
    plan_type = FinancialActionPlanV2 if legacy else FinancialActionPlanV6
    plan=plan_type(actions=tuple(FinancialActionScopeV1(action_id=label,accounts=(a,),strategy_id=label)
        for a,label in enumerate(('alpha','beta'))),reporting_currency=0)
    return typed,plan


def _run(request, plan):
    from quantbt import QuantBTEndpoint
    endpoint = QuantBTEndpoint.event_driven(input_mode='orders', backend='rust',
                                           profile='audit', accounting_backend='native_currency_v1')
    return endpoint.simulate(financial_request=request, outcome_plan=plan)


def _actions(result):
    action = result.closed_outcomes()['closed_action']
    assert action['status'] == 'available', action
    return {row['action_id']: row for row in action['source']['actions']}


def _metrics(result):
    return {row['metric_id'].rsplit('.', 1)[-1]: row['value']
            for row in result.closed_outcomes()['closed_action']['metrics']}


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
@pytest.mark.parametrize('horizon', (17, 35))
def test_actual_action_receipt_remains_with_its_physical_owner(cross, horizon):
    result = _run(*_inputs(horizon, cross=cross))
    alpha, beta = (_actions(result)[label] for label in ('alpha', 'beta'))
    assert alpha['completion']['status'] == 'closed'
    assert alpha['completion']['terminal_at_ns'] == 14
    assert alpha['native_net_counts'] == {0: 10}
    assert beta['native_net_counts'] == {0: -5}
    assert result.native.order_execution.original_fill_count == 2
    metrics = _metrics(result)
    if horizon < 31:
        assert beta['completion']['status'] == 'open'
        assert beta['completion']['terminal_at_ns'] is None
        pending, exit_witness = beta['completion']['pending_obligation_ids']
        assert pending.startswith('client-receipt:') and exit_witness == 'orders:no-received-monetary-exit'
        assert (metrics['closed_count'], metrics['net_pnl'], metrics['win_rate']) == (1, 10, 1.)
    else:
        assert beta['completion']['status'] == 'closed'
        assert beta['completion']['terminal_at_ns'] == 31
        assert alpha['completion']['terminal_sequence'] < beta['completion']['terminal_sequence']
        assert (metrics['closed_count'], metrics['net_pnl'], metrics['win_rate']) == (2, 5, .5)


@pytest.mark.parametrize('horizon', (17, 35))
def test_paid_fees_follow_the_closed_action_population_once(horizon):
    result = _run(*_inputs(horizon, cross=True, with_fees=True))
    actions = _actions(result)
    assert [row['native_net_counts'] for row in actions.values()] == [{0: 8}, {0: -8}]
    assert [row['native_fee_counts'] for row in actions.values()] == [{0: 2}, {0: 3}]
    m = _metrics(result)
    assert (m['closed_count'], m['net_pnl'], m['allocated_fee'], m['win_rate']) == (
        (1, 8, 2, 1.) if horizon == 17 else (2, 0, 5, .5))


def test_tied_receipt_times_keep_separate_native_dispatch_sequences():
    alpha, beta = _actions(_run(*_inputs(35, beta_receipt=14))).values()
    assert alpha['completion']['terminal_at_ns'] == beta['completion']['terminal_at_ns'] == 14
    assert alpha['completion']['terminal_sequence'] != beta['completion']['terminal_sequence']


def test_unassigned_future_market_event_remains_a_completion_barrier():
    actions = _actions(_run(*_inputs(10)))
    assert all(row['completion']['status'] == 'open' and
               'carry:unassigned-future-events' in row['completion']['pending_obligation_ids']
               for row in actions.values())


def test_v2_retains_historical_horizon_boundaries():
    actions = _actions(_run(*_inputs(35, legacy=True)))
    assert [row['completion']['terminal_at_ns'] for row in actions.values()] == [35, 35]


def test_new_action_plan_requires_explicit_receipt_capability():
    from quantbt.core.financial_action import prepare_financial_action
    from quantbt.core.financial_action_receipts import CAPABILITY
    request, plan = _inputs(35)
    request = replace(request, handshake=replace(request.handshake, required_capabilities=tuple(
        cap for cap in request.handshake.required_capabilities if cap != CAPABILITY)))
    with pytest.raises(ValueError, match='actual clock and receipt capabilities'):
        prepare_financial_action(plan, request)


def _assert_action_interval(result, start, end, expected):
    action = result.closed_outcomes(start_ns=start, end_ns=end)['closed_action']
    assert action['status'] == 'available', action
    assert action['contract']['scope'] == 'scoped'
    assert (action['contract']['baseline_time_ns'], action['contract']['scope_end_ns']) == (start, end)
    assert action['source']['scope_opening_available_count'] == 200
    metrics = {row['metric_id'].rsplit('.', 1)[-1]: row['value'] for row in action['metrics']}
    assert tuple(metrics[key] for key in (
        'closed_count', 'net_pnl', 'allocated_fee', 'win_rate', 'open_at_observation_end_count',
    )) == expected


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
def test_action_interval_selects_by_actual_receipt_and_retains_lifetime_fee(cross):
    result = _run(*_inputs(35, cross=cross, with_fees=True))
    _assert_action_interval(result, 15, 35, (1, -8, 3, 0., 0))
    _assert_action_interval(result, 31, 35, (1, -8, 3, 0., 0))
    _assert_action_interval(result, 32, 35, (0, 0, 0, None, 0))
    unsupported = result.closed_outcomes(start_ns=14, end_ns=17)['closed_action']
    assert unsupported['status'] == 'unavailable' and not unsupported['metrics']
    assert 'original observation at scope end' in unsupported['reason']


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
def test_action_interval_uses_the_matched_earlier_receipt_observation(cross):
    result = _run(*_inputs(17, cross=cross, with_fees=True))
    _assert_action_interval(result, 14, 17, (1, 8, 2, 1., 1))
    _assert_action_interval(result, 15, 17, (0, 0, 0, None, 1))
