"""A sealed restated product predecessor constrains native input and restore."""
import pickle

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.product_lifecycle import ProductBundle

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_imported_receipts import _values
from .test_physical_imported_root_restore import _restore

from dataclasses import replace

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_replay import FinancialOperation, FinancialPrice
from quantbt.core.financial_stream_binding import FinancialInputClockV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from .test_physical_action_receipts import _actions, _inputs, _run
from .test_physical_late_product_restatement import request_at


SUCCESSOR_FILL_OPERATION_ID = 3200


def cases(cross, *, instrument=1, overpaid=True):
    original, plan = request_at(35, cross=cross, overpaid=overpaid)
    prior = original.financial
    orders = prior.order_bundle
    marks = (*prior.marks, prior.marks[0])
    instruments = (*prior.instruments, prior.instruments[0])
    symbols = (*orders.instruments, replace(orders.instruments[0], symbol=1, instrument=1))
    risk = replace(orders.initial_risk, frame=replace(orders.initial_risk.frame, marks=marks))
    prior = replace(prior, marks=marks, instruments=instruments,
                    order_bundle=replace(orders, initial_risk=risk, instruments=symbols))
    original = replace(original, financial=prior)
    template, _ = _inputs(55, cross=cross, with_fees=True)
    # The sealed predecessor already owns the template's client and fill identities.
    order_id = 3000
    place = template.financial.order_bundle.scheduled_commands[0]
    place = replace(place,
        command=replace(place.command, command_id=order_id, order_id=order_id,
                        task_id=order_id, symbol=instrument),
        event_id=3100, source_id=3100, economic_at=38, available_at=38, received_at=38)
    report = template.financial.order_bundle.recorded_reports[0]
    report = replace(report, event_id=3300, source_id=3300,
        order_id=order_id, report_id=3400, fill_id=3400,
        economic_at=40, available_at=40, received_at=46, price_ticks=120,
        operation=replace(report.operation, operation_id=SUCCESSOR_FILL_OPERATION_ID,
                          source_event_id=SUCCESSOR_FILL_OPERATION_ID, correlation_id=order_id,
                          economic_at=40, available_at=40, payload=(0, instrument, -1),
                          price='120', fees=((0, 1, 9010),)))
    cash = tuple((a,c,(count,0,0,0,0,0,0)) for a,c,count in (
        (0,0,1260 if overpaid else 1269),(0,1,0),(1,0,1104),(1,1,0)))
    fx = (prior.fx[0], FinancialPrice(1.,27,27,revision=4,maximum_age_ns=100))
    risk = replace(risk, frame=replace(risk.frame, as_of=35, fx=fx))
    trades = (FinancialOperation(71,71,'spot_fill',(0,1,0,50),36,36,price='1',definition_revision=1),
              FinancialOperation(70,70,'position_fill',(0,instrument,1),37,37,price='110',definition_revision=1),
              FinancialOperation(72,72,'spot_fill',(0,1,0,-60),43,43,price='1',definition_revision=1))
    requests = []
    for horizon in (36,44,49,55):
        current = replace(prior, as_of=horizon, fx=fx, audit_plan=replace(prior.audit_plan, opening_at=35),
            carry_bundle=CarryBundle(()), product_bundle=None, opening_balances=cash,
            opening_positions=((0,0,0,0.,-5 if overpaid else -2),(1,0,0,0.,8)),
            order_bundle=replace(prior.order_bundle, started_at=35, initial_risk=risk,
                scheduled_commands=(place,) if horizon>=38 else (), recorded_reports=(report,) if horizon>=40 else ()),
            operations=tuple(row for row in trades if row.available_at <= horizon))
        request=FinancialExecutionRequestV1(financial=current)
        caps=tuple(sorted(set(request.handshake.required_capabilities)|set(template.handshake.required_capabilities)))
        requests.append(replace(request,handshake=replace(request.handshake,required_capabilities=caps)))
    return original,requests,plan


CLOCKS=tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (70,72))


