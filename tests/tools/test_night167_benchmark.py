"""Synthetic scheduling/evidence tests, no benchmark worker or account calls."""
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
    bench.startup_preflight(tmp_path/'entry.json')
    result=json.loads((tmp_path/'startup-preflight/result.json').read_bytes())
    assert len(opened)==len(result['rows'])==51
    assert set(opened)=={(arm,workload) for arm in bench.ARMS for workload in bench.WORKLOADS}
    assert result['financial_calls']==result['optimizer_proposals']==0
