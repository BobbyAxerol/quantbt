"""Independent source-fact goldens through the real public financial route."""
from copy import deepcopy
from dataclasses import asdict, replace
import pickle

import numpy as np
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import FinancialCurrency, FinancialOperation, FinancialPrice, FinancialReplayRequest
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.contracts.compatibility import BoundaryHandshakeV1
from quantbt.contracts._shared import ContractError
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionInstrument,
    OrderExecutionProfile, OrderExecutionScheduledCommand,
)
from quantbt.core.order_recorded import OrderExecutionRecordedReport


def place(lots=3):
    return OrderExecutionCommand(command_id=10, action="place", order_id=10,
        task_id=10, revision_id=1, account=0, symbol=0, side=1, style="limit",
        price_ticks=1000, tif="gtc", demand_unit="lots", demand_count=lots,
        reduce_only=False, post_only=False)


def scheduled(command, event=1, at=1):
    return OrderExecutionScheduledCommand(command=command, event_id=event,
        source_id=event+100, source_sequence=0, economic_at=at, available_at=at, received_at=at)


def fact(identity, at, lots=1, ticks=1000, fees=()):
    return FinancialOperation(operation_id=identity, source_event_id=identity,
        kind="spot_fill", payload=(0,1,0,lots*100), price=str(ticks/100),
        economic_at=at, available_at=at, correlation_id=10,
        definition_revision=1, fees=fees)


def report(identity, at, quantity, *, mode="cumulative", operation=None, received=None):
    return OrderExecutionRecordedReport(event_id=identity-90, source_id=identity+100,
        source_sequence=0, economic_at=at, available_at=at,
        received_at=at+2 if received is None else received, order_id=10,
        report_id=identity, order_revision_id=1, mode=mode, quantity_lots=quantity,
        operation=operation, **({"cumulative_sequence":identity} if mode=="cumulative" else
                               {"fill_id":identity,"price_ticks":1000}))


def request(retention="audit", *, lots=3, reports=None, commands=None, mode="cumulative", decisions=()):
    if reports is None:
        rows = tuple(report(100+i,10+i,i+1,operation=fact(1000+i,10+i)) for i in range(3))
        reports = rows+(replace(rows[-1],event_id=13,source_id=203),
                        replace(rows[-1],event_id=14,source_id=204,report_id=103,
                                cumulative_sequence=103,available_at=13,received_at=15,operation=None))
    bundle = OrderExecutionBundle(profile=OrderExecutionProfile(revision=1,
        maximum_orders=16, maximum_reports_per_order=64, maximum_commands_per_callback=8,
        submit_latency_ns=0, cancel_latency_ns=4, amend_latency_ns=0,
        feedback_latency_ns=2, report_mode=mode),
        instruments=(OrderExecutionInstrument(symbol=0,definition_revision=1,kind="spot",
            base=1,quote=0,price_quantum="0.01",quantity_quantum="1",minimum_lots=1,
            maximum_lots=100,minimum_quote_notional_count=0),),
        scheduled_commands=(scheduled(place(lots)),) if commands is None else commands,
        recorded_reports=reports,decision_times=decisions)
    return FinancialReplayRequest(accounts=(0,),currencies=(FinancialCurrency("0.01"),)*2,
        operations=(),as_of=50,reporting_currency=0,
        fx=(FinancialPrice(1,0,0,maximum_age_ns=100),FinancialPrice(10,0,0,maximum_age_ns=100)),
        opening_balances=((0,0,(100000,0,0,0,0,0,0)),),retention=retention,
        admission="model_proposal",order_bundle=bundle,
        observation_plan=FinancialObservationPlan(opening_at=0,grid_times=(9,16,49)))


def endpoint(retention="audit", mode="orders"):
    return QuantBTEndpoint.event_driven(input_mode=mode,
        profile={"audit":"audit","compact":"research","score":"optimize"}[retention],
        backend="rust",accounting_backend="native_currency_v1")


