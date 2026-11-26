"""Pure contract/oracle controls; actual public accounts have a separate admission."""
from dataclasses import replace
from types import SimpleNamespace as NS

import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
from quantbt.core.fill_group_policy import ActualFillGroupV1,validate_actual_fill_batch
from quantbt.core.order_group_policy import validate_fill_group_commands
from quantbt.core.orders import order_intents_to_lifecycle_commands,OrderAction
from quantbt.core.schema import OrderSide,OrderType
from quantbt.core.structured_orders import DcaGridSpec,build_dca_grid_order_plan


def inputs(side=OrderSide.BUY,**kwargs):
    idx=pd.date_range('2026-01-01',periods=4,freq='15min',tz='UTC').as_unit('ns')
    values=dict(symbol='A',entry_timestamp=idx[1],side=side,base_qty=1.,entry_price=100.,
        safety_order_count=1,safety_qty=1.,take_profit_pct=.03,stop_loss_pct=.05,
        cycle_policy='actual_fill_vwap_v1')
    values.update(kwargs)
    spec=DcaGridSpec(**values)
    commands=order_intents_to_lifecycle_commands(build_dca_grid_order_plan(spec,pd.Series(100.,index=idx)).orders)
    return idx,spec,commands


@pytest.mark.parametrize('side',[OrderSide.BUY,OrderSide.SELL])
def test_complete_typed_batch_and_fingerprint(side):
    from quantbt.core.order_compiler import compile_order_commands
    idx,spec,commands=inputs(side)
    validate_actual_fill_batch(commands)
    assert all(c.actual_fill_group==ActualFillGroupV1(.03,.05) for c in commands)
    assert all(c.close_group_on_flat_fill for c in commands if c.reduce_only)
    previous=[replace(c,actual_fill_group=None) for c in commands]
    assert compile_order_commands(idx,commands,{'A':0}).tape_fingerprint!=compile_order_commands(idx,previous,{'A':0}).tape_fingerprint


@pytest.mark.parametrize('pct',[True,float('nan'),float('inf'),0.,-1.,1.,2.])
def test_bad_percentages_refuse(pct):
    with pytest.raises(ValueError,match='percentages'):
        ActualFillGroupV1(pct,None)


@pytest.mark.parametrize('change',[dict(take_profit_price=105.),dict(stop_loss_price=95.),
    dict(entry_price=None),dict(base_qty=None,base_notional=100.),dict(reduce_only_exits=False)])
def test_unsupported_spec_refuses(change):
    with pytest.raises(ValueError):inputs(**change)


@pytest.mark.parametrize('backend',['rust','auto','replay_certified'])
def test_backend_requires_qualified_policy_transport_before_account(monkeypatch,backend):
    idx,spec,_=inputs()
    clock=ChronologicalOHLCV1(tuple(int(v)-900_000_000_000 for v in idx.asi8),'OHLC')
    if backend=='rust':monkeypatch.setattr('quantbt.backends._native_event_rust._require_r1_extension',lambda:object())
    with pytest.raises(NotImplementedError if backend=='rust' else ValueError,match='transport' if backend=='rust' else 'Python V4'):
        QuantBTEndpoint.native_event_dca_grid(spec,execution_contract=clock,native_backend=backend)


def test_incomplete_or_inconsistent_batch_refuses():
    _,_,commands=inputs()
    for rows in (commands[:-1],commands[1:],
                 (commands[0],replace(commands[1],actual_fill_group=ActualFillGroupV1(.04,.05)),*commands[2:])):
        with pytest.raises(ValueError,match='actual_fill_group'):
            validate_actual_fill_batch(rows)


def test_transport_can_schedule_one_prevalidated_command():
    idx,_,commands=inputs()
    clock=ChronologicalOHLCV1(tuple(int(v)-900_000_000_000 for v in idx.asi8),'OHLC')
    validate_fill_group_commands(commands,clock,'python')
    validate_fill_group_commands(commands[:1],clock,'python',complete_batch=False)
    with pytest.raises(ValueError,match='OCO protection'):
        validate_fill_group_commands(commands[:1],clock,'python')


def test_foreign_oco_cannot_cancel_protection():
    _,_,commands=inputs()
    foreign=replace(commands[-1],symbol='B',group_id='other',actual_fill_group=None)
    with pytest.raises(ValueError,match='OCO identity'):
        validate_actual_fill_batch((*commands,foreign))


