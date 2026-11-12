"""Finite, fail-stop exact-wheel pilots after authenticated source admission."""
import argparse
import hashlib
import importlib.machinery
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from .campaign164_store import BlobStore, json_bytes, json_object, read_file, require, write_file
from .owner import runtime_owner
from .qualify import owned_rss, scratch_bytes

ROOT=Path(__file__).resolve().parents[2]
PHASE=ROOT/'.maturin/q121-16-5/attempt-001'
CONTEXT=os.environ.get('Q121_ACTUAL_CONTEXT','initial')
require(CONTEXT in ('initial','recovery','valuation'),'REGISTERED_ACTUAL_NATIVE_CONTEXT')
INITIAL=PHASE/'actual-case-execution-01'
RECOVERY=PHASE/'actual-case-recovery-01'
NAME={'initial':INITIAL.name,'recovery':RECOVERY.name,'valuation':'actual-valuation-cold-01'}[CONTEXT]
LANE=PHASE/NAME
SCRATCH=PHASE/'scratch'/NAME
TARGET=SCRATCH/'import'
PRIOR=PHASE/'actual-case-certificate-01'
READ=PHASE/'checkpoint-inventory-read-01'
REG='docs/upgrades/q121-16-5/'+dict(initial='ACTUAL_NATIVE_EXECUTION_REGISTRATION.md',
    recovery='ACTUAL_INPUT_RECOVERY_REGISTRATION.md',valuation='EXPECTED_UNPRICEABLE_COLD_REGISTRATION.md')[CONTEXT]
WHEELS=PHASE/'native-wheel-fx-v1'
BUILD=PHASE/'fx-native-qualification-01/commands/native-build/receipt.json'
CASES=('K01','K02','W0-BASE','W0-COMPETE','W0-GAP','W1-BASE','W1-COMPETE','W1-GAP')
ORDER=('pure','prepare','stage','identity',*CASES)
TESTS=('tests/liquidity_q121165/test_actual_admission.py',
       'tests/liquidity_q121165/test_limited_adapter.py')
if CONTEXT=='recovery': TESTS=('tests/liquidity_q121165/test_actual_recovery.py',)
if CONTEXT=='valuation':
    from .actual165_valuation import ORDER, TESTS


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def load(path): return json_object(path.read_bytes())
def save(path,value): write_file(path.parent,path.name,json_bytes(value))


def resources(enforce=True):
    fs=os.statvfs(ROOT)
    ram=next(int(s.split()[1])*1024 for s in Path('/proc/meminfo').read_text().splitlines() if s.startswith('MemAvailable:'))
    phase=scratch_bytes(PHASE)-scratch_bytes(PHASE/'one-day-source-01/archives')-scratch_bytes(SCRATCH)
    # Existing seven-lane source total plus prior static proof, without packets.
    old=load(PRIOR/'cleanup.json')['resources']['combined_source_proof_bytes']
    allocated=lambda p: p.stat().st_blocks*512 if p.is_file() else 0
    source=old+allocated(LANE/'entry.json')+scratch_bytes(LANE/'pure')
    retained=scratch_bytes(LANE)
    if CONTEXT=='recovery':
        source+=allocated(INITIAL/'entry.json')+scratch_bytes(INITIAL/'pure')
        retained+=scratch_bytes(INITIAL)
    if CONTEXT=='valuation':
        from .actual165_valuation import PRIOR_SOURCE_BYTES
        source=PRIOR_SOURCE_BYTES+allocated(LANE/'entry.json')+scratch_bytes(LANE/'pure')
        retained+=scratch_bytes(INITIAL)+scratch_bytes(RECOVERY)
    good=(fs.f_bavail*fs.f_frsize>=5*1024**3+512*1024**2 and fs.f_favail>=10000
          and ram>=512*1024**2 and scratch_bytes(SCRATCH)<=64*1024**2
          and retained<=40*1024**2 and phase<=96*1024**2 and source<=6*1024**2)
    require(not enforce or good,'ACTUAL_NATIVE_RESOURCE_GUARD')
    return dict(free_bytes=fs.f_bavail*fs.f_frsize,free_inodes=fs.f_favail,available_ram_bytes=ram,
                scratch_bytes=scratch_bytes(SCRATCH),retained_bytes=retained,
                phase_nonraw_bytes=phase,combined_source_proof_bytes=source,limits_passed=good)


