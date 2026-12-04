"""The new bar-only opt-in cannot disappear through a financial subclass."""
from dataclasses import replace

import pytest

from quantbt.core.financial_wfo import FinancialWfoProviderV1
from quantbt.optimization.meta_selection.handoff import DecisionHandoff
from quantbt.optimization.meta_selection.history import MetaHistory
from quantbt.optimization.meta_selection.model import FitOutcome
from quantbt.optimization.meta_selection.numerics import NumericRuntime
from quantbt.optimization.meta_selection.selection import MetaSelector
from quantbt.strategies.wfo_activation import WfoCallbackActivationPlanV1
from tests.financial_wfo_q121163.test_windows import builder,provider_id,window
from tests.meta_selection.test_qms03_history import make_task

def valid_model_free_activation():
    task,schema=make_task(year=2020)
    snapshot=MetaHistory().snapshot(family_id=task.family.family_id,
        authorized_corpora=(task.corpus_id,),outcome_origins=(task.outcome_origin,),
        research_exposures=(task.research_exposure,),information_as_of=task.data_cutoff)
    decision=MetaSelector(runtime=NumericRuntime(native_policy='reference')).propose(
        task,FitOutcome(None,'META_SUPPORT_INSUFFICIENT',0),schema=schema,mode='shadow')
    handoff=DecisionHandoff(task,decision,None,snapshot,{},task.first_forward_action_at)
    return WfoCallbackActivationPlanV1(handoff,(),lambda params:None)

def test_financial_window_rejects_valid_bar_plan_before_provider_build():
    calls=[]
    def build(value):
        calls.append(value);raise AssertionError('unsupported field must fail before builder')
    provider=FinancialWfoProviderV1(provider_id='guard-control-v1',economics_id=provider_id(),build=build)
    original=window(provider)
    activation=valid_model_free_activation()
    activation.validate_start(original.index[0])
    with pytest.raises(NotImplementedError,match='FINANCIAL_WFO_CALLBACK_ACTIVATION_UNSUPPORTED'):
        replace(original,callback_activation=activation)
    assert not calls and original.callback_activation is None

def test_financial_window_none_keeps_existing_source_and_period_contract():
    provider=FinancialWfoProviderV1(provider_id='guard-control-v1',economics_id=provider_id(),build=builder)
    original=window(provider)
    value=original.prepare('audit')
    assert original.callback_activation is None
    assert value.request.as_of==original.period.closing_at_ns
    assert value.request.observation_plan.grid_times==original.period.daily_grid
