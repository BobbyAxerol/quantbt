"""Cold schema, immutable identity and pre-owner capability guards."""
from dataclasses import asdict, fields, replace
from types import SimpleNamespace as NS
import pickle
import sys
import pytest
from quantbt.contracts._shared import ContractError
from quantbt.core.financial_replay import native_financial_module
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.metrics._financial_wfo_identity import request_identity
from quantbt.core.order_algorithms import (AlgorithmBracket, AlgorithmBracketV2,
    ExecutionAlgorithmTask, ExecutionAlgorithmBundle, ProfitTarget)
from quantbt.core.order_execution import OrderExecutionCommand
from .test_live_order_risk_v2 import request


def bracket(cls=AlgorithmBracketV2):
    return cls(activation='incremental', oco='fill', source='last', stop_ticks=90,
        take_profits=(ProfitTarget(trigger_ticks=110, limit_ticks=110, lots=10),))


def task(policy=None):
    return ExecutionAlgorithmTask(policy_id=1, profile_revision=1, locus='client', starts_at=0,
        submit_at=0, deadline_at=100, maximum_actions=32, command_id_base=1000,
        template=OrderExecutionCommand(command_id=100, order_id=100, task_id=7, revision_id=1,
            action='place', account=0, symbol=0, side=1, style='market', tif='gtc',
            demand_unit='lots', demand_count=10, reduce_only=False, post_only=False), policy=bracket() if policy is None else policy)


def financial(policy=None):
    req = request()
    return replace(req, order_bundle=replace(req.order_bundle,
        algorithm_bundle=ExecutionAlgorithmBundle(tasks=(task(policy),))))


def test_explicit_kind_keeps_old_fields_and_identity():
    old, new = bracket(AlgorithmBracket), bracket()
    assert old.kind == 'bracket' and new.kind == 'bracket_handoff_v2'
    assert [f.name for f in fields(old)] == [f.name for f in fields(new)]
    assert pickle.loads(pickle.dumps(new)) == new
    assert request_identity(financial(old)) != request_identity(financial(new))
    assert 'order_protective_handoff_v2' not in FinancialExecutionRequestV1(financial=financial(old)).handshake.required_capabilities
    assert 'order_protective_handoff_v2' in FinancialExecutionRequestV1(financial=financial(new)).handshake.required_capabilities


@pytest.mark.parametrize('field,value,pattern', [
    ('demand_unit', 'quote_notional', 'lots demand'), ('reduce_only', True, 'entry template'),
])
def test_handoff_inherits_entry_constraints(field, value, pattern):
    value_task = task()
    with pytest.raises(ValueError, match=pattern):
        replace(value_task, template=replace(value_task.template, **{field: value}))


@pytest.mark.parametrize('expiry', [0, 101])
def test_handoff_retains_stop_clock_bounds(expiry):
    with pytest.raises(ValueError, match='stop_expires_at'):
        task(replace(bracket(), stop_expires_at=expiry))


@pytest.mark.parametrize('route', ['component', 'envelope'])
def test_old_native_refuses_handoff_before_owner(route, monkeypatch):
    req = financial(); envelope = FinancialExecutionRequestV1(financial=req); calls = []
    fake = NS(q121_boundary_descriptor=lambda: asdict(replace(envelope.handshake,
        required_capabilities=tuple(c for c in envelope.handshake.required_capabilities if c != 'order_protective_handoff_v2'))),
        run_financial_account_v1=lambda *a: calls.append(a))
    monkeypatch.setitem(sys.modules, '_quantbt_native', fake)
    with pytest.raises(ContractError, match='MISSING_NATIVE_CAPABILITY.*order_protective_handoff_v2'):
        native_financial_module(req if route == 'component' else envelope)
    assert calls == []


@pytest.mark.parametrize('flag', [None, 0, 1, True, 2.0])
def test_capability_requires_exact_compiled_handoff_version(flag, monkeypatch):
    req = financial(); envelope = FinancialExecutionRequestV1(financial=req); calls = []
    fake = NS(q121_boundary_descriptor=lambda: asdict(envelope.handshake), ORDER_PROTECTIVE_HANDOFF_SCHEMA_VERSION=flag,
        run_financial_account_v1=lambda *a: calls.append(a))
    monkeypatch.setitem(sys.modules, '_quantbt_native', fake)
    with pytest.raises(RuntimeError, match='protective handoff v2'):
        native_financial_module(envelope)
    assert calls == []