def historical():
    return {str(p.relative_to(ROOT)):[s.st_size,s.st_mtime_ns,s.st_ino,s.st_dev]
            for p in PHASE.rglob('*') if p.is_file() and not p.is_relative_to(LANE)
            and not p.is_relative_to(SCRATCH) for s in [p.stat()]}


def verify():
    if CONTEXT=='valuation':
        from .actual165_valuation import verify_successor
        return verify_successor(sys.modules[__name__])
    e=load(LANE/'entry.json')
    if 'base_entry' in e:
        require(sha(ROOT/e['base_entry'])==e['base_entry_sha256'],'ACTUAL_NATIVE_BASE_ENTRY_CHANGED')
        base=load(ROOT/e['base_entry'])
        e['pins']={**base['pins'],**e['pins']}
        e['evidence_pins']={**base['evidence_pins'],**e['evidence_pins']}
    require(all(sha(ROOT/n)==h for n,h in e['pins'].items()),'ACTUAL_NATIVE_SOURCE_CHANGED')
    require(all(sha(ROOT/n)==h for n,h in e['evidence_pins'].items()),'ACTUAL_NATIVE_EVIDENCE_CHANGED')
    require(historical()==e['historical_stats'],'ACTUAL_NATIVE_HISTORY_CHANGED')
    resources(); return e


def seal():
    require(not LANE.exists() and not SCRATCH.exists(),'ACTUAL_NATIVE_EXCLUSIVE_LANE')
    if CONTEXT=='valuation':
        from .actual165_valuation import seal_successor
        return seal_successor(sys.modules[__name__])
    if CONTEXT=='recovery':
        from .actual165_recovery import seal_successor
        return seal_successor(sys.modules[__name__])
    prior=load(PRIOR/'entry.json'); changed={'tools/q121_runtime/limited165/request.py'}
    for n,h in prior['pins'].items():
        raw=subprocess.check_output(['git','show','f3ad7a2:'+n],cwd=ROOT) if n in changed else (ROOT/n).read_bytes()
        require(hashlib.sha256(raw).hexdigest()==h,'ACTUAL_NATIVE_PREDECESSOR_SOURCE')
    names=subprocess.check_output(['git','ls-files','--cached','--others','--exclude-standard','-z','--',
        'src/quantbt','rust','tools/q121_runtime','tests/liquidity_q121165',
        'tools/check_module_architecture.py','contracts/module_ownership.json'],cwd=ROOT).decode().split('\0')
    names += [REG,*prior['pins']]
    pins={n:sha(ROOT/n) for n in sorted(set(names)) if n and (ROOT/n).is_file()}
    evidence=dict(prior['evidence_pins'])
    evidence.update({str(p.relative_to(ROOT)):sha(p) for p in PRIOR.rglob('*') if p.is_file()})
    require(load(PRIOR/'pure/receipt.json')['status']=='PASS' and load(PRIOR/'bounds/receipt.json')['status']=='PASS'
            and load(PRIOR/'cleanup.json')['status']=='PASS','ACTUAL_NATIVE_PRIOR_GATES')
    from .dust164_candidate import build_identity
    build_identity(BUILD,wheel_directory=WHEELS,require_output_seal=True)
    evidence[str(BUILD.relative_to(ROOT))]=sha(BUILD)
    for p in WHEELS.glob('*.whl'): evidence[str(p.relative_to(ROOT))]=sha(p)
    subprocess.run(['git','check-ignore','-q',str(SCRATCH.relative_to(ROOT))],cwd=ROOT,check=True)
    save(LANE/'entry.json',dict(schema='quantbt.q121165.actual_native_entry.v1',baseline='f3ad7a2',
        pins=pins,evidence_pins=evidence,historical_stats=historical(),resources=resources(),
        source_carried_upper_seconds=380.3538833839,total_seconds=2400,
        actual_calls_max=8,old_fx_attempts=45,source_input_read_new_reservation_bytes=16*1024**2,
        prior_expanded_debit=1819312749,expanded_upper_debit=1836089965))
    return dict(status='SEALED_NATIVE_CONDITIONAL',source_pins=len(pins),resources=resources())


