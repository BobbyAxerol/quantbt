"""Synthetic clock qualifications; one cached tiny fit, not an alpha study."""
from dataclasses import replace
from functools import lru_cache
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quantbt.core.reactive import NativeStrategyContext
from quantbt.optimization.meta_selection.descriptors import DescriptorSchema
from quantbt.optimization.meta_selection.handoff import DecisionHandoff
from quantbt.optimization.meta_selection.history import MetaHistory
from quantbt.optimization.meta_selection.model import RidgeLearner, RidgeSettings
from quantbt.optimization.meta_selection.numerics import NumericRuntime
from quantbt.optimization.meta_selection.records import CandidateRoleRef
from quantbt.optimization.meta_selection.selection import MetaSelectionDecision
from quantbt.strategies.wfo_activation import WfoCallbackActivationPlanV1
from quantbt.wfo_execution import WfoExecutionWindow, _FoldCallbacks
from tests.meta_selection.test_qms03_history import make_task, revision_for

FIXTURE=Path(__file__).parent/'fixtures/activation_eligibility.json'
FIT_CALLS=[]

def _task(year):
    schema=DescriptorSchema({'qty':(1,8,1)})
    base,_=make_task(n=8,year=year)
    family=replace(base.family,strategy_id='constant-qty-clock-control-v1',
        parameter_schema_id=schema.space.identity,descriptor_schema_id=schema.schema_id,
        window_policy_id='explicit-synthetic-clock-control-v1')
    candidates=tuple(replace(c,requested_params={'qty':i+1},effective_params={'qty':i+1})
        for i,c in enumerate(base.candidates))
    return replace(base,family=family,candidates=candidates),schema

@lru_cache(maxsize=1)
def _revisions():
    pairs=tuple(_task(year) for year in (2020,2021,2022))
    return tuple(revision_for(t,s) for t,s in pairs)

def _snapshot(task,cutoff):
    history=MetaHistory()
    for revision in _revisions():history.append(revision)
    return history.snapshot(family_id=task.family.family_id,authorized_corpora=(task.corpus_id,),
        outcome_origins=(task.outcome_origin,),research_exposures=(task.research_exposure,),
        information_as_of=cutoff)

@lru_cache(maxsize=4)
def _fitted(cutoff,completed):
    task,schema=_task(2025);snapshot=_snapshot(task,pd.Timestamp(cutoff))
    FIT_CALLS.append(dict(information_as_of=cutoff,fit_completed_at=completed))
    outcome=RidgeLearner(settings=RidgeSettings(min_matured_origins=3),
        runtime=NumericRuntime(native_policy='reference')).fit(schema,snapshot,
            fit_completed_at=pd.Timestamp(completed))
    assert outcome.model is not None and outcome.origin_count==3
    return outcome.model,snapshot

def handoffs(*,pending_qty=3,ready='2026-01-02T01:30:00Z',effective='2026-01-02T02:00:00Z'):
    spec=json.loads(FIXTURE.read_text());result=[]
    for label,qty in (('incumbent',1),('pending',pending_qty)):
        clocks=dict(spec['policies'][label])
        if label=='pending':
            clocks.update(decision_sealed_at=ready,ready_at=ready,
                fit_ready_at=(pd.Timestamp(ready)-pd.Timedelta(minutes=15)).isoformat(),activation_at=effective)
        task,_=_task(2025);selected=pd.Timestamp(clocks['selected_at']);cutoff=pd.Timestamp(clocks['selection_cutoff'])
        candidates=tuple(replace(c,resolved_at=selected) for c in task.candidates)
        anchor=candidates[qty-1]
        task=replace(task,candidates=candidates,anchor_candidate_evaluation_id=anchor.evaluation_id,
            roles=(CandidateRoleRef('native_anchor','mode4',anchor.evaluation_id),),data_cutoff=cutoff,
            forward_start=pd.Timestamp(spec['account_start']),forward_end=max(pd.Timestamp(spec['bar_close_times'][-1]),pd.Timestamp(clocks['activation_at'])),
            search_completed_at=selected,anchor_selected_at=selected,decision_sealed_at=pd.Timestamp(clocks['decision_sealed_at']),
            first_forward_action_at=pd.Timestamp(clocks['activation_at']))
        model=None;snapshot=_snapshot(task,cutoff)
        if label=='pending':model,snapshot=_fitted(cutoff.isoformat(),clocks['fit_ready_at'])
        decision=MetaSelectionDecision(task_id=task.task_id,anchor_evaluation_id=anchor.evaluation_id,
            proposed_evaluation_id=anchor.evaluation_id,actual_evaluation_id=anchor.evaluation_id,
            proposed_params=dict(anchor.effective_params),raw_best_evaluation_id=anchor.evaluation_id,
            model_id=None if model is None else model.model_id,
            training_snapshot_id=None if model is None else snapshot.snapshot_id,information_as_of=cutoff,
            fit_completed_at=None if model is None else model.fit_completed_at,
            decision_sealed_at=task.decision_sealed_at,ready_at=pd.Timestamp(clocks['ready_at']),
            clock_mode='historical_replay',mode='active',status='META_NATIVE_ANCHOR',predictions=(),
            tie_set=(),ranked_ids=(),guard={},numeric={'scope':'fixed-choice-clock-qualification-not-model-ranking'})
        result.append(DecisionHandoff(task,decision,model,snapshot,{'scope':'synthetic-clock-control'},
            pd.Timestamp(clocks['activation_at'])))
    return tuple(result)

class ParameterActor:
    def __init__(self,params,tape):self.params,self.tape=dict(params),tape
    def on_bar_close(self,context):
        from quantbt.core.orders import OrderCommand
        from quantbt.core.schema import OrderSide,OrderType
        commands=() if context.bar_index else (OrderCommand(context.timestamp,symbol='X',side=OrderSide.BUY,
            order_type=OrderType.MARKET,qty=float(self.params['qty']),order_id='qty-'+str(self.params['qty'])),)
        self.tape.append(dict(timestamp=context.timestamp.isoformat(),local_bar=context.bar_index,
            params=dict(self.params),positions=dict(context.positions),commands=tuple(commands)))
        return commands

def activation_window(*,pending_qty=3,ready='2026-01-02T01:30:00Z',effective='2026-01-02T02:00:00Z',handoffs_override=None):
    initial,pending=(handoffs(pending_qty=pending_qty,ready=ready,effective=effective)
        if handoffs_override is None else handoffs_override)
    tape,created=[],[]
    def factory(params):
        created.append(dict(params));return ParameterActor(params,tape)
    plan=WfoCallbackActivationPlanV1(initial,(pending,),factory)
    index=pd.DatetimeIndex(json.loads(FIXTURE.read_text())['bar_close_times'])
    return WfoExecutionWindow('event_driven',index,callback_activation=plan),tape,created

def callback_context(number,timestamp):
    market={name:np.asarray([100.]) for name in ('open','high','low','close','volume')}
    return NativeStrategyContext(bar_index=number,timestamp=timestamp,**market,equity=1000.,
        available_equity=1000.,initial_margin=0.,maintenance_margin=0.,positions={'X':0.},
        fills_this_bar=(),order_events_this_bar=(),active_orders=(),liquidated=False,symbols=('X',))

def exercise_schedule(**kwargs):
    window,tape,created=activation_window(**kwargs);scheduler=_FoldCallbacks(window);commands=[]
    assert not created
    for number,timestamp in enumerate(window.index):
        commands.extend(scheduler.on_bar_close(callback_context(number,timestamp)))
    return window,scheduler,tape,created,commands
