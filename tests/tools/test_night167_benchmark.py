"""Synthetic scheduling/evidence tests, no benchmark worker or account calls."""
import hashlib
import json

import pytest

from tools.q121_runtime import night167_benchmark as bench


def row(arm,index):
    return dict(arm=arm,repetition=index,warmup=False,wall_ns=1000000,
        peak_rss_bytes=100,financial_sha256='same',callbacks=3,fills=2,
        commands=2,contract_sha256='contract',wfo_lineage_sha256='lineage')


def test_matched_evidence_requires_complete_counters_and_preserves_differences():
    rows=[row(arm,i) for i in range(20) for arm in ('B1','B2')]
    assert bench.reduction(rows,'B1','intrabar')['gate']=='PASS'
    rows[1]['fills']=None
    assert bench.reduction(rows,'B1','intrabar')['gate']=='INCONCLUSIVE'
    rows[1]['fills']=9
    assert bench.reduction(rows,'B1','intrabar')['gate'].startswith('HOLD_')
    with pytest.raises(ValueError,match='INCOMPLETE'):
        bench.reduction(rows[:-1],'B1','intrabar')


def test_registered_schedule_counts_every_warmup_and_cold_call(tmp_path,monkeypatch,capsys):
    calls=[]
    class FakeSession:
        def __init__(self,arm,workload,out,entry,token):
            self.arm=arm; self.token=token; self.started=bench.time.perf_counter()
        def sample(self):
            calls.append((self.arm,self.token)); return row(self.arm,0)
        def close(self,graceful=True): pass
    monkeypatch.setattr(bench,'LANE',tmp_path)
    monkeypatch.setattr(bench,'Session',FakeSession)
    bench.run('wfo_mode4',tmp_path/'entry.json')
    result=json.loads((tmp_path/'benchmarks/wfo_mode4/result.json').read_bytes())
    assert result['public_call_count']==len(calls)==84
    assert result['benchmark_optimizer_attempts']==1344
    assert all(sum(a==arm and token=='warm' for a,token in calls)==23 for arm in bench.ARMS)
    assert all(sum(a==arm and token.startswith('cold-') for a,token in calls)==5 for arm in bench.ARMS)
    warm=[a for a,token in calls if token=='warm']
    assert warm[:6]==['B2','B1','B0','B0','B1','B2']
    assert len(list((tmp_path/'benchmarks/wfo_mode4').glob('warm-*.json')))==69
    assert len(list((tmp_path/'benchmarks/wfo_mode4').glob('cold-*.json')))==15


def test_first_worker_failure_never_opens_another_sample(tmp_path,monkeypatch):
    calls=[]; closed=[]
    class FailingSession:
        def __init__(self,arm,*args): self.arm=arm
        def sample(self): calls.append(self.arm); raise RuntimeError('retained')
        def close(self,graceful=True): closed.append(self.arm)
    monkeypatch.setattr(bench,'LANE',tmp_path)
    monkeypatch.setattr(bench,'Session',FailingSession)
    with pytest.raises(RuntimeError,match='retained'):
        bench.run('intrabar',tmp_path/'entry.json')
    assert calls==['B2'] and sorted(closed)==list(bench.ARMS)


def test_forecast_keeps_slow_late_control_and_holds_unaffordable_study(tmp_path,monkeypatch):
    from types import SimpleNamespace
    from tools.q121_runtime import night167_perf as perf
    records=[('ta-is-0',.1),('ta-forward-0',.02),('carry-is-27',6.),
        ('carry-forward-0',.4),('carry-is-0-opt1',1.)]
    for name,seconds in records:
        out=tmp_path/'controls'/name; out.mkdir(parents=True)
        (out/'result.json').write_text(json.dumps(dict(cell=name,profiled=False,
            compile_seconds=.01,execute_and_reduce_seconds=seconds)))
    monkeypatch.setattr(perf,'LANE',tmp_path)
    monkeypatch.setattr(perf,'BASE_LANE',tmp_path/'no-prior-controls')
    monkeypatch.setattr(perf,'STAGE',SimpleNamespace(deadline=perf.time.time()+5*3600,
        resources=lambda **kwargs:None))
    result=perf.forecast()
    assert result['allowed_recipes']==['ta']
    assert result['recipes']['carry']['maximum_measured_is_seconds']==6.01
    assert result['recipes']['carry']['disposition'].startswith('HOLD_')


