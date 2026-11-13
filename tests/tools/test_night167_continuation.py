"""Synthetic cold-continuation ledger, never benchmark processes or accounts."""
import json

import pytest

from tools.q121_runtime import night167_continuation as cont


def test_no_warm_rerun_guard_precedes_runtime_and_preserves_receipt_mapping(monkeypatch):
    from tools.q121_runtime import night167 as driver
    assert driver.receipt_key('benchmark','generic_callback')=='benchmark-generic-callback'
    monkeypatch.setattr(driver.sys,'argv',['driver','benchmark','--cell','generic_callback'])
    with pytest.raises(ValueError,match='NO_WARM_RERUN'): driver.main()


def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value))


def row(arm,index,*,warm=False):
    return dict(status='MEASURED',public_call_completed=True,arm=arm,workload='generic_callback',
        entry_sha256='a'*64,wall_ns=100,sample_index=1,repetition=index,warmup=warm)


@pytest.fixture
def prior(tmp_path,monkeypatch):
    source=tmp_path/'prior'; lane=tmp_path/'new'; lane.mkdir()
    monkeypatch.setattr(cont,'SOURCE',source); monkeypatch.setattr(cont,'LANE',lane)
    monkeypatch.setattr(cont,'source_proof',lambda entry:dict(prior_entry_sha256='a'*64))
    command=source/'commands/benchmark-generic-callback'
    save(command/'receipt.json',dict(status='FAIL_RETAINED',exit_code=-9,
        error="RuntimeError('NIGHT_STAGE_TIME_RSS_GUARD')",seconds=900.3,peak_owned_rss=100))
    save(command/'intent.json',dict(timeout_seconds=900))
    root=source/'benchmarks/generic_callback'
    for index in range(-3,20):
        for arm in cont.bench.ARMS: save(root/f'warm-{index+3:02d}-{arm}.json',row(arm,index,warm=index<0))
    keys=[(i,a) for i in range(5) for a in (cont.bench.ARMS if i%2==0 else cont.bench.ARMS[::-1])]
    for index,arm in keys[:12]: save(root/f'cold-{index}-{arm}.json',row(arm,index))
    index,arm=keys[12]; (root/f'{arm}-cold-{index}.jsonl').write_text('{"type":"ready"}\n')
    return source,lane,root,keys


def test_only_missing_cold_slots_execute_and_old_rows_remain_unchanged(prior,monkeypatch):
    _,lane,root,keys=prior; calls=[]
    old={p:cont.sha256(p) for p in root.iterdir()}
    class Session:
        def __init__(self,arm,*args): self.arm=arm; self.started=cont.bench.time.perf_counter()
        def sample(self): calls.append(self.arm); return row(self.arm,0)
        def close(self,graceful=True): pass
    monkeypatch.setattr(cont.bench,'Session',Session)
    monkeypatch.setattr(cont.bench,'reduction',lambda rows,*args:dict(gate='PASS',rows=len(rows)))
    result=cont.run(lane/'entry.json')
    assert calls==[a for _,a in keys[12:]]
    assert result['new_calls']==3 and result['new_warm_calls']==0
    assert result['retained_unknown_prior_attempts']==1
    assert result['total_attempts_including_replacement']==85
    assert result['cold_samples']==15 and result['warm_samples']==60
    assert old=={p:cont.sha256(p) for p in old}


def test_complete_raw_cold_packet_is_recovered_without_replacement(prior):
    _,lane,root,keys=prior; index,arm=keys[12]
    (root/f'{arm}-cold-{index}.jsonl').write_text(json.dumps(dict(row(arm,index),type='sample'))+'\n')
    state=cont.inventory(lane/'entry.json')
    assert len(state['cold'])==13 and len(state['missing'])==2 and state['unknown']==[]


@pytest.mark.parametrize('bad',('financial_error','rss','two_unknown','missing_warm','wrong_entry'))
def test_unqualified_prior_never_reaches_a_new_call(prior,bad):
    source,lane,root,keys=prior
    if bad in ('financial_error','rss'):
        path=source/'commands/benchmark-generic-callback/receipt.json'; value=json.loads(path.read_bytes())
        if bad=='financial_error': value['error']='financial error'
        else: value['peak_owned_rss']=2*1024**3
        save(path,value)
    elif bad=='two_unknown':
        index,arm=keys[13]; (root/f'{arm}-cold-{index}.jsonl').write_text('{"type":"ready"}\n')
    elif bad=='missing_warm': (root/'warm-00-B0.json').unlink()
    else:
        path=root/'warm-00-B0.json'; value=json.loads(path.read_bytes()); value['entry_sha256']='b'*64
        save(path,value)
    with pytest.raises(ValueError): cont.inventory(lane/'entry.json')
    assert not (lane/'benchmarks').exists()