def _config(prior, plan):
    return dict(execution_source='recorded_reports', outcome_plan=plan,
                imported_action_prefix=prior.action_prefix_for_import())


@pytest.mark.parametrize('cross',(False,True),ids=('isolated','cross'))
def test_imported_expired_exposure_refuses_root_and_append_before_financial_mutation(cross):
    source,(root,middle,_,_),plan=cases(cross,instrument=0)
    prior=_run(source,plan).with_action_fx_basis(source)
    config=_config(prior,plan)
    with pytest.raises(ValueError,match='after the imported native product trading boundary'):
        NativeFinancialStreamSessionV2(middle,**config)
    with NativeFinancialStreamSessionV2(root,**config) as owner:
        _advance(owner)
        live=owner.result()
        assert live.closed_outcomes()['closed_action']['status']=='unavailable'
        before=owner.state()
        journal=live.financial_audit_page('account.cash_postings',0)['rows']
        checkpoint=owner.checkpoint(caller_schema=CALLER_SCHEMA,caller_state=CALLER_BYTES)
        with pytest.raises(ValueError,match='after the imported native product trading boundary'):
            owner.append(middle,financial_clocks=CLOCKS,expected_generation=0)
        assert owner.state()==before
        assert owner.result().financial_audit_page('account.cash_postings',0)['rows']==journal
        assert owner.checkpoint(caller_schema=CALLER_SCHEMA,caller_state=CALLER_BYTES)==checkpoint
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills==1
        assert owner.result().native.order_execution.original_fill_count==0


@pytest.mark.parametrize('cross',(False,True),ids=('isolated','cross'))
@pytest.mark.parametrize('overpaid',(False,True),ids=('receivable','payable'))
def test_imported_restatement_keeps_cash_funding_and_original_receipts_for_a_distinct_instrument(cross,overpaid):
    source,(root,middle,received,terminal),plan=cases(cross,overpaid=overpaid)
    prior=_run(source,plan).with_action_fx_basis(source)
    config=_config(prior,plan)
    with NativeFinancialStreamSessionV2(root,**config) as owner:
        _advance(owner)
        before=owner.result()
        assert before.closed_outcomes()['closed_action']['status']=='unavailable'
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills==1
        checkpoint=owner.checkpoint(caller_schema=CALLER_SCHEMA,caller_state=CALLER_BYTES)
    config['imported_action_prefix']=pickle.loads(pickle.dumps(config['imported_action_prefix'],protocol=5))
    with _restore(root,checkpoint,config) as resumed:
        resumed.append(middle,financial_clocks=CLOCKS,expected_generation=0)
        _advance(resumed)
        assert resumed.continuation_work()['inherited_nonzero_fills']==1
        assert resumed.continuation_work()['physical_suffix'].original_nonzero_fills==3
        checkpoint=resumed.checkpoint(caller_schema=CALLER_SCHEMA,caller_state=CALLER_BYTES)
    with _restore(root,checkpoint,config) as close:
        close.append(received,expected_generation=1)
        assert _advance(close)==[46,49]
        close.append(terminal,expected_generation=2)
        assert _advance(close)==[]
        assert close.continuation_work()['inherited_nonzero_fills']==4
        assert close.continuation_work()['physical_suffix'].original_nonzero_fills==0
        result=close.result(finalize=True).with_action_fx_basis((root,middle,received,terminal))
    values=result.closed_outcomes()['closed_action']
    assert _values(values)==[2,-27 if overpaid else -18,13,.5]
    funding=next(row['value'] for row in values['metrics'] if row['metric_id'].endswith('.allocated_funding_cost'))
    assert funding==14
    actions=_actions(result)
    assert [(actions[name]['reporting_net_count'],actions[name]['completion']['terminal_at_ns'])
            for name in ('alpha','beta')]==[(69 if overpaid else 78,49),(-96,33)]
    assert _values(result.closed_outcomes(start_ns=35,end_ns=55)['closed_action'])==[1,69 if overpaid else 78,6,1.]
    assert result.native.order_execution.original_fill_count==1
    rows=result.financial_audit_page('account.terminal_balances',0)['rows']
    assert [r['available'] for r in rows]==[1269 if overpaid else 1278,0,1104,0]