def _input_case(store, descriptor):
    from quantbt.contracts._shared import canonical_json
    from .limited165.actual_admission import control_plan, source_admission, restore_descriptor
    from .limited165.request import typed
    control=descriptor['case_id'].startswith('K')
    admission=None if control else source_admission(descriptor['case_id'])
    plan=control_plan(descriptor) if control else admission.verify_descriptor(descriptor)
    envelope=typed(descriptor,control=control,authorization=admission)
    raw=canonical_json(envelope).encode()
    require(plan.preflight()['status']=='DECLARED_WIRE_DOMAIN_FITS','ACTUAL_NATIVE_INPUT_OUTPUT_BOUND')
    refs=store.put_many({'descriptor':(json_bytes(descriptor),'gzip'),'request':(raw,'gzip')})
    require(store.get(refs['request'])==raw and store.get(refs['descriptor'])==json_bytes(descriptor),'ACTUAL_NATIVE_INPUT_ROUNDTRIP')
    restored=restore_descriptor(json_object(store.get(refs['descriptor'])))
    require(canonical_json(typed(restored,control=control,authorization=admission)).encode()==raw,
            'ACTUAL_NATIVE_IMMUTABLE_REQUEST_RECONSTRUCTION')
    return dict(case_id=descriptor['case_id'],refs=refs,request_sha256=hashlib.sha256(raw).hexdigest(),
                descriptor_sha256=hashlib.sha256(json_bytes(descriptor)).hexdigest(),
                capture_plan_sha256=plan.identity,wire=plan.preflight())


def prepare():
    require(CONTEXT!='valuation','VALUATION_NO_PREPARE_OR_DECODE')
    if CONTEXT=='recovery':
        from .actual165_recovery import prepare_recovery
        return prepare_recovery(sys.modules[__name__])
    from .limited165.adapter import lower
    from .limited165.checkpoint_inventory import CheckpointPlan
    from .limited165.checkpoint_reader import decode_checkpoint,decode_bootstrap
    from .limited165.fx_lowering import SOURCE_INVALIDATION_V1
    from .limited165.request import controls
    from .checkpoint165_metadata import _stat
    e=load(LANE/'entry.json'); old=load(READ/'entry.json')
    tasks=load(ROOT/'docs/upgrades/q121-16-5/limited_pilot_task_manifest.json')
    store=BlobStore(LANE/'inputs/blobs',max_store_bytes=12*1024**2)
    rows=[_input_case(store,d) for d in controls(tasks)]
    reservation=dict(schema='quantbt.q121165.execution_input_read_reservation.v1',
        prior_expanded_debit=e['prior_expanded_debit'],reserved_expanded_bytes=16*1024**2,
        upper_debit=e['expanded_upper_debit'],checkpoint_opens_max=2,bootstrap_opens_max=2,no_retry=True)
    save(LANE/'inputs/reservation.json',reservation)
    exact=0
    for i,w in enumerate(old['inventory']['admission']['windows']):
        plan=CheckpointPlan(json_bytes(w['identity']).decode(),json_bytes(w['checkpoint_ref']).decode(),w['source_event_sha256'])
        record=plan.record(); values=[]
        for j,(name,h) in enumerate(((record['checkpoint_path'],record['checkpoint_ref']['encoded_sha256']),
                                    (record['bootstrap_ref']['path'],record['bootstrap_ref']['sha256']))):
            expected=old['inventory']['payload_stat_identities'][name]
            save(LANE/f'inputs/open-intent-{2*i+j}.json',dict(path=name,expected_stat=expected,sha256=h))
            require(_stat(ROOT,name,expected[0])==expected,'ACTUAL_NATIVE_INPUT_STAT')
            p=ROOT/name; raw=read_file(p.parent,p.name,expected[0])
            require(hashlib.sha256(raw).hexdigest()==h and _stat(ROOT,name,expected[0])==expected,'ACTUAL_NATIVE_INPUT_HASH')
            values.append(raw)
            save(LANE/f'inputs/open-complete-{2*i+j}.json',dict(path=name,sha256=h,bytes=len(raw)))
        decoded=decode_checkpoint(values[0],plan); bootstrap=decode_bootstrap(values[1],plan)
        exact+=record['checkpoint_ref']['raw_bytes']
        for case in (c for c in tasks['source_model_cases'] if c['window_id']==record['window_id']):
            d=lower(record['identity']['window'],decoded.rows,case,bootstrap=bootstrap.levels,fx_lowering=SOURCE_INVALIDATION_V1)
            rows.append(_input_case(store,d)); resources()
        del decoded,bootstrap,values
    require(tuple(r['case_id'] for r in rows)==CASES and exact==12367908,'ACTUAL_NATIVE_EXACT_INPUT_ROSTER')
    value=dict(status='PASS',cases=rows,checkpoint_opens=2,bootstrap_opens=2,
               expanded_charge_bytes=exact,cumulative_expanded_debit=e['prior_expanded_debit']+exact,native_calls=0)
    save(LANE/'inputs/manifest.json',value); return value


