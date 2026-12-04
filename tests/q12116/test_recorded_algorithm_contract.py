"""Pure V2 transport/authority witnesses; no real native import or account."""
import ast
from copy import deepcopy
from dataclasses import asdict, fields, replace
import pickle
import sys
from types import ModuleType

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.contracts.compatibility import BoundaryHandshakeV1
from quantbt.core.financial_replay import (
    RECORDED_CUMULATIVE_CONFIRMATION_CAPABILITY, RECORDED_CUMULATIVE_WORKING_CORRECTION_CAPABILITY,
    RECORDED_FILLED_TERMINAL_CAPABILITY, RECORDED_REVISION_FRONTIER_CAPABILITY, FinancialOperation,
    native_financial_module,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_algorithms import ExecutionAlgorithmBundle
from quantbt.core.order_execution import OrderExecutionBundle, OrderExecutionScheduledCommand
from quantbt.core.order_recorded import OrderExecutionRecordedReport
from quantbt.core.order_recorded_algorithms import (
    CAPABILITY, RecordedAlgorithmOrderBundleV2, required_capabilities,
)
from tests.q12116 import test_fill_anchored_bracket_contract as fixture


def report(**changes):
    values=dict(event_id=1,source_id=1,source_sequence=0,economic_at=20,available_at=21,received_at=22,
        order_id=100,report_id=17,order_revision_id=0,mode="incremental",quantity_lots=3,
        fill_id=11,price_ticks=100,operation=FinancialOperation(operation_id=30,source_event_id=1,
            kind="position_fill",payload=(0,0,3),price="100",economic_at=20,available_at=21))
    return OrderExecutionRecordedReport(**(values|changes))


def bundle(**changes):
    original=fixture.orders()
    values={item.name:getattr(original,item.name) for item in fields(original) if item.init}
    return RecordedAlgorithmOrderBundleV2(**(values|dict(recorded_reports=(report(),))|changes))


@pytest.mark.parametrize("locus",["native","client"])
@pytest.mark.parametrize("mode",["incremental","cumulative"])
def test_explicit_v2_roundtrip_and_capabilities(locus,mode):
    task=fixture.task(locus=locus)
    row=report() if mode=="incremental" else report(mode=mode,fill_id=None,price_ticks=None,cumulative_sequence=7)
    q=bundle(algorithm_bundle=ExecutionAlgorithmBundle(tasks=(task,)),recorded_reports=(row,),
        profile=replace(fixture.orders().profile,report_mode=mode))
    assert q.schema_version==2 and q.execution_source=="execution_facts_v1"
    for copied in (q,deepcopy(q),pickle.loads(pickle.dumps(q))):
        envelope=FinancialExecutionRequestV1(financial=fixture.request(copied))
        envelope.validate_components()
        assert {CAPABILITY,"order_recorded_reports_v1","order_algorithms_v1","order_contingent_bracket_v1"}<=set(envelope.handshake.required_capabilities)


def test_schema1_serialized_field_roster_unchanged():
    base=fixture.orders()
    assert "execution_source" not in {item.name for item in fields(OrderExecutionBundle)}
    assert base.schema_version==1 and not hasattr(base,"execution_source")
    for copied in (deepcopy(base),pickle.loads(pickle.dumps(base))):
        assert asdict(copied)==asdict(base)
        assert CAPABILITY not in FinancialExecutionRequestV1(financial=fixture.request(copied)).handshake.required_capabilities


def test_schema1_still_rejects_recorded_algorithm_mix():
    with pytest.raises(ValueError,match="synthetic execution inputs"):
        fixture.orders(recorded_reports=(report(),))


@pytest.mark.parametrize("changes",[{"recorded_reports":()},{"algorithm_bundle":None}])
def test_v2_requires_both_real_facts_and_tasks(changes):
    with pytest.raises(ValueError,match="reports and nonempty"):bundle(**changes)


def test_legacy_fixed_bracket_not_implicitly_promoted_to_recorded_profile():
    algorithms=ExecutionAlgorithmBundle(tasks=(fixture.task(fixture.legacy_policy()),))
    with pytest.raises(ValueError,match="only ActualFillBracket"):bundle(algorithm_bundle=algorithms)


@pytest.mark.parametrize("tif",["ioc","fok"])
def test_immediate_entry_tif_not_reinterpreted(tif):
    task=fixture.task(entry=fixture.template(tif=tif))
    with pytest.raises(ValueError,match="GTC/GTD"):bundle(algorithm_bundle=ExecutionAlgorithmBundle(tasks=(task,)))


def test_post_only_without_liquidity_witness_not_reinterpreted():
    task=fixture.task(entry=fixture.template(post_only=True))
    with pytest.raises(ValueError,match="without post-only"):bundle(algorithm_bundle=ExecutionAlgorithmBundle(tasks=(task,)))


def test_scheduled_immediate_place_is_also_rejected():
    command=fixture.template(order_id=500,command_id=600,tif="ioc")
    scheduled=OrderExecutionScheduledCommand(command=command,event_id=2,source_id=2,source_sequence=0,
        economic_at=2,available_at=2,received_at=2)
    with pytest.raises(ValueError,match="GTC/GTD"):bundle(scheduled_commands=(scheduled,))


@pytest.mark.parametrize("amount",[-1,1])
def test_spot_base_fee_does_not_overprotect_gross_fill_lots(amount):
    row=report();operation=replace(row.operation,kind="spot_fill",payload=(0,0,1,3),fees=((0,amount,3),))
    with pytest.raises(ValueError,match="nonzero spot base fees"):
        bundle(instruments=(fixture.binding(kind="spot"),),recorded_reports=(replace(row,operation=operation),))


@pytest.mark.parametrize("currency,count",[(0,0),(1,1),(1,-1)])
def test_zero_base_or_quote_fees_preserve_actual_fact(currency,count):
    row=report();operation=replace(row.operation,kind="spot_fill",payload=(0,0,1,3),fees=((currency,count,3),))
    q=bundle(instruments=(fixture.binding(kind="spot"),),recorded_reports=(replace(row,operation=operation),))
    assert q.recorded_reports[0].operation is operation


@pytest.mark.parametrize("order_id",[100,101])
def test_entry_and_exit_corrections_rejected_before_account(order_id):
    original=report();correction=FinancialOperation(operation_id=31,source_event_id=1,kind="correction",
        payload=(30,),price="0",economic_at=20,available_at=40,replacement=replace(original.operation,price="99"))
    changed=replace(original,order_id=order_id,report_revision=1,previous_report_id=17,
        operation=correction,available_at=40,received_at=41)
    with pytest.raises(ValueError,match="report corrections"):bundle(recorded_reports=(changed,))


@pytest.mark.parametrize("kind",["spot_fill","position_fill","correction"])
def test_competing_top_level_fill_authority_rejected(kind):
    op=replace(report().operation,kind=kind)
    with pytest.raises(ValueError,match="sole fill authority"):
        FinancialExecutionRequestV1(financial=fixture.request(bundle(),operations=(op,)))


def test_recorded_quantity_notice_is_not_replaced_with_a_synthetic_fill():
    q=bundle(recorded_reports=(report(operation=None),))
    FinancialExecutionRequestV1(financial=fixture.request(q)).validate_components()
    assert q.recorded_reports[0].operation is None
    # Only native knows whether the notice changes committed quantity; it must
    # reject a changing notice without a fact, not receive an invented operation.


@pytest.mark.parametrize("field,value",[("schema_version",1),("execution_source","synthetic"),("recorded_reports",[])])
def test_mutated_v2_state_cannot_pass_transport(field,value):
    q=bundle();object.__setattr__(q,field,value)
    with pytest.raises((ContractError,ValueError,TypeError)):
        FinancialExecutionRequestV1(financial=fixture.request(q)).validate_components()


def test_unknown_v2_subclass_does_not_gain_capability():
    class Other(RecordedAlgorithmOrderBundleV2):pass
    q=bundle();values={f.name:getattr(q,f.name) for f in fields(q) if f.init}
    with pytest.raises((ContractError,ValueError)):
        FinancialExecutionRequestV1(financial=fixture.request(Other(**values)))


def test_fabricated_subclass_cannot_bypass_constructor_or_request_preflight():
    class Other(RecordedAlgorithmOrderBundleV2):pass
    original=bundle();changed=object.__new__(Other)
    for item in fields(original):object.__setattr__(changed,item.name,getattr(original,item.name))
    with pytest.raises(TypeError,match="exact bundle class"):
        required_capabilities(fixture.request(changed))


@pytest.mark.parametrize("transport",["component","envelope","mapping"])
def test_old_native_descriptor_rejected_before_finance(transport,monkeypatch):
    component=fixture.request(bundle());envelope=FinancialExecutionRequestV1(financial=component)
    caps=tuple(c for c in envelope.handshake.required_capabilities if c!=CAPABILITY)
    native=ModuleType("_quantbt_native")
    native.q121_boundary_descriptor=lambda:asdict(BoundaryHandshakeV1(required_capabilities=caps))
    monkeypatch.setitem(sys.modules,"_quantbt_native",native)
    value=(component if transport=="component" else envelope if transport=="envelope" else
        dict(schema_version=1,financial=component,handshake=asdict(envelope.handshake)))
    with pytest.raises(ContractError,match="MISSING_NATIVE_CAPABILITY"):native_financial_module(value)


def test_base_order_abi_stays_one_for_capability_gated_v2(monkeypatch):
    envelope = FinancialExecutionRequestV1(financial=fixture.request(bundle()))
    descriptor = asdict(envelope.handshake)
    descriptor['required_capabilities'] += (
        'order_recorded_limit_and_reduce_integrity_v1', 'order_revised_reduce_integrity_v1',
    )
    native = ModuleType('_quantbt_native')
    native.q121_boundary_descriptor = lambda: descriptor
    native.ORDER_EXECUTION_SCHEMA_VERSION = 1
    native.ORDER_RECORDED_REPORT_SCHEMA_VERSION = 1
    native.ORDER_ALGORITHMS_SCHEMA_VERSION = 1
    native.run_financial_account_v1 = lambda _: pytest.fail('source test must not execute')
    monkeypatch.setitem(sys.modules, '_quantbt_native', native)
    with pytest.raises(ContractError, match=RECORDED_REVISION_FRONTIER_CAPABILITY):
        native_financial_module(envelope)
    descriptor['required_capabilities'] += (RECORDED_REVISION_FRONTIER_CAPABILITY,)
    with pytest.raises(ContractError, match=RECORDED_FILLED_TERMINAL_CAPABILITY):
        native_financial_module(envelope)
    descriptor['required_capabilities'] += (RECORDED_FILLED_TERMINAL_CAPABILITY,)
    with pytest.raises(ContractError, match=RECORDED_CUMULATIVE_CONFIRMATION_CAPABILITY):
        native_financial_module(envelope)
    descriptor['required_capabilities'] += (RECORDED_CUMULATIVE_CONFIRMATION_CAPABILITY,)
    with pytest.raises(ContractError, match=RECORDED_CUMULATIVE_WORKING_CORRECTION_CAPABILITY):
        native_financial_module(envelope)
    descriptor['required_capabilities'] += (RECORDED_CUMULATIVE_WORKING_CORRECTION_CAPABILITY,)
    assert native_financial_module(envelope) is native


def test_required_capability_only_for_explicit_variant():
    assert required_capabilities(fixture.request(bundle()))==(CAPABILITY,)
    assert required_capabilities(fixture.request())==()


@pytest.mark.parametrize("field,value",[
    ("opportunities",(object(),)),("liquidity_bundle",object()),
    ("package_bundle",object()),("business_response_plan",object()),
    ("fee_profiles",(object(),)),("definition_events",(object(),))])
def test_competing_component_presence_rejected_before_decoding(field,value):
    q=bundle();object.__setattr__(q,field,value)
    with pytest.raises(ValueError,match="synthetic execution inputs|fee-volume/definition"):
        required_capabilities(fixture.request(q))


def test_product_managed_positions_require_a_separate_policy():
    q=fixture.request(bundle(),product_bundle=object())
    with pytest.raises(ValueError,match="product-managed position lifecycle"):required_capabilities(q)


def test_declared_spot_base_fee_exclusion_is_not_silently_account_scoped():
    row=report();fact=replace(row.operation,fees=((0,1,3),))
    # The task is position-bound; the additional declared spot binding still
    # makes its base-fee exclusion explicit for this first V2 contract.
    q=fixture.binding(kind="spot",symbol=1)
    with pytest.raises(ValueError,match="nonzero spot base fees"):
        bundle(instruments=(fixture.binding(),q),recorded_reports=(replace(row,operation=fact),))
