"""Separately authorized, fail-stop checkpoint inventory; never native execution."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from .campaign164_store import BlobStore, json_bytes, json_object, read_file, require, write_file
from .checkpoint165_metadata import _stat
from .owner import runtime_owner
from .qualify import owned_rss, scratch_bytes

ROOT = Path(__file__).resolve().parents[2]
PHASE = ROOT / ".maturin/q121-16-5/attempt-001"
LANE = PHASE / "checkpoint-inventory-read-01"
SCRATCH = PHASE / "scratch/checkpoint-inventory-read-01"
PRIOR = PHASE / "checkpoint-reader-assertion-successor-01"
FACTS = "docs/upgrades/q121-16-5/checkpoint_reader_assertion_successor_result.json"
FACTS_SHA = "a7526cfe8f06758f0bdf2c749a0f34c3e36175b88061dfcb0228d87d08fca835"
FINAL_SHA = "644abde2b5a2364bdc007a4a1ba7cbcb82a0c1c318af28fdc180c576d213790f"
REG = "docs/upgrades/q121-16-5/CHECKPOINT_INVENTORY_READ_REGISTRATION.md"
TASKS = "docs/upgrades/q121-16-5/limited_pilot_task_manifest.json"
RESERVATION = 16 * 1024**2
PRIOR_DEBIT = 1_806_944_841


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json_object(path.read_bytes())


def save(path, value):
    write_file(path.parent, path.name, json_bytes(value))


def resources(enforce=True):
    disk = os.statvfs(ROOT)
    ram = next(int(r.split()[1])*1024 for r in Path('/proc/meminfo').read_text().splitlines() if r.startswith('MemAvailable:'))
    scratch, retained = scratch_bytes(SCRATCH), scratch_bytes(LANE)
    phase = scratch_bytes(PHASE) - scratch_bytes(PHASE/'one-day-source-01/archives') - scratch
    good = (disk.f_bavail*disk.f_frsize >= 5*1024**3+512*1024**2 and disk.f_favail >= 10_000
            and ram >= 512*1024**2 and scratch <= 64*1024**2 and retained <= 2*1024**2 and phase <= 96*1024**2)
    require(not enforce or good, 'CHECKPOINT_READ_RESOURCE_GUARD')
    return dict(free_bytes=disk.f_bavail*disk.f_frsize, free_inodes=disk.f_favail, available_ram_bytes=ram,
                scratch_bytes=scratch, retained_bytes=retained, phase_nonraw_bytes=phase, limits_passed=good)


def historical():
    return {str(p.relative_to(ROOT)): [s.st_size,s.st_mtime_ns,s.st_ino,s.st_dev] for p in PHASE.rglob('*')
            if p.is_file() and not p.is_relative_to(LANE) and not p.is_relative_to(SCRATCH) for s in [p.stat()]}


def verify():
    e = load(LANE/'entry.json')
    require(all(sha(ROOT/n)==h for n,h in e['pins'].items()), 'CHECKPOINT_READ_SOURCE_CHANGED')
    require(historical()==e['historical_stats'], 'CHECKPOINT_READ_OLD_STAT_CHANGED')
    require(all(sha(ROOT/n)==h for n,h in e['evidence_pins'].items()), 'CHECKPOINT_READ_EVIDENCE_CHANGED')
    for name, ident in e['inventory']['payload_stat_identities'].items():
        require(_stat(ROOT,name,ident[0])==ident, 'CHECKPOINT_READ_PAYLOAD_STAT_CHANGED')
    resources()
    return e


def seal():
    from . import checkpoint165_assertion_context as prior
    start=time.monotonic()
    require(not LANE.exists() and not SCRATCH.exists(), 'CHECKPOINT_READ_EXCLUSIVE_LANE')
    require(sha(ROOT/FACTS)==FACTS_SHA and sha(PRIOR/'final-metadata.json')==FINAL_SHA, 'CHECKPOINT_READ_PRIOR_FACTS')
    f, old = load(ROOT/FACTS), load(PRIOR/'entry.json')
    require(f['status']=='APPROVED_SOURCE_SYNTHETIC_SCOPE_PASS', 'CHECKPOINT_READ_PRIOR_GATE')
    evidence=dict(f['predecessor_evidence_pins']); evidence.update(f['evidence_pins'])
    evidence[str((PRIOR/'final-metadata.json').relative_to(ROOT))]=FINAL_SHA; evidence[FACTS]=FACTS_SHA
    require(all(sha(ROOT/n)==h for n,h in evidence.items()), 'CHECKPOINT_READ_PRIOR_CUSTODY')
    names=subprocess.check_output(['git','ls-files','--cached','--others','--exclude-standard','-z','--',
        'src/quantbt','rust','tools/q121_runtime','tests/liquidity_q121165','tools/check_module_architecture.py',
        'contracts/module_ownership.json','docs/upgrades/q121-16-5/ACTUAL_OUTPUT_SOURCE_REGISTRATION.md'],cwd=ROOT).decode().split('\0')
    names += [*prior.REGISTRATIONS,REG]
    pins={n:sha(ROOT/n) for n in sorted(set(names)) if n and (ROOT/n).is_file()}
    added={REG,'tools/q121_runtime/checkpoint165_read.py','tests/liquidity_q121165/test_checkpoint_read_protocol.py'}
    require(set(pins)-set(old['pins'])==added and all(pins.get(n)==h for n,h in old['pins'].items()),
            'CHECKPOINT_READ_ONLY_REGISTERED_ADDITIONS')
    evidence[TASKS]=sha(ROOT/TASKS)
    subprocess.run(['git','check-ignore','-q',str(SCRATCH.relative_to(ROOT))],cwd=ROOT,check=True)
    entry=dict(schema='quantbt.q121165.checkpoint_read_entry.v1',baseline='1c47124',pins=pins,evidence_pins=evidence,
        historical_stats=historical(),inventory=old['checkpoint_inventory'],resources=resources(),
        actual_decode_authorized=True,native_authorized_conditionally=True,native_gate='HELD_FULL_OUTPUT_NOT_CERTIFIED',
        read_total_seconds=120,source_carried_upper_seconds=f['budget']['total_charged_upper_seconds'],
        preparation_seconds=time.monotonic()-start)
    save(LANE/'entry.json',entry)
    return dict(status='SEALED_DECODE_ONLY_NATIVE_HELD',source_pins=len(pins),resources=resources())


def reserve(output, admission_sha256):
    save(output/'reservation.json',dict(schema='quantbt.q121165.checkpoint_read_reservation.v1',
        admission_sha256=admission_sha256,read_intents_max=2,bootstrap_intents_max=2,
        expanded_reservation_bytes=RESERVATION,prior_expanded_debit=PRIOR_DEBIT,
        cumulative_upper_debit=PRIOR_DEBIT+RESERVATION,no_retry=True))


def read_once(root, output, name, expected_stat, expected_sha, index):
    reservation=load(output/'reservation.json')
    require(reservation['expanded_reservation_bytes']==RESERVATION and type(index) is int and 0 <= index < 4,
            'CHECKPOINT_READ_RESERVATION_REQUIRED')
    require(index==len(tuple(output.glob('open-intent-*.json'))), 'CHECKPOINT_READ_ORDER_OR_NO_RETRY')
    save(output/f'open-intent-{index:04d}.json',dict(path=name,expected_stat=expected_stat,
         sha256=expected_sha,kind='checkpoint' if index%2==0 else 'bootstrap',at_ns=time.time_ns()))
    require(_stat(root,name,expected_stat[0])==expected_stat, 'CHECKPOINT_READ_OPEN_STAT')
    path=root/name
    raw=read_file(path.parent,path.name,expected_stat[0])
    require(_stat(root,name,expected_stat[0])==expected_stat and len(raw)==expected_stat[0]
            and hashlib.sha256(raw).hexdigest()==expected_sha, 'CHECKPOINT_READ_OPEN_IDENTITY')
    save(output/f'open-complete-{index:04d}.json',dict(path=name,bytes=len(raw),sha256=expected_sha))
    return raw


def inventory(e):
    from .limited165.checkpoint_inventory import CheckpointPlan, digest, preflight
    from .limited165.checkpoint_reader import decode_bootstrap, decode_checkpoint
    from .limited165.checkpoint_scan import scan_checkpoint
    plans=tuple(CheckpointPlan(json_bytes(w['identity']).decode(),json_bytes(w['checkpoint_ref']).decode(),
                              w['source_event_sha256']) for w in e['inventory']['admission']['windows'])
    admission=preflight(plans)
    require(digest(admission)==e['inventory']['admission_sha256']
            and admission['future_read']['exact_checkpoint_expanded_bytes']+2 <= RESERVATION,
            'CHECKPOINT_READ_PAIR_IDENTITY_OR_BUDGET')
    tasks=load(ROOT/TASKS)['source_model_cases']
    require(len(tasks)==6 and len({c['case_id'] for c in tasks})==6, 'CHECKPOINT_READ_EXACT_SIX_CASES')
    reserve(LANE,e['inventory']['admission_sha256'])
    decoded=[]
    for i,plan in enumerate(plans):
        record=plan.record(); path=record['checkpoint_path']; boot=record['bootstrap_ref']
        blob=read_once(ROOT,LANE,path,e['inventory']['payload_stat_identities'][path],record['checkpoint_ref']['encoded_sha256'],2*i)
        rows=decode_checkpoint(blob,plan)
        opening=read_once(ROOT,LANE,boot['path'],e['inventory']['payload_stat_identities'][boot['path']],boot['sha256'],2*i+1)
        bootstrap=decode_bootstrap(opening,plan)
        decoded.append((rows,bootstrap))
        save(LANE/f'decode-window-{i}.json',dict(window_id=record['window_id'],rows=len(rows.rows),
            raw_bytes=record['checkpoint_ref']['raw_bytes'],crc_eof_hash_identity='PASS',
            bootstrap_levels=len(bootstrap.levels),bootstrap_missing=bootstrap.missing,individual_ages='UNKNOWN'))
    exact=admission['future_read']['exact_checkpoint_expanded_bytes']
    save(LANE/'decode-complete.json',dict(checkpoint_intents=2,bootstrap_intents=2,exact_expanded_bytes=exact,
        exact_cumulative_debit_if_run_passes=PRIOR_DEBIT+exact,raw_archive_reads=0,native_calls=0))
    store=BlobStore(LANE/'blobs',max_store_bytes=1024**2)
    summaries=[]
    for rows,bootstrap in decoded:
        wid=rows.plan.record()['window_id']
        cases=[c for c in tasks if c['window_id']==wid]
        require(len(cases)==3, 'CHECKPOINT_READ_THREE_CASES_PER_WINDOW')
        for case in cases:
            result=scan_checkpoint(rows,bootstrap,case)
            ref=store.put(json_bytes(result))
            summaries.append(dict(case_id=case['case_id'],inventory_ref=ref,
                retained_keys=result['maximum_lowered_retained_keys_including_tombstones'],
                source_union=result['source_retained_key_union_upper'],groups=result['timestamp_groups'],
                maximum_group_rows=result['maximum_source_rows_per_timestamp'],
                slots_prepared=sum(s['disposition']=='COMMAND_PREPARED_NOT_RUN' for s in result['slots']),
                slots_blocked=sum(s['disposition']=='BLOCKED' for s in result['slots']),
                fill_depth_upper=[a['fill_depth_upper'] for a in result['arrivals']],
                projected_density=result['projected_input_and_command_clock_density_max'],
                first_missing_native_term='shifted_internal_scheduler_fanout',native_status='HELD_NO_FINITE_COMPLETE_OUTPUT_CERTIFICATE'))
            resources()
    return dict(status='CHECKPOINT_INVENTORY_PASS_NATIVE_HELD',cases=summaries,checkpoint_intents=2,
        bootstrap_intents=2,exact_expanded_bytes=exact,cumulative_expanded_debit=PRIOR_DEBIT+exact,
        native_accounts=0,actual_source_certified=False,full_output_bound='UNKNOWN_HOLD')


def worker(action):
    e=verify()
    from .cold165.guard import NativeDeny, STATE, audit, forbidden_module
    from .fxnative165.read_guard import RetainedReadGuard
    from .limited165.guard import ExecutionDeny
    allowed=[LANE,SCRATCH]
    if action=='read': allowed += [ROOT/n for n in e['inventory']['payload_stat_identities']]
    require(not any(forbidden_module(n) for n in sys.modules),'CHECKPOINT_READ_NATIVE_PRELOADED')
    sys.meta_path.insert(0,NativeDeny(e['pins'])); sys.addaudithook(audit)
    io=RetainedReadGuard(ROOT/'.maturin',allowed).install(); execution=ExecutionDeny(ROOT).install()
    try:
        if action=='pure':
            import pytest
            reports=[]
            class Capture:
                def pytest_runtest_logreport(self,report): reports.append(dict(nodeid=report.nodeid,when=report.when,outcome=report.outcome))
            code=int(pytest.main(['-q','-x','-o','addopts=','-p','no:cacheprovider','--basetemp',str(SCRATCH/'pure'),
                '--junitxml',str(LANE/'pure/junit.xml'),'tests/liquidity_q121165/test_checkpoint_read_protocol.py'],plugins=[Capture()]))
            code=code or int(any(r['outcome']!='passed' for r in reports))
            violations=None
            if code==0:
                require(len({r['nodeid'] for r in reports if r['when']=='call'})==11,'CHECKPOINT_READ_EXACT_PURE_ROSTER')
                from tools.check_module_architecture import validate_architecture
                violations=validate_architecture(); code=int(bool(violations))
            result=dict(status='PASS' if code==0 else 'FAIL_RETAINED',reports=reports,architecture_violations=violations)
        else:
            result=inventory(e); code=0
        require(not any(STATE.values()) and not io.denied and not execution.denied
                and not any(forbidden_module(n) for n in sys.modules),'CHECKPOINT_READ_BOUNDARY')
        result.update(boundary_state=STATE,denied_io=io.denied,execution_guard=execution.snapshot())
        save(LANE/action/'result.json',result)
        return code
    finally:
        execution.close()


def run(action):
    e=verify()
    require(not (LANE/action).exists(), 'CHECKPOINT_READ_NO_RETRY')
    if action=='read': require(load(LANE/'pure/receipt.json')['status']=='PASS', 'CHECKPOINT_READ_PURE_FIRST')
    SCRATCH.mkdir(exist_ok=True); output=LANE/action; output.mkdir()
    timeout=60 if action=='pure' else 100  # Reserve20s of the120s real-read grant for custody/cleanup.
    cmd=[sys.executable,'-B','-m','tools.q121_runtime.checkpoint165_read','worker','--action',action]
    save(output/'intent.json',dict(command=cmd,timeout_seconds=timeout,entry_sha256=sha(LANE/'entry.json')))
    env=dict(os.environ,PYTHONPATH=str(ROOT/'src')+os.pathsep+str(ROOT),PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1',
        PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',TMPDIR=str(SCRATCH),OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMBA_NUM_THREADS='1')
    start,peak,error=time.monotonic(),0,None
    with runtime_owner(ROOT/'.maturin/q121-runtime-owner.lock',phase='q121165-checkpoint-read',command=cmd,inherit_to_child=True) as owner:
        with (output/'command.log').open('x') as log:
            child=subprocess.Popen(cmd,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True,pass_fds=(owner['lock_fd'],))
            try:
                while child.poll() is None:
                    peak=max(peak,owned_rss(os.getpid())); resources()
                    require(peak<=512*1024**2 and time.monotonic()-start<=timeout,'CHECKPOINT_READ_TIME_RSS_GUARD')
                    time.sleep(.1)
            except BaseException as failure: error=repr(failure)
            finally:
                if child.poll() is None: os.killpg(child.pid,signal.SIGKILL)
                code=child.wait()
        try: verify()
        except BaseException as failure: error=repr(failure)
        result=dict(status='PASS' if code==0 and error is None else 'FAIL_RETAINED',returncode=code,error=error,
            seconds=time.monotonic()-start,peak_owned_rss_bytes=peak,resources=resources(False),log_sha256=sha(output/'command.log'))
        save(output/'receipt.json',result)
    return result


def cleanup():
    import shutil
    from .cleanup import host_owners
    with runtime_owner(ROOT/'.maturin/q121-runtime-owner.lock',phase='q121165-checkpoint-read-cleanup',command=[__file__]):
        e=verify(); before=resources(); pids,busy=host_owners([SCRATCH]); require(not busy,'CHECKPOINT_READ_BUSY')
        require(not SCRATCH.is_symlink() and SCRATCH.resolve()==SCRATCH,'CHECKPOINT_READ_SCRATCH_ALIAS')
        subprocess.run(['git','check-ignore','-q',str(SCRATCH.relative_to(ROOT))],cwd=ROOT,check=True)
        pins={str(p.relative_to(ROOT)):sha(p) for p in LANE.rglob('*') if p.is_file()}
        allocated=scratch_bytes(SCRATCH)
        if SCRATCH.exists(): shutil.rmtree(SCRATCH)
        verify(); require(all(sha(ROOT/n)==h for n,h in pins.items()),'CHECKPOINT_READ_CLEANUP_CUSTODY')
        value=dict(status='PASS',host_pids_checked=pids,busy=busy,source_pins=len(e['pins']),protected_files=len(pins),
            removed_allocated_bytes=allocated,observed_free_delta_bytes=resources()['free_bytes']-before['free_bytes'],resources=resources())
        save(LANE/'cleanup.json',value)
        return value


def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('command',choices=('seal','pure','read','worker','cleanup'))
    parser.add_argument('--action',choices=('pure','read')); args=parser.parse_args()
    if args.command=='worker': return worker(args.action)
    value=seal() if args.command=='seal' else cleanup() if args.command=='cleanup' else run(args.command)
    print(json.dumps(value,sort_keys=True)); return int(value['status']=='FAIL_RETAINED')


if __name__=='__main__': raise SystemExit(main())