def identity():
    from .dust164_candidate import verify_candidate
    candidate=verify_candidate(receipt_path=LANE/'candidate.json',target=TARGET,wheel_directory=WHEELS,require_output_seal=True)
    import quantbt
    import _quantbt_native as native
    from .limited165.wire_schema import WHEEL_SHA256
    loaded=[Path(m.__file__).resolve() for n,m in sys.modules.items() if n.startswith('_quantbt_native')
            and getattr(m,'__file__',None) and any(m.__file__.endswith(s) for s in importlib.machinery.EXTENSION_SUFFIXES)]
    require(len(loaded)==1 and loaded[0].is_relative_to(TARGET) and candidate['wheel_sha256']==WHEEL_SHA256
            and sha(loaded[0])==candidate['files'][str(loaded[0].relative_to(TARGET))]
            and Path(quantbt.__file__).resolve()==ROOT/'src/quantbt/__init__.py','ACTUAL_NATIVE_LOADED_ORIGIN')
    descriptor=native.q121_boundary_descriptor()
    require(quantbt.__version__=='1.2.1' and native.__version__=='0.4.4'
            and native.api_version()=='0.4' and native.core_abi_version()=='0.5'
            and native.FINANCIAL_FX_INVALIDATION_SCHEMA_VERSION==1
            and 'financial_fx_invalidation_v1' in descriptor['required_capabilities'],'ACTUAL_NATIVE_HANDSHAKE')
    return dict(status='PASS',core_origin=quantbt.__file__,extension=str(loaded[0]),extension_sha256=sha(loaded[0]),
                wheel_sha256=WHEEL_SHA256,descriptor=descriptor,native_calls=0)


def financial(case_id):
    if CONTEXT=='valuation':
        from .actual165_valuation import financial
        return financial(sys.modules[__name__],case_id)
    from quantbt.contracts._shared import canonical_json
    from .limited165.actual_admission import control_plan,source_admission,restore_descriptor
    from .limited165.request import typed
    from .limited165.native_case import run_case
    from .limited165.wire_schema import WHEEL_SHA256
    from .limited165.packets import RESERVE_BYTES
    manifest=load(LANE/'inputs/manifest.json')
    row=next(r for r in manifest['cases'] if r['case_id']==case_id)
    store_root=ROOT/row.get('blob_store',str((LANE/'inputs/blobs').relative_to(ROOT)))
    require(store_root in {LANE/'inputs/blobs',INITIAL/'inputs/blobs'},'ACTUAL_NATIVE_INPUT_STORE_SCOPE')
    store=BlobStore(store_root); d=restore_descriptor(json_object(store.get(row['refs']['descriptor'])))
    is_control=case_id.startswith('K'); auth=None if is_control else source_admission(case_id)
    plan=control_plan(d) if is_control else auth.verify_descriptor(d)
    request=typed(d,control=is_control,authorization=auth)
    require(plan.identity==row['capture_plan_sha256'] and canonical_json(request).encode()==store.get(row['refs']['request']),
            'ACTUAL_NATIVE_SEALED_REQUEST_OR_CAPTURE_CHANGED')
    r=resources(); require(r['retained_bytes']+RESERVE_BYTES<=40*1024**2
                          and r['phase_nonraw_bytes']+RESERVE_BYTES<=96*1024**2,'ACTUAL_NATIVE_EMERGENCY_RESERVE')
    save(LANE/'commands'/case_id/'packet-reservation.json',dict(bytes=RESERVE_BYTES,case_id=case_id,no_retry=True))
    return run_case(d,request,plan,LANE/'packets'/case_id,WHEEL_SHA256)


