"""Method-level cold output forwarding; not an installed/native account proof."""
from copy import deepcopy
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest


@pytest.fixture
def report():
    path=Path(__file__).resolve().parents[2]/'src/quantbt/backends/_algorithm_reporting.py'
    spec=importlib.util.spec_from_file_location('_fill_bracket_report_source',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module.algorithm_summary


def output(kind='bracket_actual_fill_v1',policy_id=(1<<63)+17,states=None):
    if states is None:
        states=dict(schema='quantbt.order.contingent_bracket_state.v1',tasks=[dict(policy_id=policy_id,
            activation_lots=4,quota_basis_lots=10,anchor_numerator=400,anchor_denominator=4,
            runner_lots=2,revision=1)])
    return SimpleNamespace(array_schema=[('task_ids','uint64',1,['policy_id']),
        ('task_times','int64',1,['known_at']),('task_values','int64',2,['original_target_count','actual_filled_count']),
        ('task_time_valid','bool',1,['known_at'])],task_ids=np.array([policy_id],dtype=np.uint64),
        task_times=np.array([10],dtype=np.int64),task_values=np.array([10,10],dtype=np.int64),
        task_time_valid=np.array([True]),policy_kind=[kind],locus=['client'],quantity_unit=['lots'],
        known_status=['Running'],actual_status=['COMPLETE'],reasons=[None],trace_dropped=[0],
        schema_version=1,audit_available=True,contingent_bracket_states=lambda:deepcopy(states))


def test_native_exact_integer_state_is_forwarded_without_recalculation(report):
    source=output();actual=report(source)['tasks'][0]
    assert actual['policy_id']==(1<<63)+17
    assert actual['contingent_bracket']['anchor_numerator']==400
    assert actual['contingent_bracket']['activation_lots']==4 and actual['contingent_bracket']['quota_basis_lots']==10
    assert actual['counts']['actual_filled_count']==10


def test_legacy_absolute_policy_does_not_read_or_add_new_sidecar(report):
    source=output(kind='bracket')
    def forbidden():raise AssertionError('legacy output must not require a new reader')
    source.contingent_bracket_states=forbidden
    assert 'contingent_bracket' not in report(source)['tasks'][0]


def test_native_state_snapshot_remains_detached_across_reports(report):
    source=output();first=report(source);first['tasks'][0]['contingent_bracket']['quota_basis_lots']=999
    assert report(source)['tasks'][0]['contingent_bracket']['quota_basis_lots']==10


@pytest.mark.parametrize('sidecar',(
    None,{},dict(schema='foreign',tasks=[]),
    dict(schema='quantbt.order.contingent_bracket_state.v1',tasks=()),
))
def test_invalid_native_sidecar_schema_cannot_be_an_available_report(report,sidecar):
    source=output();source.contingent_bracket_states=lambda:sidecar
    with pytest.raises(ValueError,match='state schema'):report(source)


@pytest.mark.parametrize('tasks',(
    [dict(policy_id=True)], [dict(policy_id=2),dict(policy_id=2)], [], [dict(policy_id=999)],
    [dict(policy_id=(1<<63)+17),dict(policy_id=999)],
))
def test_missing_duplicate_or_foreign_policy_ids_fail_closed(report,tasks):
    source=output(states=dict(schema='quantbt.order.contingent_bracket_state.v1',tasks=tasks))
    with pytest.raises(ValueError,match='identity|missing|foreign'):report(source)


def test_new_policy_requires_a_callable_native_reader(report):
    source=output();del source.contingent_bracket_states
    with pytest.raises(ValueError,match='native state reader'):report(source)
