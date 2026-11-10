"""Successor guard negatives are synthetic; never invoke native finance."""
from copy import deepcopy
import json
from types import SimpleNamespace as NS

import pytest

from tools.q121_runtime import shared164_guard as owner


def grant():
    return owner.shared.read_json(owner.ADMISSION)


def test_exact_owner_grant_and_separate_ledger():
    approved=grant()
    assert owner.validate_grant(approved) is approved
    assert owner.LANE!=owner.original.LANE
    assert owner.ORIGINAL_SESSIONS==5 and approved['maximum_native_sessions']==4
    assert owner.TARGET.name=='shared-successor-import'


@pytest.mark.parametrize('key,value',[
    ('maximum_native_sessions',5),('original_native_sessions',0),('maximum_cumulative_stage3_sessions',8),
    ('maximum_workers',2),('numeric_threads',True),('maximum_total_seconds',1201),
    ('maximum_network_requests',1),('maximum_builds',1),('native_wheel_sha256','0'*64),
    ('native_extension_sha256','0'*64),('scratch_roots',[]),('families',['calendar_spread']),
    ('external_charge_seconds',0),('maximum_rss_bytes',3*1024**3),('unknown','capability'),
])
def test_grant_cannot_expand_reset_or_redirect(key,value):
    with pytest.raises(ValueError):owner.validate_grant(grant()|{key:value})


@pytest.mark.parametrize('role',owner.ROLES)
def test_commands_never_allow_build_network_or_retry(role,tmp_path):
    command=owner.command_for(role,'portfolio','base','family',tmp_path)
    assert command[:4]==[owner.shared.PYTHON,'-B','-s','-m']
    assert command[4]=='tools.q121_runtime.shared164_child'
    assert not {'cargo','maturin','pip','retry','optimizer'}&set(command)


@pytest.mark.parametrize('family,scenario,facade',[
    ('calendar_spread','base','family'),('portfolio','other','family'),('portfolio','base','auto')])
def test_only_shared_registered_cases_allowed(family,scenario,facade):
    with pytest.raises(ValueError):owner.case_key(family,scenario,facade)


def test_four_successor_slots_never_overwrite_original_or_retry(monkeypatch,tmp_path):
    monkeypatch.setenv('Q121_SHARED_SUCCESSOR_OWNER','APPROVED_SERIAL_GUARD')
    monkeypatch.setattr(owner,'ROOT',tmp_path);monkeypatch.setattr(owner,'LANE',tmp_path/'successor')
    monkeypatch.setattr(owner,'validate_grant',lambda _:None)
    monkeypatch.setattr(owner.shared,'read_json',lambda path:json.loads(path.read_text()) if path.is_file() else {})
    ledger=owner.LANE/'native-session-intents';ledger.mkdir(parents=True)
    for index,(scenario,facade) in enumerate(((s,f) for s in owner.SCENARIOS for f in owner.FACADES),1):
        key=owner.case_key('portfolio',scenario,facade)
        assert owner.admit_session(ledger,key)==index
        folder=owner.LANE/key;folder.mkdir()
        (folder/'receipt.json').write_text(json.dumps({'status':owner.FINANCE_PASS}))
        (ledger/f'{index:02}.json').write_text(json.dumps({'key':key,'output':str(folder.relative_to(tmp_path))}))
        with pytest.raises(ValueError):owner.admit_session(ledger,key)
    assert len(owner.intents())==4
    with pytest.raises(ValueError):owner.admit_session(ledger,'portfolio-base-family')


@pytest.mark.parametrize('fault',['missing-owner','old-ledger','cap','bool'])
def test_child_debit_rejects_invalid_owner_ledger_cap(fault,monkeypatch):
    monkeypatch.setenv('Q121_SHARED_SUCCESSOR_OWNER','APPROVED_SERIAL_GUARD')
    ledger=owner.LANE/'native-session-intents';maximum=4
    if fault=='missing-owner':monkeypatch.delenv('Q121_SHARED_SUCCESSOR_OWNER')
    elif fault=='old-ledger':ledger=owner.original.LANE/'native-session-intents'
    elif fault=='cap':maximum=5
    else:maximum=True
    with pytest.raises(ValueError):owner.admit_session(ledger,'portfolio-base-family',maximum)


def test_failed_prior_successor_cannot_be_retried_or_skipped(monkeypatch,tmp_path):
    monkeypatch.setenv('Q121_SHARED_SUCCESSOR_OWNER','APPROVED_SERIAL_GUARD')
    monkeypatch.setattr(owner,'ROOT',tmp_path);monkeypatch.setattr(owner,'LANE',tmp_path/'successor')
    monkeypatch.setattr(owner,'validate_grant',lambda _:None)
    monkeypatch.setattr(owner.shared,'read_json',lambda path:json.loads(path.read_text()) if path.is_file() else {})
    ledger=owner.LANE/'native-session-intents';ledger.mkdir(parents=True)
    folder=owner.LANE/'portfolio-base-family';folder.mkdir()
    (folder/'receipt.json').write_text(json.dumps({'status':'FAIL_RETAINED'}))
    (ledger/'01.json').write_text(json.dumps({'key':folder.name,'output':str(folder.relative_to(tmp_path))}))
    for key in ('portfolio-base-family','portfolio-base-generic'):
        with pytest.raises(ValueError,match='no retry'):owner.admit_session(ledger,key)


@pytest.mark.parametrize('total,count',[(5,0),(6,1),(9,4)])
def test_history_reports_original_plus_successor_counters(monkeypatch,total,count):
    records=[(None,None,dict(original_native_sessions=5,successor_native_sessions=count,cumulative_native_sessions=total))]
    monkeypatch.setattr(owner,'_HISTORY',lambda:records)
    assert owner.history()==records
    records[0][2]['cumulative_native_sessions']=count
    with pytest.raises(ValueError,match='five original'):owner.history()