def worker(action):
    e=verify()
    if CONTEXT=='valuation':
        from .actual165_valuation import require_predecessors
        require_predecessors(sys.modules[__name__],action)
    from .fxnative165.read_guard import RetainedReadGuard
    allowed=[LANE,SCRATCH,PRIOR,READ,ROOT/'.maturin/q121-16-5/attempt-001/fx-owner-successor-01/synthetic-calls/call-004-result.json']
    if CONTEXT in ('recovery','valuation'): allowed.append(INITIAL)
    if CONTEXT=='valuation': allowed.append(RECOVERY)
    if action=='prepare':
        old=load(READ/'entry.json')
        if CONTEXT=='initial': allowed += [ROOT/n for n in old['inventory']['payload_stat_identities']]
        else:
            from .limited165.checkpoint_inventory import CheckpointPlan
            w=next(w for w in old['inventory']['admission']['windows'] if w['identity']['window']['window_id']=='W1')
            record=CheckpointPlan(json_bytes(w['identity']).decode(),json_bytes(w['checkpoint_ref']).decode(),w['source_event_sha256']).record()
            allowed += [ROOT/record['checkpoint_path'],ROOT/record['bootstrap_ref']['path']]
    cold=action in ('pure','prepare','cold')
    if cold:
        from .cold165.guard import NativeDeny, STATE, audit, forbidden_module
        from .limited165.guard import ExecutionDeny
        require(not any(forbidden_module(n) for n in sys.modules),'ACTUAL_NATIVE_PREPARATION_NATIVE_LOADED')
        sys.meta_path.insert(0,NativeDeny(e['pins'])); sys.addaudithook(audit)
        execution=ExecutionDeny(ROOT).install()
    else:
        allowed += [WHEELS,BUILD.parent]
        if action!='stage': identity()
    io=RetainedReadGuard(ROOT/'.maturin',allowed).install()
    try:
        code=0
        if action=='pure':
            import pytest
            reports=[]
            class Capture:
                def pytest_runtest_logreport(self,report): reports.append(dict(nodeid=report.nodeid,when=report.when,outcome=report.outcome))
            code=int(pytest.main(['-q','-x','-o','addopts=','-p','no:cacheprovider','--basetemp',str(SCRATCH/'pure'),
                                 '--junitxml',str(LANE/'pure/junit.xml'),*TESTS],plugins=[Capture()]))
            code=code or int(any(r['outcome']!='passed' for r in reports))
            violations=None
            if code==0:
                from tools.check_module_architecture import validate_architecture
                violations=validate_architecture(); code=int(bool(violations))
            value=dict(status='PASS' if code==0 else 'FAIL_RETAINED',reports=reports,architecture_violations=violations,native_calls=0)
            if CONTEXT=='valuation':
                from .actual165_valuation import compact_reports
                value.update(compact_reports(reports))
        elif action=='prepare': value=prepare()
        elif action=='cold':
            from .actual165_valuation import cold_saved
            value=cold_saved(sys.modules[__name__])
        elif action=='stage':
            if CONTEXT=='valuation':
                from .actual165_valuation import stage_guard
                stage_guard(sys.modules[__name__])
            from .dust164_candidate import stage
            value=stage(BUILD,receipt_path=LANE/'candidate.json',target=TARGET,wheel_directory=WHEELS,
                        require_output_seal=True,scope='Q121165_LIMITED_SOURCE_NOT_OBSERVED_CALIBRATION_OR_RELEASE')
            value=dict(status='PASS',candidate=value,native_calls=0)
        elif action=='identity': value=identity()
        else: value=financial(action)
        require(not io.denied,'ACTUAL_NATIVE_READ_GUARD')
        if cold:
            require(not any(STATE.values()) and not execution.denied,'ACTUAL_NATIVE_COLD_BOUNDARY')
            value.update(boundary_state=STATE,execution_guard=execution.snapshot())
        save(LANE/('pure' if action=='pure' else 'commands/'+action)/'result.json',value)
        return code
    finally:
        if cold: execution.close()


