"""Authenticated case arithmetic and closed output domains, with no native calls."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from .campaign164_store import BlobStore, json_bytes, json_object, require, write_file
from .owner import runtime_owner
from .qualify import owned_rss, scratch_bytes

ROOT = Path(__file__).resolve().parents[2]
PHASE = ROOT / ".maturin/q121-16-5/attempt-001"
LANE = PHASE / "actual-case-certificate-01"
SCRATCH = PHASE / "scratch/actual-case-certificate-01"
PRIOR = PHASE / "checkpoint-inventory-read-01"
REG = "docs/upgrades/q121-16-5/ACTUAL_CASE_CERTIFICATE_REGISTRATION.md"
TARGETS = ("tests/liquidity_q121165/test_actual_counts.py",
           "tests/liquidity_q121165/test_actual_domains.py",
           "tests/liquidity_q121165/test_actual_wire.py",
           "tests/liquidity_q121165/test_actual_cash_only.py",
           "tests/liquidity_q121165/test_actual_source_audit.py")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json_object(path.read_bytes())


def save(path, value):
    write_file(path.parent, path.name, json_bytes(value))


def resources(enforce=True):
    fs = os.statvfs(ROOT)
    ram = next(int(s.split()[1])*1024 for s in Path('/proc/meminfo').read_text().splitlines() if s.startswith('MemAvailable:'))
    phase = scratch_bytes(PHASE)-scratch_bytes(PHASE/'one-day-source-01/archives')-scratch_bytes(SCRATCH)
    retained = scratch_bytes(LANE)
    old = sum(scratch_bytes(PHASE/name) for name in (
        'actual-output-source-01', 'actual-output-dtype-successor-01', 'actual-output-commit-successor-01',
        'checkpoint-inventory-preflight-01', 'checkpoint-schema-successor-01',
        'checkpoint-reader-source-01', 'checkpoint-reader-assertion-successor-01'))
    good = (fs.f_bavail*fs.f_frsize >= 5*1024**3+512*1024**2 and fs.f_favail >= 10000
            and ram >= 512*1024**2 and scratch_bytes(SCRATCH) <= 64*1024**2
            and phase <= 96*1024**2 and old+retained <= 6*1024**2)
    require(not enforce or good, 'ACTUAL_PROOF_RESOURCE_GUARD')
    return dict(free_bytes=fs.f_bavail*fs.f_frsize, free_inodes=fs.f_favail, available_ram_bytes=ram,
                scratch_bytes=scratch_bytes(SCRATCH), retained_bytes=retained,
                combined_source_proof_bytes=old+retained, phase_nonraw_bytes=phase, limits_passed=good)


def historical():
    return {str(p.relative_to(ROOT)): [s.st_size,s.st_mtime_ns,s.st_ino,s.st_dev]
            for p in PHASE.rglob('*') if p.is_file() and not p.is_relative_to(LANE)
            and not p.is_relative_to(SCRATCH) for s in [p.stat()]}


def verify():
    e = load(LANE/'entry.json')
    require(all(sha(ROOT/n)==h for n,h in e['pins'].items()), 'ACTUAL_PROOF_SOURCE_CHANGED')
    require(all(sha(ROOT/n)==h for n,h in e['evidence_pins'].items()), 'ACTUAL_PROOF_EVIDENCE_CHANGED')
    require(historical()==e['historical_stats'], 'ACTUAL_PROOF_HISTORY_CHANGED')
    resources()
    return e


def seal():
    require(not LANE.exists() and not SCRATCH.exists(), 'ACTUAL_PROOF_EXCLUSIVE_LANE')
    old = load(PRIOR/'entry.json')
    # Source-only additions plus the explicit heterogeneous-tuple codec extension.
    changed = {'tools/q121_runtime/limited165/wire_schema.py', 'tools/q121_runtime/limited165/wire_capture.py'}
    for name, expected in old['pins'].items():
        if name not in changed:
            require(sha(ROOT/name)==expected, 'ACTUAL_PROOF_PREDECESSOR_SOURCE')
        else:
            raw = subprocess.check_output(['git','show','44b83d8:'+name], cwd=ROOT)
            require(hashlib.sha256(raw).hexdigest()==expected, 'ACTUAL_PROOF_HISTORICAL_SOURCE')
    names = subprocess.check_output(['git','ls-files','--cached','--others','--exclude-standard','-z','--',
        'src/quantbt','rust','tools/q121_runtime','tests/liquidity_q121165',
        'tools/check_module_architecture.py','contracts/module_ownership.json'],cwd=ROOT).decode().split('\0')
    names += [REG, *old['pins']]
    pins = {n:sha(ROOT/n) for n in sorted(set(names)) if n and (ROOT/n).is_file()}
    evidence = {str(p.relative_to(ROOT)):sha(p) for p in PRIOR.rglob('*') if p.is_file()}
    from .limited165.actual_domains import REFERENCE, REFERENCE_SHA
    require(sha(ROOT/REFERENCE)==REFERENCE_SHA, 'ACTUAL_PROOF_SCHEMA_REFERENCE')
    evidence[REFERENCE]=REFERENCE_SHA
    require(load(PRIOR/'read/receipt.json')['status']=='PASS'
            and load(PRIOR/'cold-inventory.json')['status']=='PASS_INVENTORY_OUTPUT_ROUNDTRIP_ONLY',
            'ACTUAL_PROOF_PRIOR_INVENTORY')
    subprocess.run(['git','check-ignore','-q',str(SCRATCH.relative_to(ROOT))],cwd=ROOT,check=True)
    save(LANE/'entry.json',dict(schema='quantbt.q121165.actual_case_proof_entry.v1',baseline='44b83d8',
        pins=pins,evidence_pins=evidence,historical_stats=historical(),resources=resources(),
        prior_upper_seconds=343.55323033394484,source_total_seconds=600,
        native_authorized_conditionally=True,native_calls=0))
    return dict(status='SEALED_SOURCE_ONLY', source_pins=len(pins), resources=resources())


def bounds():
    from .limited165.actual_counts import derive
    from .limited165.actual_domains import plan_for
    result = load(PRIOR/'read/result.json')
    store = BlobStore(PRIOR/'blobs')
    rows = []
    for row in result['cases']:
        inventory = json_object(store.get(row['inventory_ref']))
        require(inventory['case_id']==row['case_id'], 'ACTUAL_PROOF_CASE_JOIN')
        counts = derive(inventory)
        plan = plan_for(counts, ROOT)
        limits = plan.preflight()
        rows.append(dict(case_id=row['case_id'], descriptor_sha256=inventory['lowered_descriptor_sha256'],
            inventory_sha256=row['inventory_ref']['raw_sha256'],counts=counts.record(),
            capture_plan_sha256=plan.identity,wire=limits,
            status='BOUNDED_DOMAIN_INPUT_BINDING_PENDING' if limits['status']=='DECLARED_WIRE_DOMAIN_FITS'
                   else limits['status'], actual_source_certified=False, native_execution='NOT_RUN'))
    require(len(rows)==6, 'ACTUAL_PROOF_SIX_CASES')
    return dict(status='STATIC_DOMAINS_COMPUTED',cases=rows,native_calls=0,
                native_gate='INPUT_BINDING_EXACT_WHEEL_AND_PREMUTATION_GATES_STILL_REQUIRED')


def worker(action):
    e=verify()
    from .cold165.guard import NativeDeny, STATE, audit, forbidden_module
    from .fxnative165.read_guard import RetainedReadGuard
    from .limited165.guard import ExecutionDeny
    require(not any(forbidden_module(n) for n in sys.modules), 'ACTUAL_PROOF_NATIVE_PRELOADED')
    sys.meta_path.insert(0,NativeDeny(e['pins'])); sys.addaudithook(audit)
    allowed = [LANE,SCRATCH,PRIOR,ROOT/'.maturin/q121-16-5/attempt-001/fx-owner-successor-01/synthetic-calls/call-004-result.json']
    io = RetainedReadGuard(ROOT/'.maturin',allowed).install(); execution=ExecutionDeny(ROOT).install()
    try:
        if action=='pure':
            import pytest
            reports=[]
            class Capture:
                def pytest_runtest_logreport(self,report):
                    reports.append(dict(nodeid=report.nodeid,when=report.when,outcome=report.outcome))
            code=int(pytest.main(['-q','-x','-o','addopts=','-p','no:cacheprovider','--basetemp',str(SCRATCH/'pure'),
                                 '--junitxml',str(LANE/'pure/junit.xml'),*TARGETS],plugins=[Capture()]))
            code=code or int(any(r['outcome']!='passed' for r in reports))
            violations=None
            if code==0:
                from tools.check_module_architecture import validate_architecture
                violations=validate_architecture(); code=int(bool(violations))
            value=dict(status='PASS' if code==0 else 'FAIL_RETAINED',reports=reports,architecture_violations=violations)
        else:
            value=bounds(); code=0
        require(not any(STATE.values()) and not io.denied and not execution.denied
                and not any(forbidden_module(n) for n in sys.modules), 'ACTUAL_PROOF_BOUNDARY')
        value.update(boundary_state=STATE,denied_io=io.denied,execution_guard=execution.snapshot())
        save(LANE/action/'result.json',value)
        return code
    finally:
        execution.close()


def run(action):
    e=verify(); output=LANE/action
    require(not output.exists(), 'ACTUAL_PROOF_NO_RETRY')
    if action=='bounds':
        require(load(LANE/'pure/receipt.json')['status']=='PASS', 'ACTUAL_PROOF_PURE_FIRST')
    previous=sum(load(p)['seconds'] for p in LANE.glob('*/receipt.json'))
    timeout=min(120,600-e['prior_upper_seconds']-previous-30)
    require(timeout>0, 'ACTUAL_PROOF_TIME_ADMISSION')
    SCRATCH.mkdir(exist_ok=True); output.mkdir()
    cmd=[sys.executable,'-B','-m','tools.q121_runtime.actual165_proof','worker','--action',action]
    save(output/'intent.json',dict(command=cmd,timeout_seconds=timeout,entry_sha256=sha(LANE/'entry.json')))
    env=dict(os.environ,PYTHONPATH=str(ROOT/'src')+os.pathsep+str(ROOT),PYTHONDONTWRITEBYTECODE='1',
        PYTHONNOUSERSITE='1',PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',TMPDIR=str(SCRATCH),
        OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMBA_NUM_THREADS='1')
    start,peak,error=time.monotonic(),0,None
    with runtime_owner(ROOT/'.maturin/q121-runtime-owner.lock',phase='q121165-actual-case-proof',command=cmd,inherit_to_child=True) as owner:
        with (output/'command.log').open('x') as log:
            child=subprocess.Popen(cmd,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True,pass_fds=(owner['lock_fd'],))
            try:
                while child.poll() is None:
                    peak=max(peak,owned_rss(os.getpid())); resources()
                    require(peak<=512*1024**2 and time.monotonic()-start<=timeout,'ACTUAL_PROOF_TIME_RSS')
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
    with runtime_owner(ROOT/'.maturin/q121-runtime-owner.lock',phase='q121165-actual-case-cleanup',command=[__file__]):
        e=verify(); before=resources(); pids,busy=host_owners([SCRATCH]); require(not busy,'ACTUAL_PROOF_BUSY')
        require(not SCRATCH.is_symlink() and SCRATCH.resolve()==SCRATCH,'ACTUAL_PROOF_SCRATCH_ALIAS')
        subprocess.run(['git','check-ignore','-q',str(SCRATCH.relative_to(ROOT))],cwd=ROOT,check=True)
        pins={str(p.relative_to(ROOT)):sha(p) for p in LANE.rglob('*') if p.is_file()}
        allocated=scratch_bytes(SCRATCH)
        if SCRATCH.exists(): shutil.rmtree(SCRATCH)
        verify(); require(all(sha(ROOT/n)==h for n,h in pins.items()),'ACTUAL_PROOF_CLEANUP_CUSTODY')
        value=dict(status='PASS',host_pids_checked=pids,busy=busy,source_pins=len(e['pins']),protected_files=len(pins),
            removed_allocated_bytes=allocated,observed_free_delta_bytes=resources()['free_bytes']-before['free_bytes'],resources=resources())
        save(LANE/'cleanup.json',value)
        return value


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('command',choices=('seal','pure','bounds','worker','cleanup'))
    p.add_argument('--action',choices=('pure','bounds')); args=p.parse_args()
    if args.command=='worker': return worker(args.action)
    value=seal() if args.command=='seal' else cleanup() if args.command=='cleanup' else run(args.command)
    print(json.dumps(value,sort_keys=True)); return int(value['status']=='FAIL_RETAINED')


if __name__=='__main__': raise SystemExit(main())
