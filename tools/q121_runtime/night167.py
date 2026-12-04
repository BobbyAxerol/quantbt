"""Owner-approved N04 admission and serial public financial qualification."""
import argparse
import base64
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import sys
import zipfile

from .night_stage import NightStage,ROOT,save
from .qualify import digest

STAGE=NightStage(4,revision=10,started=1794562680,wall_seconds=21600,command_seconds=21600,
    retained_mib=224,scratch_mib=4096,successor_grant='N04_CONTINUATION_LAUNCH_GUARD_SUCCESSOR_20261113')
LANE,SCRATCH=STAGE.lane,STAGE.scratch
QUALIFIED_LANE=STAGE.phase/'night-n04-03'
BASE_LANE=STAGE.phase/'night-n04-02'
BASE_SCRATCH=STAGE.phase/'scratch/night-n04-02'
NATIVE=ROOT/'.maturin/q121-16-5/attempt-001'
BUILD=NATIVE/'fx-native-qualification-01/commands/native-build/receipt.json'
WHEELS=NATIVE/'native-wheel-fx-v1'
TARGET=BASE_SCRATCH/'native'
B0=(
    ('.maturin/release120-20261023/public-core/quantbt_engine-1.2.0-py3-none-any.whl',
     '68331929bbb96a84401ab39632baffb10b8f687f8fa4495a4430347ccf03b659'),
    ('.maturin/release120-20261023/public-native/quantbt_native-0.4.3-cp312-cp312-manylinux_2_17_x86_64.manylinux2014_x86_64.whl',
     '475a7679714f6dca84b1fdd58e2fe137e12c8b976ebf382c7ba5b098028e3bee'))
CELLS=tuple(f'{recipe}-{scope}-{origin}' for recipe in ('ta','carry')
    for scope,origins in (('is',(0,13,27)),('forward',(0,27))) for origin in origins)


def receipt_key(action,cell=None):
    from .night167_worker import WORKLOADS
    if action=='continue-generic' and cell is None: return 'continue-generic-callback'
    if action=='benchmark':
        if cell not in WORKLOADS: raise ValueError('N04_EXPLICIT_WORKLOAD_REQUIRED')
        return 'benchmark-'+cell.replace('_','-')
    if action=='apf-benchmark':
        if cell not in ('B1-384','B1-2048','B2-384','B2-2048'):
            raise ValueError('N04_EXPLICIT_APF_CELL')
        return action+'-'+cell
    if action not in ('measurement-preflight','measurement-architecture','refresh-arms','startup-preflight') or cell is not None:
        raise ValueError('N04_SUCCESSOR_MEASUREMENT_ONLY')
    return action


def extract(path,expected,target):
    if path.is_symlink() or digest(path)!=expected: raise ValueError('N04_EXACT_BASELINE_WHEEL_REQUIRED')
    with zipfile.ZipFile(path) as archive:
        entries=archive.infolist()
        if len({i.filename for i in entries})!=len(entries) or sum(i.file_size for i in entries)>64*1024**2:
            raise ValueError('N04_WHEEL_DUPLICATE_OR_SIZE')
        for info in entries:
            name=Path(info.filename)
            if name.is_absolute() or '..' in name.parts or (info.external_attr>>16)&0o170000==0o120000:
                raise ValueError('N04_UNSAFE_WHEEL_MEMBER')
        members={i.filename:archive.read(i.filename) for i in entries if not i.is_dir()}
        records=[n for n in members if n.endswith('.dist-info/RECORD')]
        if len(records)!=1: raise ValueError('N04_EXACT_WHEEL_RECORD_REQUIRED')
        seen=set()
        for name,hashed,length in csv.reader(io.StringIO(members[records[0]].decode())):
            if name in seen or name not in members: raise ValueError('N04_WHEEL_RECORD_MEMBER')
            seen.add(name)
            if name==records[0]:
                if hashed or length: raise ValueError('N04_RECORD_SELF_DIGEST')
            elif (hashed!='sha256='+base64.urlsafe_b64encode(hashlib.sha256(members[name]).digest()).decode().rstrip('=')
                  or int(length)!=len(members[name])):
                raise ValueError('N04_BASELINE_RECORD_HASH')
        if seen!=set(members): raise ValueError('N04_UNRECORDED_WHEEL_MEMBER')
        for name,data in members.items():
            dest=target/name; dest.parent.mkdir(parents=True,exist_ok=True)
            with dest.open('xb') as stream: stream.write(data)
    return {str((target/n).resolve()):hashlib.sha256(v).hexdigest() for n,v in members.items()}


