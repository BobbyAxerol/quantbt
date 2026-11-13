"""Serial alternating public workload measurements on sealed N04 arms."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import selectors
import subprocess
import sys
import time

from .night167 import LANE,ROOT,STAGE
from .night167_statistics import matched_summary
from .night167_worker import WORKLOADS,MAX_FRAME_BYTES,SCHEMA,identity_hash,parse_json,pin_map,sha256
from .night_stage import save

ARMS=('B0','B1','B2')
STARTUP_REUSE_LANE=STAGE.phase/'night-n04-06'
RECOVERY_CHANGED_PINS=(
    'tools/q121_runtime/night_stage.py','tools/q121_runtime/night167.py',
    'tools/q121_runtime/night167_benchmark.py','tests/tools/test_night167_benchmark.py')
RECOVERY_ADDED_PINS=(
    'tests/tools/test_night_stage_inventory.py',
    'docs/upgrades/q121-16/SCRATCH_INVENTORY_RECOVERY_2026_11_13.md')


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


def startup_reuse(entry):
    """Re-audit the exact lane06 witnesses without importing either arm."""
    source=STARTUP_REUSE_LANE
    old_path=source/'arms-final.json'
    def read(path):
        if path.is_symlink() or not path.is_file() or path.resolve()!=path:
            raise ValueError('N04_STARTUP_REUSE_REGULAR_CANONICAL_FILE')
        return path.read_bytes()
    old_raw=read(old_path); new_raw=read(entry)
    old=parse_json(old_raw); new=parse_json(new_raw)
    if (not isinstance(old,dict) or not isinstance(new,dict)
            or not {'arms','pins'}<=old.keys() or not {'arms','pins'}<=new.keys()
            or {k:v for k,v in old.items() if k!='pins'}!={k:v for k,v in new.items() if k!='pins'}
            or not isinstance(old['arms'],dict) or set(old['arms'])!=set(ARMS)):
        raise ValueError('N04_STARTUP_REUSE_ARM_IDENTITY_CHANGED')
    old_pins=pin_map(old['pins']); new_pins=pin_map(new['pins'])
    changed={str(ROOT/name) for name in RECOVERY_CHANGED_PINS}
    added={str(ROOT/name) for name in RECOVERY_ADDED_PINS}
    delta={name for name in old_pins.keys()|new_pins.keys() if old_pins.get(name)!=new_pins.get(name)}
    if (old_pins.keys()-new_pins.keys() or new_pins.keys()-old_pins.keys()-added
            or delta-changed-added or (delta & added & old_pins.keys())):
        raise ValueError('N04_STARTUP_REUSE_UNAPPROVED_PIN_DELTA')
    current=dict(new_pins)
    for selected in new['arms'].values():
        if not isinstance(selected,dict) or not {'core_root','native_root','core_version','native_version','files'}<=selected.keys():
            raise ValueError('N04_STARTUP_REUSE_ARM_IDENTITY_REQUIRED')
        for name,expected in pin_map(selected['files']).items():
            if name in current and current[name]!=expected:
                raise ValueError('N04_STARTUP_REUSE_CONFLICTING_PIN')
            current[name]=expected
    if any(sha256(name)!=expected for name,expected in current.items()):
        raise ValueError('N04_STARTUP_REUSE_CURRENT_SOURCE_CHANGED')
    old_sha=hashlib.sha256(old_raw).hexdigest()
    old_verified_pins=dict(old_pins)
    for selected in old['arms'].values(): old_verified_pins.update(selected['files'])
    reused={}
    for workload in WORKLOADS:
        for arm in ARMS:
            cell=source/'startup-preflight'/workload
            result_path=cell/(arm+'-result.json'); protocol_path=cell/(arm+'-startup.jsonl')
            if workload=='plot_report':
                if result_path.exists() or result_path.is_symlink() or protocol_path.is_symlink() or (protocol_path.exists() and read(protocol_path)):
                    raise ValueError('N04_STARTUP_REUSE_UNEXPECTED_PLOT_EVIDENCE')
                continue
            result_raw=read(result_path); row=parse_json(result_raw)
            expected=dict(workload=workload,arm=arm,status='PASS_ZERO_ACCOUNT_STARTUP',financial_calls=0)
            if row!=expected or type(row.get('financial_calls')) is not int:
                raise ValueError('N04_STARTUP_REUSE_EXACT_ZERO_ACCOUNT_RESULT')
            protocol=read(protocol_path); lines=protocol.splitlines(keepends=True)
            if len(lines)!=2 or any(len(line)>MAX_FRAME_BYTES for line in lines):
                raise ValueError('N04_STARTUP_REUSE_READY_CLOSED_ONLY')
            ready,closed=(parse_json(line) for line in lines)
            base=dict(schema=SCHEMA,arm=arm,workload=workload)
            if (not isinstance(ready,dict) or not isinstance(closed,dict)
                    or any(ready.get(k)!=v or closed.get(k)!=v for k,v in base.items())
                    or ready.get('type')!='ready' or ready.get('status')!='READY'
                    or closed!={**base,'type':'closed','status':'CLOSED','source_unchanged':True,
                                'entry_sha256':old_sha,'samples':0}
                    or closed.get('source_unchanged') is not True
                    or type(closed.get('samples')) is not int):
                raise ValueError('N04_STARTUP_REUSE_INVALID_ZERO_SAMPLE_PROTOCOL')
            identity=ready.get('identity'); selected=old['arms'][arm]
            required=dict(arm=arm,entry_path=str(old_path),entry_sha256=old_sha,
                artifact_sha256=identity_hash(selected),pins_sha256=identity_hash(old_verified_pins),
                core_root=str(Path(selected['core_root'])/'quantbt'),
                native_root=str(Path(selected['native_root'])/'_quantbt_native'),
                core_version=selected['core_version'],native_version=selected['native_version'])
            if not isinstance(identity,dict) or any(identity.get(k)!=v for k,v in required.items()):
                raise ValueError('N04_STARTUP_REUSE_READY_PROVENANCE_MISMATCH')
            for field,root in (('core_import','core_root'),('native_import','native_root')):
                name=identity.get(field)
                if not isinstance(name,str) or name not in selected['files'] or not Path(name).is_relative_to(required[root]):
                    raise ValueError('N04_STARTUP_REUSE_IMPORT_PROVENANCE_MISMATCH')
            provenance=dict(source_lane=str(source),entry_path=str(old_path),entry_sha256=old_sha,
                result_path=str(result_path),result_sha256=hashlib.sha256(result_raw).hexdigest(),
                protocol_path=str(protocol_path),protocol_sha256=hashlib.sha256(protocol).hexdigest(),
                ready=dict(path=str(protocol_path),line=1,sha256=hashlib.sha256(lines[0]).hexdigest()),
                closed=dict(path=str(protocol_path),line=2,sha256=hashlib.sha256(lines[1]).hexdigest()),
                allowed_pin_delta=sorted(delta))
            reused[workload,arm]=dict(row,startup_reuse=provenance)
    return reused


def startup_preflight(entry):
    reused=startup_reuse(entry)
    out=LANE/'startup-preflight'; out.mkdir(parents=True)
    save(out/'intent.json',dict(workloads=WORKLOADS,arms=ARMS,financial_calls=0,
        reused_startups=len(reused),new_startups=len(WORKLOADS)*len(ARMS)-len(reused),
        protocol='READY_THEN_CLOSE_NEVER_SAMPLE',purpose='QUALIFY_ALL_FIXTURES_BEFORE_MEASUREMENT'))
    completed=[]
    for workload in WORKLOADS:
        cell=out/workload; cell.mkdir()
        for arm in ARMS:
            if (workload,arm) in reused:
                row=reused[workload,arm]
                save(cell/(arm+'-result.json'),row); completed.append(row)
                continue
            session=Session(arm,workload,cell,entry,'startup')
            try:
                session.close()
                row=dict(workload=workload,arm=arm,status='PASS_ZERO_ACCOUNT_STARTUP',financial_calls=0)
                save(cell/(arm+'-result.json'),row); completed.append(row)
            finally: session.close(graceful=False)
    save(out/'result.json',dict(status='PASS_ZERO_ACCOUNT_STARTUP_ALL_51',rows=completed,
        reused_startups=len(reused),new_startups=len(completed)-len(reused),
        financial_calls=0,optimizer_proposals=0))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--workload',choices=WORKLOADS,required=True)
    p.add_argument('--entry',type=Path,required=True)
    p.add_argument('--startup-only',action='store_true'); a=p.parse_args()
    if a.startup_only: startup_preflight(a.entry)
    else: run(a.workload,a.entry)