def test_startup_checks_all_arms_and_fixtures_without_samples(tmp_path,monkeypatch):
    opened=[]
    class StartupSession:
        def __init__(self,arm,workload,*args): opened.append((arm,workload))
        def sample(self): raise AssertionError('startup must not execute an account')
        def close(self,graceful=True): pass
    monkeypatch.setattr(bench,'LANE',tmp_path)
    monkeypatch.setattr(bench,'Session',StartupSession)
    monkeypatch.setattr(bench,'startup_reuse',lambda entry:{})
    monkeypatch.setattr(bench,'startup_reuse',lambda entry:{})
    bench.startup_preflight(tmp_path/'entry.json')
    result=json.loads((tmp_path/'startup-preflight/result.json').read_bytes())
    assert len(opened)==len(result['rows'])==51
    assert set(opened)=={(arm,workload) for arm in bench.ARMS for workload in bench.WORKLOADS}
    assert result['financial_calls']==result['optimizer_proposals']==0


def startup_witnesses(tmp_path,monkeypatch):
    import hashlib
    monkeypatch.setattr(bench,'ROOT',tmp_path)
    monkeypatch.setattr(bench,'WORKLOADS',('generic_callback','plot_report'))
    source=tmp_path/'prior'; source.mkdir()
    monkeypatch.setattr(bench,'STARTUP_REUSE_LANE',source)
    guard=tmp_path/'tools/q121_runtime/night_stage.py'; guard.parent.mkdir(parents=True)
    guard.write_bytes(b'new guard')
    old_pins={str(guard):'0'*64}; new_pins={str(guard):bench.sha256(guard)}
    arms={}
    for arm in bench.ARMS:
        root=tmp_path/arm
        files={}
        for package in ('quantbt','_quantbt_native'):
            path=root/package/'__init__.py'; path.parent.mkdir(parents=True)
            path.write_bytes(b'unchanged production')
            files[str(path)]=bench.sha256(path)
        arms[arm]=dict(core_root=str(root),native_root=str(root),core_version='1',native_version='1',files=files)
    old={'arms':arms,'pins':old_pins}; current={'arms':arms,'pins':new_pins}
    old_path=source/'arms-final.json'; old_path.write_text(json.dumps(old))
    old_sha=bench.sha256(old_path); pins=dict(old_pins)
    for arm,selected in arms.items():
        cell=source/'startup-preflight/generic_callback'; cell.mkdir(parents=True,exist_ok=True)
        row=dict(workload='generic_callback',arm=arm,status='PASS_ZERO_ACCOUNT_STARTUP',financial_calls=0)
        (cell/(arm+'-result.json')).write_text(json.dumps(row))
        identity=dict(arm=arm,entry_path=str(old_path),entry_sha256=old_sha,
            artifact_sha256=bench.identity_hash(selected),pins_sha256=bench.identity_hash(pins),
            core_root=str(tmp_path/arm/'quantbt'),native_root=str(tmp_path/arm/'_quantbt_native'),
            core_version='1',native_version='1',core_import=str(tmp_path/arm/'quantbt/__init__.py'),
            native_import=str(tmp_path/arm/'_quantbt_native/__init__.py'))
        base=dict(schema=bench.SCHEMA,arm=arm,workload='generic_callback')
        rows=[dict(base,type='ready',status='READY',identity=identity),
            dict(base,type='closed',status='CLOSED',source_unchanged=True,entry_sha256=old_sha,samples=0)]
        (cell/(arm+'-startup.jsonl')).write_text(''.join(json.dumps(r)+'\n' for r in rows))
    entry=tmp_path/'current.json'; entry.write_text(json.dumps(current))
    return source,entry