def balances(native):
    return dict(zip(map(tuple,native.balance_keys.reshape(-1,2)),
                    map(tuple,native.balance_counts.reshape(-1,7)),strict=True))


@pytest.mark.parametrize("retention",["score","compact","audit"])
@pytest.mark.parametrize("transport",["legacy","envelope","mapping"])
def test_cumulative_retry_dedup_retention_and_single_static_execution(retention,transport,monkeypatch):
    import _quantbt_native as native
    original = native.run_financial_account_v1
    calls=[]
    walks=[]
    validate=FinancialExecutionRequestV1.validate_components
    def walk(value):
        walks.append(value)
        return validate(value)
    monkeypatch.setattr(FinancialExecutionRequestV1,"validate_components",walk)
    def once(value):
        calls.append(value)
        return original(value)
    monkeypatch.setattr(native,"run_financial_account_v1",once)
    component=request(retention)
    value=component if transport=="legacy" else FinancialExecutionRequestV1(financial=component)
    if transport=="mapping":
        value={"schema_version":1,"financial":component,"handshake":asdict(value.handshake)}
    result=endpoint(retention).simulate(financial_request=value)
    assert len(calls)==1
    if transport=="mapping":
        assert type(calls[0]) is FinancialExecutionRequestV1 and calls[0].financial is component
    else: assert calls[0] is value
    assert len(walks)==(0 if transport=="legacy" else 1)
    assert balances(result.native)=={(0,0):(97000,0,0,0,0,0,0),(0,1):(300,0,0,0,0,0,0)}
    assert result.nav==1000
    orders=result.native.order_execution
    assert orders.original_fill_count==3
    assert tuple(orders.order_quantities.reshape(-1,8)[0][:5])==(3,3,3,0,0)
    assert orders.reports_available is (retention=="audit")
    assert result.observation_history is not None
    assert not result.observation_history.buffers["nav"].flags.writeable
    assert result.metadata["callback_invocations"]==0
    assert result.metadata["economic_fidelity"]=="CALLER_RECORDED_FACTS_NOT_AUTHENTICATED_VENUE_DATA"
    assert result.metadata["matching_status"]=="RECORDED_FACTS_NO_SYNTHETIC_MATCHING"
    if transport!="legacy":
        assert "order_recorded_reports_v1" in result.metadata["financial_transport_capabilities"]


def test_total_amend_ten_to_eight_after_three_fills_leaves_five():
    amend=OrderExecutionCommand(command_id=20,action="amend",order_id=10,
        revision_id=2,demand_unit="lots",demand_count=8)
    q=request(lots=10,commands=(scheduled(place(10)),scheduled(amend,event=2,at=16)))
    result=endpoint().simulate(financial_request=FinancialExecutionRequestV1(financial=q))
    amounts=result.native.order_execution.order_quantities.reshape(-1,8)[0]
    assert tuple(amounts[:5])==(10,8,3,5,5)
    assert balances(result.native)[(0,0)][:2]==(92000,5000)
    assert result.nav==1000


def test_recorded_fees_retry_once_and_same_request_has_fresh_owners():
    q=request()
    rows=tuple(replace(r,operation=replace(r.operation,fees=((0,10,777),)))
               if r.operation is not None else r for r in q.order_bundle.recorded_reports)
    q=replace(q,order_bundle=replace(q.order_bundle,recorded_reports=rows))
    results=[endpoint().simulate(financial_request=q) for _ in range(2)]
    for result in results:
        assert balances(result.native)[(0,0)][0]==96970
        assert balances(result.native)[(0,1)][0]==300
        assert result.nav==pytest.approx(999.7)
        assert result.native.order_execution.original_fill_count==3
    assert results[0].native is not results[1].native


def test_quantity_notice_without_fact_cannot_invent_financial_fill():
    q=request(reports=(report(100,10,1),))
    with pytest.raises(ValueError,match="actual financial fact") as raised:
        endpoint().simulate(financial_request=FinancialExecutionRequestV1(financial=q))
    partial=raised.value.quantbt_financial_partial
    assert partial.order_execution.original_fill_count==0
    assert balances(partial)[(0,0)][:2]==(97000,3000)
    assert (0,1) not in balances(partial)


