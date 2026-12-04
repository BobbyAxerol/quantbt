"""Typed readiness reaches the actual existing callback scheduler."""
from dataclasses import replace

import pandas as pd
import pytest

from quantbt.optimization.meta_selection.common import MetaRecordError
from quantbt.strategies.wfo_activation import WfoCallbackActivationPlanV1
from quantbt.wfo_execution import WfoExecutionWindow,_FoldCallbacks,stitch_execution_windows
from tests.q12116.activation_handoff_fixtures import activation_window,callback_context,exercise_schedule,handoffs

def test_actual_ready_dispatch_keeps_incumbent_without_preinstantiating_pending():
    window,scheduler,tape,created,commands=exercise_schedule()
    assert [r['params']['qty'] for r in tape]==[1,1,3,3,3]
    assert [r['local_bar'] for r in tape]==[0,1,0,1,2]
    assert created==[{'qty':1},{'qty':3}]
    assert [c.qty for c in commands]==[1.,3.]
    trace=scheduler.activation_trace
    assert [r['activated_at'] for r in trace]==[window.index[0].isoformat(),window.index[2].isoformat()]
    assert trace[1]['fit_completed_at']=='2026-01-02T01:15:00+00:00'
    assert trace[1]['ready_at']=='2026-01-02T01:30:00+00:00'
    assert all(not r['account_state_imported'] for r in trace)

def test_unseen_pending_parameter_mutation_cannot_change_incumbent_prefix():
    a=exercise_schedule();b=exercise_schedule(pending_qty=7)
    assert a[2][:2]==b[2][:2] and a[2][2:]!=b[2][2:]
    assert a[4][0]==b[4][0] and a[4][1].qty!=b[4][1].qty

def test_delayed_fit_and_seal_delay_activation_not_account_start():
    window,scheduler,tape,created,commands=exercise_schedule(ready='2026-01-02T03:30:00Z',effective='2026-01-02T04:00:00Z')
    assert [r['params']['qty'] for r in tape]==[1,1,1,1,3]
    assert [r['local_bar'] for r in tape]==[0,1,2,3,0]
    assert commands[1].timestamp==window.index[-1]
    assert scheduler.activation_trace[1]['activated_at']==window.index[-1].isoformat()

def test_initial_pending_is_rejected_before_any_factory():
    initial,pending=handoffs();calls=[]
    plan=WfoCallbackActivationPlanV1(pending,(),lambda p:calls.append(p))
    with pytest.raises(MetaRecordError,match='initial incumbent is not eligible'):
        WfoExecutionWindow('event_driven',pd.date_range('2026-01-02',periods=5,freq='h',tz='UTC'),callback_activation=plan)
    assert not calls

def test_proposal_is_not_an_implicit_activation():
    initial,pending=handoffs()
    proposal=replace(pending,decision=replace(pending.decision,mode='proposal',actual_evaluation_id=None))
    with pytest.raises(MetaRecordError,match='unapplied proposal'):
        WfoCallbackActivationPlanV1(initial,(proposal,),lambda p:None)

def test_readiness_guard_does_not_turn_backtest_action_provenance_into_live_clock():
    initial,pending=handoffs()
    with pytest.raises(MetaRecordError,match='LINEAGE_OR_CLOCK'):
        replace(pending,effective_at=pending.decision.ready_at-pd.Timedelta(nanoseconds=1))
    early=replace(pending,effective_at=pending.decision.ready_at)
    assert early.effective_at<early.task.first_forward_action_at
    plan=WfoCallbackActivationPlanV1(initial,(early,),lambda p:None)
    index=pd.date_range('2026-01-02',periods=5,freq='h',tz='UTC')
    parts,_=plan.bind(index,WfoExecutionWindow)
    assert parts[1].index[0]==index[2]
    window,scheduler,tape,created,_=exercise_schedule(effective=early.effective_at.isoformat())
    assert [row['params']['qty'] for row in tape]==[1,1,3,3,3]
    assert created==[{'qty':1},{'qty':3}]
    assert scheduler.activation_trace[1]['effective_at']==early.effective_at.isoformat()
    assert scheduler.activation_trace[1]['activated_at']==window.index[2].isoformat()

