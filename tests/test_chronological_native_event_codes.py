"""Pure literal joins to the native V4 event code contract, no owner imports."""
import importlib
from pathlib import Path
import re
import sys
from types import ModuleType

import numpy as np
import pytest


@pytest.fixture
def trace(monkeypatch):
    root=Path(__file__).resolve().parents[1]/'src/quantbt'
    prefix='_chronology_native_event_codes'
    for suffix,directory in (('',root),('.core',root/'core'),('.backends',root/'backends')):
        module=ModuleType(prefix+suffix);module.__path__=[str(directory)]
        monkeypatch.setitem(sys.modules,prefix+suffix,module)
    result=importlib.import_module(prefix+'.backends.native_chronology_prepared_trace')
    yield result
    for name in tuple(sys.modules):
        if name.startswith(prefix+'.'):sys.modules.pop(name,None)


def payload(kind,status=1,order=20,target=10):
    return {name:np.array([value],dtype=np.int64)for name,value in dict(
        event_kind=kind,event_status=status,event_order_id=order,event_target_id=target,
        event_symbol=0,event_reject_code=0).items()}


def command(action):
    return (0,30,action,20,10,True,0,1 if action in {1,4}else 0,0,1)


@pytest.mark.parametrize('action,kind',[(0,0),(1,1),(2,2),(3,3),(4,1)])
def test_each_action_uses_native_code_and_command_order_identity(trace,action,kind):
    raw=payload(kind,status=0 if action in {0,2}else 1,order=-1 if action in {1,3}else 20)
    trace._commands((command(action),),1,payload=raw,events=(0,1),orders=())


@pytest.mark.parametrize('action,wrong',[(1,2),(2,3),(3,1),(4,2)])
def test_old_swapped_enum_values_are_rejected_not_coerced(trace,action,wrong):
    raw=payload(wrong,order=-1 if action in {1,3}else 20)
    with pytest.raises(ValueError,match='canonical completion identity'):
        trace._commands((command(action),),1,payload=raw,events=(0,1),orders=())


@pytest.mark.parametrize('name,kind,status,order,event_kind,event_status,event_order,event_target,action',[
    ('cancel',1,2,10,1,1,-1,10,1),('cancel-all',1,2,10,1,1,20,-1,4),
    ('amend',3,0,10,3,1,-1,10,3),('replace-old',2,2,10,2,0,20,10,2),
    ('replace-new',2,0,20,2,0,20,10,2)])
def test_literal_order_journal_to_native_completion(trace,name,kind,status,order,event_kind,event_status,event_order,event_target,action):
    row=[0]*24;row[5:9]=[kind,status,order,0]
    trace._order_event(tuple(row),payload(event_kind,event_status,event_order,event_target),0,(command(action),))


@pytest.mark.parametrize('kind,status,action',[(1,2,1),(1,2,4),(3,0,3),(2,2,2),(2,0,2)])
def test_corrupt_canonical_event_does_not_pass_journal_join(trace,kind,status,action):
    row=[0]*24;row[5:9]=[kind,status,10,0]
    with pytest.raises(ValueError):trace._order_event(tuple(row),payload(7),0,(command(action),))


def test_literal_codes_match_rust_source_contract_not_legacy_command_mapping():
    source=Path(__file__).resolve().parents[1]/'rust/crates/quantbt-engine/src/session.rs'
    values=dict(re.findall(r'pub const EVENT_(CANCEL|REPLACE|AMEND): i64 = (\d+);',source.read_text()))
    assert values=={'CANCEL':'1','REPLACE':'2','AMEND':'3'}