def test_startup_resume_reuses_only_zero_sample_provenance_and_opens_missing(tmp_path,monkeypatch):
    source,entry=startup_witnesses(tmp_path,monkeypatch)
    reused=bench.startup_reuse(entry)
    assert len(reused)==3 and all('startup_reuse' in r for r in reused.values())
    opened=[]
    class Session:
        def __init__(self,arm,workload,*args): opened.append((arm,workload))
        def close(self,graceful=True): pass
        def sample(self): raise AssertionError('no account')
    lane=tmp_path/'successor'; lane.mkdir()
    monkeypatch.setattr(bench,'LANE',lane); monkeypatch.setattr(bench,'Session',Session)
    bench.startup_preflight(entry)
    result=json.loads((lane/'startup-preflight/result.json').read_bytes())
    assert opened==[(a,'plot_report') for a in bench.ARMS]
    assert result['reused_startups']==result['new_startups']==3
    assert result['financial_calls']==0


@pytest.mark.parametrize('mutation',('sample','entry','money','arm','unapproved_pin','source'))
def test_startup_reuse_rejects_nonzero_or_changed_identity(tmp_path,monkeypatch,mutation):
    source,entry=startup_witnesses(tmp_path,monkeypatch)
    cell=source/'startup-preflight/generic_callback'
    path=cell/'B0-startup.jsonl'; rows=[json.loads(x) for x in path.read_text().splitlines()]
    if mutation=='sample': rows[1]['samples']=1
    elif mutation=='entry': rows[0]['identity']['entry_sha256']='bad'
    elif mutation=='money':
        result=cell/'B0-result.json'; row=json.loads(result.read_bytes()); row['financial_calls']=1
        result.write_text(json.dumps(row))
    elif mutation in ('arm','unapproved_pin'):
        current=json.loads(entry.read_bytes())
        if mutation=='arm': current['arms']['B0']['core_version']='changed'
        else:
            foreign=tmp_path/'foreign.py'; foreign.write_bytes(b'x')
            current['pins'][str(foreign)]=bench.sha256(foreign)
        entry.write_text(json.dumps(current))
    else: (tmp_path/'B0/quantbt/__init__.py').write_bytes(b'changed')
    path.write_text(''.join(json.dumps(r)+'\n' for r in rows))
    with pytest.raises(ValueError,match='STARTUP_REUSE'): bench.startup_reuse(entry)


def write_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value))


@pytest.fixture
def startup_source(tmp_path,monkeypatch):
    root=tmp_path/'repo'; source=tmp_path/'lane06'; lane=tmp_path/'lane07'
    monkeypatch.setattr(bench,'ROOT',root)
    monkeypatch.setattr(bench,'STARTUP_REUSE_LANE',source)
    monkeypatch.setattr(bench,'LANE',lane)
    pins={}
    for name in (*bench.RECOVERY_CHANGED_PINS,*bench.RECOVERY_ADDED_PINS,
                 'tools/q121_runtime/night167_worker.py'):
        path=root/name; path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(b'current harness source')
        pins[str(path)]=bench.sha256(path)
    arms={}
    for arm in bench.ARMS:
        core=root/arm/'core'; native=root/arm/'native'; files={}
        for path in (core/'quantbt/__init__.py',native/'_quantbt_native/__init__.py',
                     native/'_quantbt_native/native.so'):
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(b'synthetic identity only, never imported')
            files[str(path)]=bench.sha256(path)
        arms[arm]=dict(core_root=str(core),native_root=str(native),
            core_version='1.2.1',native_version='0.4.4',files=files)
    old_pins={name:('0'*64 if name in {str(root/n) for n in bench.RECOVERY_CHANGED_PINS} else value)
              for name,value in pins.items() if name not in {str(root/n) for n in bench.RECOVERY_ADDED_PINS}}
    old=dict(arms=arms,pins=old_pins)
    old_path=source/'arms-final.json'; entry=lane/'arms-final.json'
    write_json(old_path,old); write_json(entry,dict(arms=arms,pins=pins))
    old_sha=bench.sha256(old_path)
    for workload in bench.WORKLOADS[:-1]:
        for arm in bench.ARMS:
            cell=source/'startup-preflight'/workload
            write_json(cell/(arm+'-result.json'),dict(workload=workload,arm=arm,
                status='PASS_ZERO_ACCOUNT_STARTUP',financial_calls=0))
            selected=arms[arm]; base=dict(schema=bench.SCHEMA,workload=workload,arm=arm)
            identity=dict(arm=arm,entry_path=str(old_path),entry_sha256=old_sha,
                artifact_sha256=bench.identity_hash(selected),pins_sha256=bench.identity_hash(old_pins),
                core_root=str(core_root:=selected['core_root']+'/quantbt'),
                native_root=selected['native_root']+'/_quantbt_native',
                core_import=core_root+'/__init__.py',
                native_import=selected['native_root']+'/_quantbt_native/__init__.py',
                core_version=selected['core_version'],native_version=selected['native_version'])
            ready=dict(base,type='ready',status='READY',identity=identity)
            closed=dict(base,type='closed',status='CLOSED',entry_sha256=old_sha,
                samples=0,source_unchanged=True)
            (cell/(arm+'-startup.jsonl')).write_text(json.dumps(ready)+'\n'+json.dumps(closed)+'\n')
    plot=source/'startup-preflight/plot_report'; plot.mkdir()
    (plot/'B0-startup.jsonl').write_bytes(b'')
    return source,lane,entry