def test_quantity_mismatch_and_conflicting_retry_preserve_only_committed_facts():
    q=request()
    first=q.order_bundle.recorded_reports[0]
    for rows,expected in (
        ((replace(first,operation=fact(1000,10,2)),),0),
        ((first,replace(first,event_id=20,source_id=220,
                        operation=replace(first.operation,fees=((0,1,777),)))),1),
    ):
        changed=replace(q,order_bundle=replace(q.order_bundle,recorded_reports=rows))
        with pytest.raises(ValueError) as raised:
            endpoint().simulate(financial_request=changed)
        partial=raised.value.quantbt_financial_partial
        assert partial.order_execution.original_fill_count==expected
        assert balances(partial).get((0,1),(0,))[0]==expected*100


class Observer:
    def __init__(self): self.views=[]
    def on_order_event(self,context):
        self.views.append((context.received_at,context.known_balance_count(0,1),
            tuple(context.observations.received_report_ids.tolist())))


def test_cancel_overtakes_details_terminal_correction_and_future_prefix_are_causal():
    original=fact(1000,10,3)
    first=report(100,10,3,mode="incremental",operation=original,received=30)
    replacement=replace(original,payload=(0,1,0,200),price="9",available_at=40,revision=1)
    correction=FinancialOperation(operation_id=1001,source_event_id=1000,kind="correction",
        payload=(1000,),economic_at=10,available_at=40,correlation_id=10,
        definition_revision=1,revision=1,replacement=replacement)
    last=replace(first,event_id=11,source_id=211,report_id=101,report_revision=1,
        previous_report_id=100,quantity_lots=2,price_ticks=900,available_at=40,
        received_at=42,operation=correction)
    cancel=OrderExecutionCommand(command_id=20,action="cancel",order_id=10)
    q=request(lots=10,reports=(first,last),mode="incremental",decisions=(27,),
        commands=(scheduled(place(10)),scheduled(cancel,event=2,at=20)))
    observer=Observer()
    result=endpoint(mode="strategy").simulate(financial_request=FinancialExecutionRequestV1(financial=q),strategy=observer)
    assert balances(result.native)=={(0,0):(98200,0,0,0,0,0,0),(0,1):(200,0,0,0,0,0,0)}
    at27=next(view for view in observer.views if view[0]==27)
    assert at27[1]==0
    assert result.native.order_execution.correction_count==1
    changed_op=replace(correction,replacement=replace(replacement,price="8"))
    changed=replace(q,order_bundle=replace(q.order_bundle,
        recorded_reports=(first,replace(last,price_ticks=800,operation=changed_op))))
    future=Observer()
    other=endpoint(mode="strategy").simulate(financial_request=changed,strategy=future)
    assert [v for v in observer.views if v[0]<=30]==[v for v in future.views if v[0]<=30]
    assert balances(other.native)[(0,0)][0]==98400


def test_copy_pickle_inputs_and_returned_history_have_no_mutable_aliases():
    q=FinancialExecutionRequestV1(financial=request())
    base=endpoint().simulate(financial_request=q)
    for copied in (deepcopy(q),pickle.loads(pickle.dumps(q))):
        copied.validate_components()
        out=endpoint().simulate(financial_request=copied)
        assert balances(out.native)==balances(base.native)
        np.testing.assert_array_equal(out.observation_history.buffers["nav"],base.observation_history.buffers["nav"])
        for snapshot in (deepcopy(out.observation_history),pickle.loads(pickle.dumps(out.observation_history))):
            with pytest.raises(ValueError): snapshot.buffers["nav"].setflags(write=True)


