import json
import os
from pathlib import Path
import pytest
from tools.q121_runtime import stage2164_guard as guard
from tools.q121_runtime.stage2164_pure import validate_entry
from tools.q121_runtime.spot164_pure import PureBoundary, PureViolation


def grant():return json.loads(guard.ADMISSION.read_bytes())


def test_zero_finance_scope_and_fixed_resource_grant():
    assert guard.validate_grant(grant())['maximum_native_sessions']==0
    for key,value in (('maximum_native_sessions',1),('maximum_network_requests',True),
                      ('maximum_total_seconds',601),('maximum_workers',2),
                      ('minimum_disk_reserve_bytes',1),('allowed_roles',['tests','native'])):
        with pytest.raises(ValueError):guard.validate_grant(grant()|{key:value})


def test_environment_does_not_restore_native_and_numeric_threads_are_one():
    env=guard.environment()
    assert env['PYTHONPATH']==str(guard.ROOT/'src')
    assert all(env[k]=='1' for k in ('NUMBA_NUM_THREADS','OPENBLAS_NUM_THREADS','RAYON_NUM_THREADS'))
    assert env['Q121_STAGE2_PURE_OWNER']=='APPROVED_SERIAL_GUARD'
    assert not any('native-import' in v for k,v in env.items() if k in ('PYTHONPATH','LD_LIBRARY_PATH'))


@pytest.mark.parametrize('role',['tests','preflight'])
def test_child_rejects_unregistered_or_financial_rosters(role):
    good=dict(role=role,financial_execution='NOT_AUTHORIZED',test_roster=['tests/tools/test_stage2164_guard.py'])
    assert validate_entry(good)==good['test_roster']
    for change in ({'role':'native'},{'test_roster':['tests/test_x.py']},
                   {'test_roster':['tests/tools/test_spot164_guard.py']}, {'financial_execution':'RUN'}):
        with pytest.raises(ValueError):validate_entry(good|change)


@pytest.mark.parametrize('name',['quantbt_native','_quantbt_native','quantbt.endpoint','quantbt.engines.x'])
def test_import_denial_is_sticky_even_if_error_is_caught(name):
    boundary=PureBoundary()
    with pytest.raises(PureViolation):boundary.find_spec(name)
    assert boundary.report()['status']=='FAIL_RETAINED' and boundary.count==1


@pytest.mark.parametrize('event',['socket.connect','subprocess.Popen','ctypes.dlsym'])
def test_no_network_process_or_dynamic_native_symbol(event):
    boundary=PureBoundary()
    with pytest.raises(PureViolation):boundary.audit(event,('not_executed',))
    assert boundary.count==1


def test_followup_cost_includes_all_prior_closeout_and_document_rounds(tmp_path,monkeypatch):
    monkeypatch.setattr(guard,'LANE',tmp_path)
    monkeypatch.setattr(guard,'history',lambda:[(None,None,{'wall_seconds':2.0})])
    for name,value in (('cleanup-01',3.),('cleanup-02',4.),('readback-01',5.),('docs-final-01',6.)):
        path=tmp_path/name;path.mkdir();(path/'receipt.json').write_text(json.dumps(dict(seconds=value)))
    assert guard.used_seconds()==20.
    (tmp_path/'docs-final-01/receipt.json').write_text(json.dumps(dict(seconds=6.,read_only_diagnostic_seconds=.5)))
    assert guard.used_seconds()==20.5
    (tmp_path/'docs-final-01/receipt.json').write_text(json.dumps(dict(seconds=-1)))
    with pytest.raises(ValueError,match='cost'):guard.used_seconds()