def test_startup_reuses_48_witnesses_and_opens_only_missing_plot_arms(startup_source,monkeypatch):
    source,lane,entry=startup_source; opened=[]
    class StartupSession:
        def __init__(self,arm,workload,*args): opened.append((arm,workload))
        def sample(self): raise AssertionError('reuse cannot execute accounts')
        def close(self,graceful=True): pass
    monkeypatch.setattr(bench,'Session',StartupSession)
    before={path:bench.sha256(path) for path in source.rglob('*') if path.is_file()}
    bench.startup_preflight(entry)
    result=json.loads((lane/'startup-preflight/result.json').read_bytes())
    assert opened==[(arm,'plot_report') for arm in bench.ARMS]
    assert result['reused_startups']==48 and result['new_startups']==3 and len(result['rows'])==51
    assert result['financial_calls']==result['optimizer_proposals']==0
    provenance=result['rows'][0]['startup_reuse']
    cell=source/'startup-preflight/generic_callback'
    protocol=cell/'B0-startup.jsonl'; lines=protocol.read_bytes().splitlines(keepends=True)
    assert provenance['entry_path']==str(source/'arms-final.json')
    assert provenance['entry_sha256']==bench.sha256(source/'arms-final.json')
    assert provenance['result_path']==str(cell/'B0-result.json')
    assert provenance['result_sha256']==bench.sha256(cell/'B0-result.json')
    assert provenance['protocol_path']==str(protocol)
    assert provenance['protocol_sha256']==bench.sha256(protocol)
    for index,key in enumerate(('ready','closed')):
        assert provenance[key]==dict(path=str(protocol),line=index+1,
            sha256=hashlib.sha256(lines[index]).hexdigest())
    assert before=={path:bench.sha256(path) for path in before}


@pytest.mark.parametrize('corruption',[
    'missing_result','malformed_result','duplicate_result_key','wrong_status','wrong_workload',
    'wrong_arm','nonzero_calls','boolean_calls','malformed_protocol','sample_row','nonzero_samples',
    'boolean_samples','changed_source','ready_entry','closed_entry','artifact','pins','origin','merged_pins',
    'core_version','native_version','core_root','native_root','core_file','native_file',
    'unapproved_harness_pin','removed_pin','unapproved_added_pin','changed_current_file',
    'nonempty_plot','plot_result'])