def test_missing_policy_and_zero_safety_are_explicit():
    _,spec,commands=inputs(safety_order_count=0)
    validate_actual_fill_batch(commands)
    from quantbt.core.ohlcv_sequence_notice import structured_dca_protection_assumptions
    assert structured_dca_protection_assumptions(spec)['take_profit_basis']=='actual_entry_fill_vwap'
    with pytest.raises(ValueError,match='percentage protection'):
        ActualFillGroupV1()
    with pytest.raises(ValueError,match='retain OrderCommand'):
        commands[0].to_intent()


def test_public_metadata_supports_canonical_outcome_provenance():
    from quantbt.core.event_outcome_source import _provenance
    _,_,commands=inputs()
    for command in commands:
        assert isinstance(command.actual_fill_group,ActualFillGroupV1)
        assert command.metadata['actual_fill_group']==command.actual_fill_group.to_metadata()
        assert _provenance(command.metadata)[0]=='dict'
    with pytest.raises(ValueError,match='metadata contract'):
        ActualFillGroupV1.from_metadata({**ActualFillGroupV1(.03,.05).to_metadata(),'inventory':'pretend_segregated'})


def test_numpy_percentages_normalize_to_native_float_provenance():
    import numpy as np
    from quantbt.core.event_outcome_source import _provenance
    policy=ActualFillGroupV1(np.float64(.03),np.float32(.05))
    assert type(policy.take_profit_pct) is float and type(policy.stop_loss_pct) is float
    assert _provenance(policy.to_metadata())[0]=='dict'


@pytest.mark.parametrize('value',['0.03',object()])
def test_non_real_percentage_refuses_early(value):
    with pytest.raises(ValueError,match='percentages'):
        ActualFillGroupV1(value,.05)


@pytest.mark.parametrize('side,first,second,tp,sl',[
    (OrderSide.BUY,102.,98.,103.,95.),(OrderSide.SELL,98.,102.,97.,105.)])
def test_reprice_uses_actual_fills_instead_of_planned_prices(side,first,second,tp,sl):
    from quantbt.backends.actual_fill_group import admits_place,after_fill
    _,_,commands=inputs(side)
    pending=[NS(command=c,status=0,working_qty=2.,working_price=1.,working_trigger=1.) for c in commands[2:]]
    events=[]
    owner=NS(actual_fill_groups={},current_pos=[0.],symbol_to_col={'A':0},pending=[],
        _is_pending=lambda s:s.status==0,_event=lambda *args:events.append(args))
    assert admits_place(owner,commands[0],commit=True)
    owner.pending=pending
    after_fill(owner,1,NS(command=commands[0],executed_qty=1.,executed_price=first))
    after_fill(owner,1,NS(command=commands[1],executed_qty=1.,executed_price=second))
    assert owner.actual_fill_groups['A'].basis==100.
    assert pending[0].working_price==tp and pending[1].working_trigger==sl
    assert [s.working_qty for s in pending]==[2.,2.]
    assert len(events)==4


@pytest.mark.parametrize('action',[OrderAction.CANCEL,OrderAction.AMEND,OrderAction.REPLACE,OrderAction.CANCEL_ALL])
def test_foreign_lifecycle_edits_are_blocked_before_mutation(action):
    from quantbt.backends.actual_fill_group import admits_place,blocks_mutation
    from quantbt.core.orders import OrderCommand
    _,_,commands=inputs()
    pending=NS(command=commands[1],status=0)
    owner=NS(actual_fill_groups={},current_pos=[0.],symbol_to_col={'A':0},pending=[],
        _is_pending=lambda s:s.status==0)
    admits_place(owner,commands[0],commit=True);owner.pending=[pending]
    owner._lookup_pending=lambda _:pending
    cmd=(replace(commands[0],action=action,target_order_id=commands[1].order_id,actual_fill_group=None)
        if action is OrderAction.REPLACE else OrderCommand(timestamp=commands[0].timestamp,action=action,
            target_order_id=commands[1].order_id if action is not OrderAction.CANCEL_ALL else None))
    assert blocks_mutation(owner,cmd)


def test_native_compiler_refuses_policy_even_on_unflagged_base():
    from quantbt.backends._native_event_rust import compile_rust_full_reactive_batch
    idx,_,commands=inputs()
    with pytest.raises(ValueError,match='Python V4'):
        compile_rust_full_reactive_batch(commands[:1],symbols=['A'],intern_id=lambda _:0,idx=idx)