def run(action):
    e=verify(); index=ORDER.index(action)
    for previous in ORDER[:index]:
        p=LANE/('pure' if previous=='pure' else 'commands/'+previous)/'receipt.json'
        require(load(p)['status']=='PASS','ACTUAL_NATIVE_PRIOR_STAGE_NOT_PASS')
    output=LANE/('pure' if action=='pure' else 'commands/'+action)
    require(not output.exists(),'ACTUAL_NATIVE_NO_RETRY')
    previous=sum(load(p)['seconds'] for p in LANE.rglob('receipt.json'))
    carry=e.get('execution_carried_upper_seconds',0)
    timeout=min(360 if CONTEXT=='recovery' and action=='prepare' else 120,2400-carry-previous-30)
    if action in ('pure','cold'):
        timeout=min(timeout,600-e['source_carried_upper_seconds']-(previous if CONTEXT=='valuation' else 0)-30)
    require(timeout>0,'ACTUAL_NATIVE_TIME_BUDGET')
    SCRATCH.mkdir(exist_ok=True); output.mkdir(parents=True)
    cmd=[sys.executable,'-B','-m','tools.q121_runtime.actual165_execute','worker','--action',action]
    save(output/'intent.json',dict(command=cmd,timeout_seconds=timeout,entry_sha256=sha(LANE/'entry.json')))
    env=dict(os.environ,PYTHONPATH=os.pathsep.join(map(str,(TARGET,ROOT/'src',ROOT))),PYTHONDONTWRITEBYTECODE='1',
        PYTHONNOUSERSITE='1',PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',TMPDIR=str(SCRATCH),OMP_NUM_THREADS='1',
        OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMBA_NUM_THREADS='1',Q121_ACTUAL_CONTEXT=CONTEXT)
    start,peak,error=time.monotonic(),0,None
    cap=512*1024**2 if action in ('pure','prepare','cold') else 2*1024**3
    with runtime_owner(ROOT/'.maturin/q121-runtime-owner.lock',phase='q121165-actual-native',command=cmd,inherit_to_child=True) as owner:
        with (output/'command.log').open('x') as log:
            child=subprocess.Popen(cmd,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True,pass_fds=(owner['lock_fd'],))
            try:
                while child.poll() is None:
                    peak=max(peak,owned_rss(os.getpid())); resources()
                    require(peak<=cap and time.monotonic()-start<=timeout,'ACTUAL_NATIVE_TIME_RSS')
                    time.sleep(.1)
            except BaseException as failure: error=repr(failure)
            finally:
                if child.poll() is None: os.killpg(child.pid,signal.SIGKILL)
                code=child.wait()
        try: verify()
        except BaseException as failure: error=repr(failure)
        value=dict(status='PASS' if code==0 and error is None else 'FAIL_RETAINED',returncode=code,error=error,
            seconds=time.monotonic()-start,peak_owned_rss_bytes=peak,resources=resources(False),log_sha256=sha(output/'command.log'))
        save(output/'receipt.json',value)
    return value


def cleanup():
    import shutil
    from .cleanup import host_owners
    with runtime_owner(ROOT/'.maturin/q121-runtime-owner.lock',phase='q121165-actual-native-cleanup',command=[__file__]):
        e=verify(); before=resources(); pids,busy=host_owners([SCRATCH]); require(not busy,'ACTUAL_NATIVE_BUSY')
        require(not SCRATCH.is_symlink() and SCRATCH.resolve()==SCRATCH,'ACTUAL_NATIVE_SCRATCH_ALIAS')
        subprocess.run(['git','check-ignore','-q',str(SCRATCH.relative_to(ROOT))],cwd=ROOT,check=True)
        protected={str(p.relative_to(ROOT)):sha(p) for p in LANE.rglob('*') if p.is_file()}
        allocated=scratch_bytes(SCRATCH)
        if SCRATCH.exists(): shutil.rmtree(SCRATCH)
        verify(); require(all(sha(ROOT/n)==h for n,h in protected.items()),'ACTUAL_NATIVE_CLEANUP_CUSTODY')
        value=dict(status='PASS',host_pids_checked=pids,busy=busy,source_pins=len(e['pins']),protected_files=len(protected),
            removed_allocated_bytes=allocated,observed_free_delta_bytes=resources()['free_bytes']-before['free_bytes'],resources=resources())
        save(LANE/'cleanup.json',value); return value


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('command',choices=('seal','worker','cleanup',*ORDER))
    p.add_argument('--action',choices=ORDER); args=p.parse_args()
    if args.command=='worker': return worker(args.action)
    value=seal() if args.command=='seal' else cleanup() if args.command=='cleanup' else run(args.command)
    print(json.dumps(value,sort_keys=True));return int(value['status']=='FAIL_RETAINED')


if __name__=='__main__': raise SystemExit(main())