def test_startup_reuse_rejects_invalid_evidence_before_any_session(startup_source,monkeypatch,corruption):
    source,lane,entry=startup_source
    cell=source/'startup-preflight/generic_callback'
    result_path=cell/'B0-result.json'; protocol_path=cell/'B0-startup.jsonl'
    result=json.loads(result_path.read_bytes())
    protocol=[json.loads(line) for line in protocol_path.read_bytes().splitlines()]
    current=json.loads(entry.read_bytes())
    if corruption=='missing_result': result_path.unlink()
    elif corruption=='malformed_result': result_path.write_text('{')
    elif corruption=='duplicate_result_key':
        result_path.write_text(json.dumps(result)[:-1]+',"financial_calls":0}')
    elif corruption in ('wrong_status','wrong_workload','wrong_arm','nonzero_calls','boolean_calls'):
        field,value={'wrong_status':('status','FAIL'),'wrong_workload':('workload','plot_report'),
            'wrong_arm':('arm','B2'),'nonzero_calls':('financial_calls',1),
            'boolean_calls':('financial_calls',False)}[corruption]
        result[field]=value; write_json(result_path,result)
    elif corruption=='malformed_protocol': protocol_path.write_text('{\n}\n')
    elif corruption in ('sample_row','nonzero_samples','boolean_samples','changed_source',
                         'ready_entry','closed_entry','artifact','pins','origin','merged_pins'):
        if corruption=='sample_row': protocol.insert(1,dict(type='sample',status='MEASURED'))
        elif corruption=='nonzero_samples': protocol[1]['samples']=1
        elif corruption=='boolean_samples': protocol[1]['samples']=False
        elif corruption=='changed_source': protocol[1]['source_unchanged']=False
        elif corruption=='closed_entry': protocol[1]['entry_sha256']='f'*64
        elif corruption=='merged_pins':
            old=json.loads((source/'arms-final.json').read_bytes()); merged=dict(old['pins'])
            for selected in old['arms'].values(): merged.update(selected['files'])
            protocol[0]['identity']['pins_sha256']=bench.identity_hash(merged)
        else:
            field={'ready_entry':'entry_sha256','artifact':'artifact_sha256',
                   'pins':'pins_sha256','origin':'core_import'}[corruption]
            protocol[0]['identity'][field]='f'*64
        protocol_path.write_text(''.join(json.dumps(row)+'\n' for row in protocol))
    elif corruption in ('core_version','native_version','core_root','native_root'):
        current['arms']['B0'][corruption]='changed'
        write_json(entry,current)
    elif corruption in ('core_file','native_file'):
        selected=current['arms']['B0']; package='quantbt' if corruption=='core_file' else '_quantbt_native'
        name=next(name for name in selected['files'] if '/'+package+'/' in name)
        selected['files'][name]='f'*64; write_json(entry,current)
    elif corruption=='unapproved_harness_pin':
        current['pins'][str(bench.ROOT/'tools/q121_runtime/night167_worker.py')]='f'*64
        write_json(entry,current)
    elif corruption=='removed_pin':
        del current['pins'][str(bench.ROOT/bench.RECOVERY_CHANGED_PINS[0])]
        write_json(entry,current)
    elif corruption=='unapproved_added_pin':
        path=bench.ROOT/'other.py'; path.write_bytes(b'extra')
        current['pins'][str(path)]=bench.sha256(path); write_json(entry,current)
    elif corruption=='changed_current_file':
        path=bench.ROOT/'B0/native/_quantbt_native/native.so'; path.write_bytes(b'changed')
    elif corruption=='nonempty_plot':
        (source/'startup-preflight/plot_report/B0-startup.jsonl').write_text('{"type":"sample"}\n')
    elif corruption=='plot_result':
        write_json(source/'startup-preflight/plot_report/B0-result.json',result)
    def forbidden_session(*args): raise AssertionError('invalid reuse must fail before any worker')
    monkeypatch.setattr(bench,'Session',forbidden_session)
    with pytest.raises((ValueError,FileNotFoundError)):
        bench.startup_preflight(entry)
    assert not (lane/'startup-preflight').exists()
