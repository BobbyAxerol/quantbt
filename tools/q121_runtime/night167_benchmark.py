"""Serial alternating public workload measurements on sealed N04 arms."""
import argparse
import json
import os
from pathlib import Path
import selectors
import subprocess
import sys
import time

from .night167 import LANE,ROOT,STAGE
from .night167_statistics import matched_summary
from .night167_worker import WORKLOADS,MAX_FRAME_BYTES
from .night_stage import save

ARMS=('B0','B1','B2')


def lock_fd():
    info=(ROOT/'.maturin/q121-runtime-owner.lock').stat()
    for p in Path('/proc/self/fd').iterdir():
        try: candidate=os.fstat(int(p.name))
        except OSError: continue
        if (info.st_dev,info.st_ino)==(candidate.st_dev,candidate.st_ino): return int(p.name)
    raise RuntimeError('N04_INHERITED_BENCHMARK_OWNER_REQUIRED')


class Session:
    def __init__(self,arm,workload,out,entry,token):
        self.arm=arm; self.started=time.perf_counter(); self.buffer=b''
        self.closed=False
        self.raw=(out/(arm+'-'+token+'.jsonl')).open('xb')
        self.log=(out/(arm+'-'+token+'.stderr.log')).open('xb')
        env=dict(os.environ,PYTHONPATH='',PYTHONDONTWRITEBYTECODE='1')
        self.child=subprocess.Popen([sys.executable,'-I','-B',str(ROOT/'tools/q121_runtime/night167_worker.py'),
            '--arm',arm,'--entry',str(entry),'--workload',workload],cwd='/tmp',env=env,
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=self.log,pass_fds=(lock_fd(),))
        self.selector=selectors.DefaultSelector(); self.selector.register(self.child.stdout,selectors.EVENT_READ)
        try:
            self.ready=self.read()
            if self.ready.get('type')!='ready': raise RuntimeError('N04_WORKER_NOT_READY_RETAINED')
        except BaseException:
            self.close(graceful=False)
            raise

    def read(self):
        deadline=time.monotonic()+300
        while b'\n' not in self.buffer:
            STAGE.resources()
            if time.monotonic()>=deadline: raise TimeoutError('N04_WORKER_PROTOCOL_TIMEOUT')
            if not self.selector.select(.1): continue
            data=os.read(self.child.stdout.fileno(),65536)
            if not data: raise RuntimeError('N04_WORKER_EXIT_BEFORE_TERMINAL_ROW')
            self.buffer+=data
            if len(self.buffer)>MAX_FRAME_BYTES: raise ValueError('N04_WORKER_ROW_BOUND')
        row,self.buffer=self.buffer.split(b'\n',1)
        self.raw.write(row+b'\n'); self.raw.flush(); os.fsync(self.raw.fileno())
        return json.loads(row)

    def sample(self):
        self.child.stdin.write(b'{"op":"sample"}\n'); self.child.stdin.flush()
        result=self.read()
        if result.get('type')!='sample' or result.get('status')!='MEASURED':
            raise RuntimeError('N04_FINANCIAL_SAMPLE_FAIL_RETAINED')
        return result

    def close(self,graceful=True):
        if self.closed: return
        self.closed=True
        try:
            if graceful and self.child.poll() is None:
                self.child.stdin.write(b'{"op":"close"}\n'); self.child.stdin.flush()
                row=self.read()
                if row.get('type')!='closed' or not row.get('source_unchanged'):
                    raise RuntimeError('N04_WORKER_CLOSE_SOURCE_FAILURE')
                if self.child.wait(timeout=10): raise RuntimeError('N04_WORKER_NONZERO_EXIT')
        finally:
            if self.child.poll() is None:
                self.child.terminate()
                try: self.child.wait(timeout=3)
                except subprocess.TimeoutExpired: self.child.kill(); self.child.wait(timeout=3)
            self.child.stdin.close(); self.child.stdout.close(); self.log.close(); self.raw.close(); self.selector.close()