def files(root):
    return {str(p.resolve()):digest(p) for p in root.rglob('*')
            if p.is_file() and '__pycache__' not in p.parts and p.suffix not in ('.pyc','.pyo')}


def stage():
    from .dust164_candidate import stage as native_stage
    native_stage(BUILD,receipt_path=LANE/'native-candidate.json',target=TARGET,wheel_directory=WHEELS,
        require_output_seal=True,scope='N04_LOCAL_PERFORMANCE_AND_MATURE_WFO')
    baseline=SCRATCH/'baseline'; baseline.mkdir()
    old={}
    for relative,expected in B0: old.update(extract(ROOT/relative,expected,baseline))
    snapshot=SCRATCH/'source-b1/src'
    shutil.copytree(ROOT/'src',snapshot,ignore=shutil.ignore_patterns('__pycache__','*.pyc','*.pyo'))
    native=files(TARGET)
    arms={
        'B0':dict(core_root=str(baseline),native_root=str(baseline),core_version='1.2.0',native_version='0.4.3',files=old),
        'B1':dict(core_root=str(snapshot),native_root=str(TARGET),core_version='1.2.1',native_version='0.4.4',
            files={**files(snapshot),**native}),
        'B2':dict(core_root=str(ROOT/'src'),native_root=str(TARGET),core_version='1.2.1',native_version='0.4.4',
            files={**files(ROOT/'src'),**native})}
    pins={str(ROOT/n):h for n,h in STAGE.pins().items()}
    save(LANE/'arms.json',dict(schema='quantbt.night.n04_arms.v1',arms=arms,pins=pins,
        origin_policy='EXACT_STAGED_ROOTS_NO_FALLBACK',publication='NOT_AUTHORIZED'))
    return dict(status='PASS_STAGED_NO_ACCOUNT',arms=list(arms),financial_calls=0)


def identity():
    from .dust164_candidate import verify_candidate
    candidate=verify_candidate(receipt_path=BASE_LANE/'native-candidate.json',target=TARGET,
        wheel_directory=WHEELS,require_output_seal=True)
    import quantbt
    import _quantbt_native as native
    if (Path(quantbt.__file__).resolve()!=ROOT/'src/quantbt/__init__.py'
            or quantbt.__version__!='1.2.1' or native.__version__!='0.4.4'
            or not Path(native.__file__).resolve().is_relative_to(TARGET)
            or candidate['wheel_sha256']!='e54cdfb1a48be6706f91890d3afc1c1eea70111a2a15faeacbe3ac596a0c16fa'):
        raise ValueError('N04_CURRENT_CORE_NATIVE_ORIGIN_REQUIRED')
    return dict(status='PASS_ZERO_ACCOUNT_IDENTITY',candidate=candidate,
        descriptor=native.q121_boundary_descriptor(),core_origin=quantbt.__file__)


def control(cell):
    import cProfile
    from dataclasses import replace
    import pstats
    from time import perf_counter
    from .wfo163_study import make_endpoint,window
    from .wfo163_study_archive import StudyEvidenceArchive
    from .wfo163_study_reporting import retain_account,save as report_save,values
    from .wfo163_pilot import CONTROLS,LANE as DATA
    from .wfo163_public_market import prepare
    from .wfo163_risk_probe import original_calendar
    from quantbt.wfo_execution import execute_window
    if cell not in (*CELLS,'carry-is-0-opt1'): raise ValueError('N04_UNREGISTERED_CONTROL')
    identity(); recipe,scope,origin=cell.split('-')[:3]; origin=int(origin)
    out=LANE/'controls'/cell; out.mkdir(parents=True)
    started=perf_counter()
    frame,facts,market=prepare(DATA/'market-pack',DATA/'market-facts-review-v3.json',
        DATA/'market-pack/boundary-20240501-host',start=1577836800000,stop=1714521600000)
    prepared=perf_counter(); endpoint=make_endpoint(recipe,'mode4',facts,preserve_undefined_oos=recipe=='carry')
    folds=original_calendar(frame.index); fold=folds[origin]
    index=fold.train_index if scope=='is' else fold.test_index
    params=CONTROLS[recipe][0]
    plan=window(recipe,endpoint,frame,params,index)
    profile=cProfile.Profile() if cell=='carry-is-13' else None
    compiled=perf_counter()
    save(out/'financial-call-intent.json',dict(cell=cell,params=params,scope=scope,origin=origin,
        observed_market_identity=market.identity,financial_attempt=1,optimizer_proposals=0,
        requested_rows=len(index),profiled=profile is not None))
    if profile: profile.enable()
    result=execute_window(replace(endpoint.config.wfo_execution_config,
        report_level='score' if recipe=='carry' else 'minimal'),frame,plan,symbols=['ETHUSDT'])
    if profile: profile.disable()
    executed=perf_counter()
    archive=StudyEvidenceArchive(out/'evidence',maximum_bytes=16*1024**2,codec='xz')
    retain_account(archive,'actual-control',result)
    save(out/'archive.json',archive.manifest())
    report=result.full_report(); reported=perf_counter()
    report_save(out/'metrics.json',values(report))
    if profile:
        profile.dump_stats(str(out/'profile.pstats'))
        with (out/'profile.txt').open('x') as stream:
            pstats.Stats(profile,stream=stream).sort_stats('cumulative').print_stats()
    detail=(dict(metric_status=result.score.status.value,reason=result.score.reason,
        nav=result.nav,fills=result.score.original_fill_count,measurement_identity=result.score.identity)
        if recipe=='carry' else dict(metric_status='LEGACY_INTRABAR',reason=None,
        nav=float(result.equity.iloc[-1]),fills=int(result.metadata['fill_count'])))
    summary=dict(status='PASS_RETAINED_FIXED_CONTROL',cell=cell,params=params,**detail,
        prep_seconds=prepared-started,compile_seconds=compiled-prepared,
        execute_and_reduce_seconds=executed-compiled,archive_and_report_seconds=reported-executed,
        total_seconds=perf_counter()-started,profiled=profile is not None,
        optimizer_proposals=0,financial_attempts=1,original_account_retained=True)
    save(out/'result.json',summary)
    if cell=='carry-is-0-opt1':
        from .night167_perf import compare_control
        save(out/'parity.json',compare_control(result))
    return summary