def test_imported_native_boundary_refuses_a_replacement_product_definition():
    source,(root,_,_,_),plan=cases(False)
    prior=_run(source,plan).with_action_fx_basis(source)
    definition=source.financial.product_bundle.events[0]
    bogus=replace(definition,economic_at=35,available_at=35,
        profile=replace(definition.profile,last_trade=40,fixing_start=41,fixing_end=41,expires_at=41,earliest_payment=41))
    current=FinancialExecutionRequestV1(financial=replace(root.financial,product_bundle=ProductBundle((bogus,))))
    current=replace(current,handshake=replace(current.handshake,required_capabilities=tuple(sorted({
        *current.handshake.required_capabilities,*root.handshake.required_capabilities}))))
    with pytest.raises(ValueError,match='imported native product lifecycle definition changed'):
        NativeFinancialStreamSessionV2(current,**_config(prior,plan))


def test_imported_native_boundary_cannot_be_skipped_by_omitting_the_prefix():
    from quantbt.core.financial_replay import native_financial_module
    from quantbt.core.financial_stream_binding import prepare_financial_stream_before
    from quantbt.core.outcome_source import OutcomeInvalid

    source,(root,_,_,_),plan=cases(False)
    prior=_run(source,plan).with_action_fx_basis(source).action_prefix_for_import()
    before=prepare_financial_stream_before(root,outcome_plan=plan,execution_source='recorded_reports',
                                            action_import_identity=prior.identity)
    native=native_financial_module(root)
    with pytest.raises(OutcomeInvalid,match='requires its sealed predecessor'):
        native.NativeFeedbackSessionCore.from_financial_stream_v2(root,before)


def test_imported_native_boundary_covers_recorded_reports_and_order_placement_without_raw_fill():
    source,(_,middle,_,_),plan=cases(True,instrument=0)
    prefix=_config(_run(source,plan).with_action_fx_basis(source),plan)
    component=middle.financial
    # The rejected inputs contain neither a raw position fill nor a new product definition.
    component=replace(component,operations=())
    for fields in (dict(scheduled_commands=()),dict(recorded_reports=())):
        orders=replace(component.order_bundle,**fields)
        request=replace(middle,financial=replace(component,order_bundle=orders))
        with pytest.raises(ValueError,match='after the imported native product trading boundary'):
            NativeFinancialStreamSessionV2(request,**prefix)


def test_native_boundary_is_retained_through_an_intermediate_owner_without_products():
    source,(_,_,_,middle),plan=cases(True)
    prior=_run(source,plan).with_action_fx_basis(source)
    with NativeFinancialStreamSessionV2(middle, **_config(prior, plan)) as owner:
        _advance(owner)
        bridge = owner.result(finalize=True).with_action_fx_basis((middle,))
    assert _values(bridge.closed_outcomes()['closed_action'])==[2,-27,13,.5]
    component=middle.financial
    bound=component.order_bundle
    risk=replace(bound.initial_risk,frame=replace(bound.initial_risk.frame,as_of=55))
    opening=((0,0,0,0.,-5),(0,1,0,0.,10),(1,0,0,0.,8))
    cash=((0,0,(1269,0,0,0,0,0,0)),*component.opening_balances[1:])
    attempted=FinancialOperation(80,80,'position_fill',(0,0,1),58,58,price='110',definition_revision=1)
    tail=replace(middle,financial=replace(component,as_of=60,opening_balances=cash,opening_positions=opening,
          audit_plan=replace(component.audit_plan,opening_at=55),operations=(attempted,),
          order_bundle=replace(bound,started_at=55,initial_risk=risk,scheduled_commands=(),recorded_reports=())))
    with pytest.raises(ValueError,match='after the imported native product trading boundary'):
        NativeFinancialStreamSessionV2(tail,**_config(bridge,plan))
