"""Candidate-local failures remain financial outcomes, not telemetry replay."""
from copy import deepcopy

import pytest

from .test_reactive_reducer_capture import cold, fixture, invoke
from .test_reactive_reducer_work import receipt


def mixed(cold, *, scoring=True):
    owner,capture,events,state=fixture(cold,batch=True,scoring=scoring)
    failed=state.physical['candidate_work'][1]
    failed.update(status='FAILED',metric_observations_entered=1,metric_observations_completed=1,
                  last_metric_entered_bar=0,last_metric_completed_bar=0)
    failed['physical'].update(status='FAILED',execution_attempts=1,successful_attempts=1,
        committed_steps=1,commands=0,committed_fills=0,last_committed_bar=0)
    state.reducer['candidate_work'][1].update(status='FAILED',receipt=receipt(
        entered_marks=1,completed_marks=1,bar_samples=1,daily_samples=0,
        population='bar_returns',selected_samples=1))
    state.finance.update(candidate_ids=[0,1],candidate_error_codes=[0,1])
    return owner,capture,events,state


@pytest.mark.parametrize('scoring',[False,True])
def test_mixed_batch_returns_original_payload_and_failed_participant(cold,scoring):
    owner,capture,events,state=mixed(cold,scoring=scoring)
    result=invoke(cold,owner,capture)
    assert result['candidate_error_codes'] is state.finance['candidate_error_codes']
    assert result['candidate_error_codes']==[0,1] and events.count('consume')==1
    assert capture.snapshot().as_dict()['candidate_work'][1]['status']=='FAILED'
    if scoring:
        value=capture.scoring_snapshot().as_dict()
        assert value['status']=='COMPLETE' and value['candidate_work'][0]['status']=='COMPLETE'
        assert value['candidate_work'][1]['status']=='FAILED'
        assert value['candidate_work'][1]['receipt']['completed_marks']==1
        assert capture.scoring_metadata()['capture_error_type'] is None
        assert value['candidate_work'][1]['six_counter_complete'] is False


@pytest.mark.parametrize('state_kind',['PREFIX','INVALID'])
def test_failed_participant_keeps_unfinished_or_invalid_known_prefix(cold,state_kind):
    owner,capture,events,state=mixed(cold)
    row=state.reducer['candidate_work'][1]
    row.update(scoring_status=state_kind)
    if state_kind=='PREFIX':
        row['receipt']=receipt(finalized=False,entered_marks=1,completed_marks=1,bar_samples=1,daily_samples=0)
    else:
        row['receipt']['invalid_reason']='OBSERVATION_AFTER_FINALIZATION'
    result=invoke(cold,owner,capture)
    assert result['candidate_error_codes']==[0,1]
    observed=capture.scoring_snapshot().as_dict()['candidate_work'][1]
    assert observed==row and observed['status']=='FAILED'
    assert observed['scored_bars'] is None and not observed['six_counter_complete']


@pytest.mark.parametrize('fault',['active','physical_mismatch','invalid_healthy','unfinished_healthy','root_failed','output_mismatch'])
def test_local_failure_support_does_not_weaken_completed_or_identity_guards(cold,fault):
    owner,capture,events,state=mixed(cold)
    bad=state.reducer['candidate_work'][1]
    if fault=='active':bad['status']='ACTIVE'
    elif fault=='physical_mismatch':
        state.physical['candidate_work'][1]['status']='COMPLETE'
        state.physical['candidate_work'][1]['physical']['status']='COMPLETE'
    elif fault=='invalid_healthy':
        state.reducer['candidate_work'][0].update(scoring_status='INVALID',owner_invalid_reason='WORK_LOCK_POISONED')
    elif fault=='unfinished_healthy':
        state.reducer['candidate_work'][0].update(scoring_status='PREFIX',receipt=receipt(finalized=False))
    elif fault=='root_failed':state.reducer['status']='FAILED'
    else:
        state.output_reducer=deepcopy(state.reducer)
        state.output_reducer['candidate_work'][1]['receipt']['completed_marks']=0
    with pytest.raises(ValueError):invoke(cold,owner,capture)
    assert 'consume' not in events and capture.scoring_metadata()['capture_error_type'] is not None