def worker(action,cell=None):
    lock=(ROOT/'.maturin/q121-runtime-owner.lock').stat()
    inherited=False
    for name in Path('/proc/self/fd').iterdir():
        try: info=os.fstat(int(name.name))
        except OSError: continue
        inherited |= (info.st_dev,info.st_ino)==(lock.st_dev,lock.st_ino)
    if not inherited: raise ValueError('N04_INHERITED_RUNTIME_OWNER_REQUIRED')
    if action=='stage': return stage()
    if action=='identity': return identity()
    if action=='control': return control(cell)
    if action in ('hash-benchmark','refresh-arms','forecast'):
        from .night167_perf import hash_benchmark,refresh_arms,forecast
        return {'hash-benchmark':hash_benchmark,'refresh-arms':refresh_arms,'forecast':forecast}[action]()
    if action=='study':
        if cell not in ('ta','carry'): raise ValueError('N04_REGISTERED_STUDY_ONLY')
        if not (LANE/'study-admission.json').is_file(): raise ValueError('N04_FORECAST_ADMISSION_REQUIRED')
        if cell not in json.loads((LANE/'study-admission.json').read_bytes())['allowed_recipes']:
            raise ValueError('N04_STUDY_NOT_ADMITTED')
        identity()
        from .wfo163_study import run
        result=run(cell,'mode4',LANE/('study-'+cell),preserve_undefined_oos=cell=='carry',custody_root=LANE)
        return dict(status=result['status'],recipe=cell,attempts=result['attempts']['attempts'],support=result['support'])
    raise ValueError('N04_EXPLICIT_WORKER_ACTION_REQUIRED')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('stage','identity','control','study','worker','pure','collect','architecture',
        'perfcollect','perftests','perfarchitecture','hash-benchmark','refresh-arms','forecast','benchmark','apf-benchmark',
        'measurement-preflight','measurement-architecture','startup-preflight','continue-generic'))
    p.add_argument('--cell'); p.add_argument('--worker-action',choices=('stage','identity','control','study','hash-benchmark','refresh-arms','forecast'))
    p.add_argument('--arm',choices=('B1','B2')); p.add_argument('--rows',type=int,choices=(384,2048))
    p.add_argument('--timeout',type=int,default=300)
    a=p.parse_args()
    if a.action=='benchmark' and a.cell=='generic_callback':
        raise ValueError('N04_GENERIC_COLD_CONTINUATION_ONLY_NO_WARM_RERUN')
    if a.action=='worker':
        if a.worker_action!='refresh-arms': raise ValueError('N04_SUCCESSOR_NO_NEW_STUDY_OR_CONTROL')
        print(json.dumps(worker(a.worker_action,a.cell),sort_keys=True,default=str)); return 0
    if a.action not in ('measurement-preflight','measurement-architecture','refresh-arms','continue-generic','benchmark','apf-benchmark'):
        raise ValueError('N04_SUCCESSOR_MEASUREMENT_ONLY')
    dependencies={'stage':('collect','pure','architecture'), 'identity':('perftests','perfarchitecture'),
                  'control':('identity',), 'study':('identity',),
                  'hash-benchmark':('perftests','perfarchitecture','identity'),
                  'refresh-arms':('control-carry-is-0-opt1','measurement-preflight','measurement-architecture'),
                  'forecast':('refresh-arms',),'startup-preflight':('refresh-arms','forecast'),
                  'continue-generic':('refresh-arms','forecast','startup-preflight'),
                  'benchmark':('continue-generic-callback',),
                  'apf-benchmark':('continue-generic-callback',)}
    if a.action=='control' and a.cell=='carry-is-0-opt1':
        dependencies['control']+=('hash-benchmark',)
    for required in dependencies.get(a.action,()):
        reference=QUALIFIED_LANE if required in ('control-carry-is-0-opt1','forecast') else LANE
        if required=='startup-preflight': reference=STAGE.phase/'night-n04-08'
        path=reference/'commands'/required/'receipt.json'
        if not path.is_file() or json.loads(path.read_bytes())['status']!='PASS':
            raise ValueError('N04_DEPENDENCY_GATE_'+required)
    if a.action in ('pure','collect','perfcollect','perftests'):
        cmd=[sys.executable,'-B','-m','pytest','-q','-x','-p','no:cacheprovider',
            'tests/tools/test_night167_statistics.py','tests/tools/test_night167_worker.py',
            'tests/tools/test_night167_custody.py','tests/tools/test_wfo163_study_archive.py']
        if a.action in ('perfcollect','perftests'):
            cmd+=['tests/financial_wfo_q121163/test_request_identity_performance_parity.py',
                  'tests/financial_wfo_q121163/test_metrics.py','tests/tools/test_night167_benchmark.py']
            if a.action=='perftests':
                from .night167_resume import qualified_reuse
                cmd+=qualified_reuse()
        if a.action in ('collect','perfcollect'): cmd.append('--collect-only')
        else: cmd+=['--basetemp',str(SCRATCH/a.action),'--junitxml',str(LANE/(a.action+'-junit.xml'))]
    elif a.action in ('architecture','perfarchitecture','measurement-architecture'): cmd=[sys.executable,'-B','tools/check_module_architecture.py']
    elif a.action=='measurement-preflight':
        cmd=[sys.executable,'-B','-m','pytest','-q','-x','-p','no:cacheprovider',
            'tests/tools/test_night167_apf.py','tests/tools/test_night167_custody.py',
            'tests/tools/test_night167_worker.py',
            'tests/tools/test_night167_benchmark.py',
            'tests/tools/test_night_stage_inventory.py',
            'tests/tools/test_night167_continuation.py',
            '--basetemp',str(SCRATCH/'measurement'),
            '--junitxml',str(LANE/'measurement-junit.xml')]
    elif a.action=='continue-generic':
        cmd=[sys.executable,'-B','-m','tools.q121_runtime.night167_continuation',
            '--entry',str(LANE/'arms-final.json')]
    elif a.action=='startup-preflight':
        cmd=[sys.executable,'-B','-m','tools.q121_runtime.night167_benchmark',
            '--workload','generic_callback','--startup-only','--entry',str(LANE/'arms-final.json')]
    elif a.action=='benchmark':
        from .night167_worker import WORKLOADS
        if a.cell not in WORKLOADS: raise ValueError('N04_EXPLICIT_WORKLOAD_REQUIRED')
        cmd=[sys.executable,'-B','-m','tools.q121_runtime.night167_benchmark',
            '--workload',a.cell,'--entry',str(LANE/'arms-final.json')]
    elif a.action=='apf-benchmark':
        if a.arm is None or a.rows is None: raise ValueError('N04_EXPLICIT_APF_CELL')
        a.cell=a.arm+'-'+str(a.rows)
        cmd=[sys.executable,'-I','-B',str(ROOT/'tools/q121_runtime/night167_apf.py'),
            '--arm',a.arm,'--rows',str(a.rows),'--entry',str(LANE/'arms-final.json'),
            '--out',str(LANE/'apf'/a.cell)]
    else:
        cmd=[sys.executable,'-B','-m','tools.q121_runtime.night167','worker','--worker-action',a.action]
        if a.cell: cmd+=['--cell',a.cell]
    env={'PYTHONPATH':str(TARGET)+':'+str(ROOT/'src')+':'+str(ROOT)} if a.action not in ('stage','collect','pure','architecture','perfcollect','perftests','perfarchitecture') else None
    name=receipt_key(a.action,a.cell)
    result=STAGE.run(name,cmd,timeout=a.timeout,extra_env=env)
    print(json.dumps(result,sort_keys=True)); return int(result['status']!='PASS')


if __name__=='__main__': raise SystemExit(main())