def test_financial_feedback_rejects_legacy_rewind_and_closed_owner():
    import _quantbt_native as native
    owner=native.NativeFeedbackSessionCore.from_financial_request(
        FinancialExecutionRequestV1(financial=request(decisions=(2,))))
    try:
        for method in (owner.reset,lambda:owner.checkpoint("test",b"state")):
            with pytest.raises((ValueError,RuntimeError)): method()
        while owner.advance_orders() is not None: owner.submit_orders(())
        assert balances(owner.financial_result())[(0,1)][0]==300
    finally: owner.close()
    with pytest.raises((ValueError,RuntimeError)): owner.advance_orders()


@pytest.mark.parametrize("defect",["field","schema","native_api","capability","mutable","missing_cap"])
def test_native_envelope_ingress_rejects_before_any_account_mutation(defect):
    import _quantbt_native as native
    value=FinancialExecutionRequestV1(financial=request())
    if defect=="field":
        value={"schema_version":1,"handshake":value.handshake,"financial":value.financial,"unknown":1}
    elif defect=="schema": object.__setattr__(value,"schema_version",True)
    elif defect=="native_api": object.__setattr__(value.handshake,"native_api","99")
    elif defect=="capability":
        object.__setattr__(value.handshake,"required_capabilities",("unsupported_reader",))
    elif defect=="missing_cap": object.__setattr__(value,"handshake",BoundaryHandshakeV1())
    else: object.__setattr__(value.financial,"operations",[])
    for execute in (native.run_financial_account_v1,native.NativeFeedbackSessionCore.from_financial_request):
        with pytest.raises((ValueError,TypeError,ContractError)) as raised: execute(value)
        assert not hasattr(raised.value,"quantbt_financial_partial")
    assert balances(endpoint().simulate(financial_request=request()).native)[(0,1)][0]==300


def test_missing_actual_native_capability_fails_before_native_execution(monkeypatch):
    import _quantbt_native as native
    value=FinancialExecutionRequestV1(financial=request())
    descriptor=native.q121_boundary_descriptor()
    descriptor["required_capabilities"]=tuple(c for c in descriptor["required_capabilities"]
                                             if c!="order_recorded_reports_v1")
    monkeypatch.setattr(native,"q121_boundary_descriptor",lambda:descriptor)
    def forbidden(*_): raise AssertionError("must reject before execution")
    monkeypatch.setattr(native,"run_financial_account_v1",forbidden)
    with pytest.raises(ContractError,match="MISSING_NATIVE_CAPABILITY"):
        endpoint().simulate(financial_request=value)


def test_callback_cannot_replace_mapping_to_relabel_executed_result():
    component=request(decisions=(0,))
    envelope=FinancialExecutionRequestV1(financial=component)
    mapping={"schema_version":1,"handshake":envelope.handshake,"financial":component}
    class MutateMapping:
        def on_order_event(self,context):
            mapping["financial"]=replace(component,as_of=999,observation_plan=None)
    result=endpoint(mode="strategy").simulate(financial_request=mapping,strategy=MutateMapping())
    assert mapping["financial"].as_of==999
    assert result.metadata["valuation_asof_ns"]==50
    assert result.observation_history is not None
    assert balances(result.native)[(0,1)][0]==300


@pytest.mark.parametrize("action",["place","amend"])
def test_recorded_callback_rejects_quote_budget_before_reserving_or_mutating_orders(action):
    import _quantbt_native as native
    q=request(commands=(),decisions=(0,))
    owner=native.NativeFeedbackSessionCore.from_financial_request(FinancialExecutionRequestV1(financial=q))
    try:
        assert owner.advance_orders() is not None
        command=(replace(place(),demand_unit="quote_notional",demand_count=3000) if action=="place" else
                 OrderExecutionCommand(command_id=20,action="amend",order_id=10,
                    revision_id=2,demand_unit="quote_notional",demand_count=3000))
        with pytest.raises(ValueError,match="lots-based callback"):
            owner.submit_orders((command,))
        partial=owner.financial_result()
        assert balances(partial)=={(0,0):(100000,0,0,0,0,0,0)}
        assert partial.order_execution.order_ids.size==0
        assert partial.order_execution.original_fill_count==0
        with pytest.raises(RuntimeError): owner.advance_orders()
    finally: owner.close()