@pytest.mark.parametrize('fault',['metadata','hash','missing-record','unsafe'])
def test_wheel_record_and_metadata_fail_closed(tmp_path,fault):
    import base64,csv,hashlib,io,zipfile
    from tools.q121_runtime.shared164_candidate import verified_members
    metadata='quantbt_native-0.4.4.dist-info/METADATA';record='quantbt_native-0.4.4.dist-info/RECORD'
    members={metadata:('Name: quantbt-native\nVersion: '+('0.4.3' if fault=='metadata' else '0.4.4')+'\n').encode(),
        '_quantbt_native/__init__.py':b'# transport fixture only\n'}
    if fault=='unsafe':members['../escape']=b'bad'
    rows=[]
    for name,raw in members.items():
        digest=base64.urlsafe_b64encode(hashlib.sha256(raw).digest()).decode().rstrip('=')
        rows.append((name,'sha256='+('incorrect' if fault=='hash' else digest),len(raw)))
    rows.append((record,'',''));stream=io.StringIO();csv.writer(stream).writerows(rows)
    if fault!='missing-record':members[record]=stream.getvalue().encode()
    path=tmp_path/'fake.whl'
    with zipfile.ZipFile(path,'w') as archive:
        for name,raw in members.items():archive.writestr(name,raw)
    with pytest.raises(ValueError):verified_members(path)


def test_base_behavior_cannot_hide_missing_btc_with_four_eth_fills(monkeypatch):
    from tools.q121_runtime import shared164_readback as cold
    from test_stage3164_shared_actual import witness
    result,request=witness()
    pilot=NS(scenario='base',request=request)
    # Literal witness intentionally leaves60ETH lots, so use a minimal supplied
    # fill roster to test the successor's stricter base-lifecycle gate.
    fill=lambda task,lots:NS(task=task,fill=NS(lots=lots))
    monkeypatch.setattr(cold,'reports',lambda *_:((),tuple(fill(t,10) for t in (201,202,401,402))))
    assert cold.behavior(result,pilot)['residual_acquired_lots']=={'ETH':0,'BTC':0}
    monkeypatch.setattr(cold,'reports',lambda *_:((),tuple(fill(t,10) for t in (201,201,401,401))))
    with pytest.raises(ValueError,match='both entry/exit'):cold.behavior(result,pilot)


def test_cold_packet_preserves_old_behavior_failure(tmp_path):
    from tools.q121_runtime.stage3164_native_inputs import sources_and_pilot
    from tools.q121_runtime.stage3164_native_packet import read_packet,write_packet
    from tools.q121_runtime.campaign164_packet import read_entry,read_policy
    from tools.q121_runtime.stage3164_native_oracle import audit
    from tools.q121_runtime.shared164_readback import qualify_packet,behavior,rewrite_cold
    folder=owner.original.LANE/'portfolio-base-family'
    original=read_packet(folder);_,pilot,_=sources_and_pilot('portfolio','base')
    expected=audit(original,pilot.request,'portfolio')
    assert expected['original_fills']==2
    with pytest.raises(ValueError,match='both entry/exit'):behavior(original,pilot)
    output=tmp_path/'repacked'
    rewrite_cold(original,folder,output,tmp_path/'blobs',read_entry(folder),read_policy(folder))
    restored=read_packet(output)
    assert qualify_packet(original,restored,output)['status'].startswith('PASS_LOSSLESS')
    assert audit(restored,pilot.request,'portfolio')==expected
    for history in (deepcopy(original.observation_history),deepcopy(restored.observation_history)):
        assert not any(a.flags.writeable for a in history.buffers.values())


def test_masked_extra_buffer_never_silently_discards_mask(tmp_path):
    import numpy as np
    from tools.q121_runtime.stage3164_native_packet import read_packet,write_packet
    from tools.q121_runtime.campaign164_packet import read_entry,read_policy
    folder=owner.original.LANE/'portfolio-base-family';result=read_packet(folder)
    result.native.account_nav=np.ma.array(result.native.account_nav,mask=True)
    with pytest.raises(ValueError,match='masked extra'):
        write_packet(tmp_path/'invalid',result,store_dir=tmp_path/'blobs',entry=read_entry(folder),policy=read_policy(folder))


@pytest.mark.parametrize('mode',['live','deepcopy','pickle'])
@pytest.mark.parametrize('fault',[None,'wallet','nav','clock','valid','incomplete'])
def test_shared_oracle_immutable_history_and_corruption(mode,fault):
    import pickle
    from quantbt.backends.financial_observations import FinancialObservationHistory
    from test_stage3164_shared_actual import witness
    from tools.q121_runtime.stage3164_shared_actual import audit
    result,request=witness();source=result.observation_history
    if fault=='wallet':source.buffers['wallet_counts'][12,0]+=1
    elif fault=='nav':source.buffers['nav'][4]+=.01
    elif fault=='clock':source.buffers['clocks'][-1,0]-=1
    elif fault=='valid':source.buffers['valid'][4]=False
    elif fault=='incomplete':source.header['complete']=False
    history=FinancialObservationHistory(buffers=source.buffers,header=source.header)
    if mode=='deepcopy':history=deepcopy(history)
    elif mode=='pickle':history=pickle.loads(pickle.dumps(history))
    result.observation_history=history
    for a in history.buffers.values():
        assert not a.flags.writeable
        with pytest.raises(ValueError):a.setflags(write=True)
    if fault is None:assert audit(result,request)['terminal_nav']==20050.7424937
    else:
        with pytest.raises((AssertionError,ValueError)):audit(result,request)
