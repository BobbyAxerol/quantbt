"""Stage2 owner/ledger admission is tested without launching its commands."""
import json
import pytest
from tools.q121_runtime import stage2164_native_guard as guard


def grant():return json.loads(guard.ADMISSION.read_bytes())


def test_exact_scope_budget_and_paths_are_owner_bound():
    assert guard.validate_grant(grant())['maximum_native_sessions']==8
    for key,value in (('maximum_native_sessions',9),('maximum_run_seconds',121),('maximum_total_seconds',1201),
        ('maximum_workers',2),('maximum_network_requests',True),('maximum_scratch_bytes',2**30),
        ('evidence_root','other'),('families',['index_basket']),('allowed_roles',['finance'])):
        with pytest.raises(ValueError):guard.validate_grant(grant()|{key:value})


def test_commands_never_build_or_modify_the_core_environment():
    from pathlib import Path
    for role in guard.ROLES:
        cmd=guard.command_for(role,'stat_arb_pair','base','family',Path('/tmp/owner'))
        assert cmd[:4]==[guard.shared.PYTHON,'-B','-s','-m']
        assert not any(word in cmd for word in ('pip','maturin','cargo','build'))
    assert guard.command_for('restore',None,None,None,Path('/tmp/owner'))[-1]=='--restore'
    with pytest.raises(ValueError):guard.case_key('triangle','base','family')


def test_duplicate_or_failed_finance_cannot_receive_new_intent(tmp_path,monkeypatch):
    monkeypatch.setattr(guard,'LANE',tmp_path);monkeypatch.setattr(guard,'ROOT',tmp_path)
    monkeypatch.setenv('Q121_STAGE2_NATIVE_OWNER','APPROVED_SERIAL_GUARD')
    ledger=tmp_path/'native-session-intents';ledger.mkdir()
    key=guard.case_key('stat_arb_pair','base','family')
    assert guard.admit_session(ledger,key)==1
    output=tmp_path/key;output.mkdir()
    (ledger/'01.json').write_text(json.dumps(dict(key=key,output=key)))
    (output/'receipt.json').write_text(json.dumps(dict(status='FAIL_RETAINED')))
    next_key=guard.case_key('stat_arb_pair','base','generic')
    with pytest.raises(ValueError,match='no retry'):guard.admit_session(ledger,next_key)
    (output/'receipt.json').write_text(json.dumps(dict(status=guard.FINANCE_PASS)))
    with pytest.raises(ValueError,match='no retry'):guard.admit_session(ledger,key)
    assert guard.admit_session(ledger,next_key)==2


def test_importing_configuration_does_not_reconfigure_stage1_owner():
    assert guard.shared.LANE.name=='stage1-native'
    assert guard.shared.FAMILIES==('index_basket','triangular')