def reduction(rows,baseline,workload):
    left=[r for r in rows if r['arm']==baseline and not r['warmup']]
    right=[r for r in rows if r['arm']=='B2' and not r['warmup']]
    left.sort(key=lambda r:r['repetition']); right.sort(key=lambda r:r['repetition'])
    if len(left)!=20 or len(right)!=20: raise ValueError('N04_INCOMPLETE_MATCHED_SAMPLE_SET')
    fields=['financial_sha256','callbacks','fills','commands','contract_sha256']
    if workload.startswith('wfo_mode'): fields.append('wfo_lineage_sha256')
    missing={f:[i for i,(a,b) in enumerate(zip(left,right,strict=True)) if a.get(f) is None or b.get(f) is None]
             for f in fields}
    differences={f:[i for i,(a,b) in enumerate(zip(left,right,strict=True))
        if a.get(f) is not None and b.get(f) is not None and a[f]!=b[f]] for f in fields}
    if any(differences.values()):
        return dict(gate='HOLD_UNEXPLAINED_FINANCIAL_OR_WORK_DIFFERENCE',differences=differences,
            missing=missing,comparison='B2/'+baseline,registered_pairs=20)
    summary=matched_summary([r['wall_ns']/1e9 for r in left],[r['wall_ns']/1e9 for r in right],
        baseline_rss=[r['peak_rss_bytes'] for r in left],candidate_rss=[r['peak_rss_bytes'] for r in right],
        work_qualified=not any(missing.values()))
    return dict(**summary,comparison='B2/'+baseline,missing=missing,differences=differences)


def run(workload,entry):
    if workload not in WORKLOADS: raise ValueError('N04_REGISTERED_17_ONLY')
    out=LANE/'benchmarks'/workload; out.mkdir(parents=True)
    save(out/'intent.json',dict(workload=workload,arms=ARMS,warmups=3,warm_pairs=20,
        cold_per_arm=5,financial_calls_planned=84,
        benchmark_optimizer_attempts_planned=84*16 if workload.startswith('wfo_mode') else 0,
        cold_scope='fresh_process_start_to_first_sample_includes_fixture_and_evidence',
        warm_scope='public_call_only_fixture_and_evidence_separately_recorded'))
    sessions={}; warm=[]; cold=[]
    try:
        for arm in ARMS: sessions[arm]=Session(arm,workload,out,entry,'warm')
        for repetition in range(-3,20):
            order=ARMS if repetition%2==0 else ARMS[::-1]
            for arm in order:
                row=dict(sessions[arm].sample(),arm=arm,repetition=repetition,warmup=repetition<0)
                save(out/f'warm-{repetition+3:02d}-{arm}.json',row); warm.append(row)
        for session in sessions.values(): session.close()
        sessions.clear()
        for repetition in range(5):
            for arm in (ARMS if repetition%2==0 else ARMS[::-1]):
                session=Session(arm,workload,out,entry,f'cold-{repetition}')
                sessions[arm]=session
                row=dict(session.sample(),arm=arm,repetition=repetition,
                    process_to_sample_seconds=time.perf_counter()-session.started)
                save(out/f'cold-{repetition}-{arm}.json',row); cold.append(row)
                session.close(); del sessions[arm]
        summaries=[reduction(warm,b,workload) for b in ('B0','B1')]
        result=dict(status='MEASURED_NO_UNIVERSAL_SPEEDUP_CLAIM',workload=workload,
            comparisons=summaries,cold_samples=15,warm_samples=60,warmup_calls=9,
            public_call_count=len(warm)+len(cold),
            benchmark_optimizer_attempts=(len(warm)+len(cold))*16 if workload.startswith('wfo_mode') else 0)
        save(out/'result.json',result); print(json.dumps(result,sort_keys=True))
    finally:
        for session in sessions.values(): session.close(graceful=False)


def startup_preflight(entry):
    out=LANE/'startup-preflight'; out.mkdir(parents=True)
    save(out/'intent.json',dict(workloads=WORKLOADS,arms=ARMS,financial_calls=0,
        protocol='READY_THEN_CLOSE_NEVER_SAMPLE',purpose='QUALIFY_ALL_FIXTURES_BEFORE_MEASUREMENT'))
    completed=[]
    for workload in WORKLOADS:
        cell=out/workload; cell.mkdir()
        for arm in ARMS:
            session=Session(arm,workload,cell,entry,'startup')
            try:
                session.close()
                row=dict(workload=workload,arm=arm,status='PASS_ZERO_ACCOUNT_STARTUP',financial_calls=0)
                save(cell/(arm+'-result.json'),row); completed.append(row)
            finally: session.close(graceful=False)
    save(out/'result.json',dict(status='PASS_ZERO_ACCOUNT_STARTUP_ALL_51',rows=completed,
        financial_calls=0,optimizer_proposals=0))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--workload',choices=WORKLOADS,required=True)
    p.add_argument('--entry',type=Path,required=True)
    p.add_argument('--startup-only',action='store_true'); a=p.parse_args()
    if a.startup_only: startup_preflight(a.entry)
    else: run(a.workload,a.entry)