def test_handoff_family_or_information_reordering_is_rejected():
    initial,pending=handoffs()
    with pytest.raises(MetaRecordError,match='chronological handoffs'):
        WfoCallbackActivationPlanV1(pending,(initial,),lambda p:None)
    # DecisionHandoff catches incompatible history/model lineage before schedule admission.
    with pytest.raises(MetaRecordError):
        replace(pending,task=replace(pending.task,family=replace(pending.task.family,strategy_id='other-strategy')))

@pytest.mark.parametrize('defect',('family','cutoff'))
def test_independently_valid_handoffs_cannot_change_family_or_regress_cutoff(defect):
    initial,_=handoffs()
    task=initial.task;snapshot=initial.snapshot
    if defect=='family':
        task=replace(task,family=replace(task.family,strategy_id='other-independent-family'))
        snapshot=replace(snapshot,family_id=task.family.family_id,revisions=())
    else:
        cutoff=task.data_cutoff-pd.Timedelta(hours=1)
        task=replace(task,data_cutoff=cutoff);snapshot=replace(snapshot,information_as_of=cutoff)
    decision=replace(initial.decision,task_id=task.task_id,information_as_of=task.data_cutoff)
    valid_later=replace(initial,task=task,decision=decision,snapshot=snapshot,
        effective_at=initial.effective_at+pd.Timedelta(hours=2))
    with pytest.raises(MetaRecordError,match='same-family chronological'):
        WfoCallbackActivationPlanV1(initial,(valid_later,),lambda p:None)

def test_off_grid_activation_uses_next_actual_callback_not_previous_bar():
    window,scheduler,tape,created,_=exercise_schedule(effective='2026-01-02T01:45:00Z')
    assert [r['params']['qty'] for r in tape]==[1,1,3,3,3]
    assert created==[{'qty':1},{'qty':3}]
    assert scheduler.activation_trace[1]['effective_at']=='2026-01-02T01:45:00+00:00'
    assert scheduler.activation_trace[1]['activated_at']==window.index[2].isoformat()

def test_decision_ready_after_horizon_never_constructs_pending_actor():
    _,scheduler,tape,created,commands=exercise_schedule(ready='2026-01-02T05:30:00Z',effective='2026-01-02T06:00:00Z')
    assert [r['params']['qty'] for r in tape]==[1]*5
    assert created==[{'qty':1}] and len(commands)==len(scheduler.activation_trace)==1

@pytest.mark.parametrize('slots',(False,True))
def test_activation_rejects_reused_actor_without_changing_default_contract(slots):
    initial,pending=handoffs()
    class Actor:
        def on_bar_close(self,c):return ()
    class Slotted:
        __slots__=()
        def on_bar_close(self,c):return ()
    actor=Slotted() if slots else Actor()
    owner=WfoCallbackActivationPlanV1.actor_owner();owner.claim(actor)
    with pytest.raises(ValueError,match='reused a policy actor'):owner.claim(actor)
    # A newly constructed, non-weak-referenceable actor remains supported.
    owner.claim(Slotted() if slots else Actor())
    plan=WfoCallbackActivationPlanV1(initial,(pending,),lambda params:actor)
    index=pd.date_range('2026-01-02',periods=5,freq='h',tz='UTC')
    scheduler=_FoldCallbacks(WfoExecutionWindow('event_driven',index,callback_activation=plan))
    scheduler.on_bar_close(callback_context(0,index[0]))
    with pytest.raises(ValueError,match='reused a policy actor'):
        scheduler.on_bar_close(callback_context(2,index[2]))
    assert len(scheduler.activation_trace)==1 and scheduler.child is actor

def test_incompatible_window_shapes_reject_before_callback_construction():
    window,_,_=activation_window();plan=window.callback_activation
    with pytest.raises(ValueError,match='without parts/factory'):
        replace(window,strategy_factory=lambda:None)
    with pytest.raises(ValueError,match='without parts/factory'):
        replace(window,route='intrabar')
    with pytest.raises(ValueError,match='one full final window'):
        stitch_execution_windows((window,),window.index)
    with pytest.raises(TypeError,match='explicit effective_at'):
        WfoCallbackActivationPlanV1(replace(plan.initial,effective_at=None),(),plan.strategy_factory)
