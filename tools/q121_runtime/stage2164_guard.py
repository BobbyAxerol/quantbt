"""Serial code/pure qualification; no native import, restore or finance role."""
import argparse
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

from . import qualify as q
from . import spot164_native_guard as shared
from .owner import runtime_owner

ROOT=q.ROOT
PARENT=ROOT/".maturin/q121-16-4/attempt-001"
LANE=PARENT/"stage2-pure"
SCRATCH=PARENT/"scratch/stage2-pure-pytest"
ADMISSION=ROOT/"docs/upgrades/q121-16-4/stage2_pure_admission.json"
PROPOSAL=ROOT/"docs/upgrades/q121-16-4/STAGE2_PURE_PROPOSAL.md"
INVENTORY=ROOT/"docs/upgrades/q121-16-4/STAGE2_PURE_INVENTORY.md"
ROLES=("tests","preflight")
CHILD_MODULE="tools.q121_runtime.stage2164_pure"
OWNER_ENV="Q121_STAGE2_PURE_OWNER"
PREFLIGHT_PASS="PASS_STAGE2_PURE_REQUEST_SOURCE_ORACLE_PACKET"
LIMITS=dict(maximum_total_seconds=600,maximum_workers=1,numeric_threads=1,
    maximum_rss_bytes=2*1024**3,maximum_scratch_bytes=64*1024**2,
    maximum_entire_phase_retained_bytes=128*1024**2,incremental_retained_forecast_bytes=16*1024**2)


def validate_grant(grant):
    if (grant.get("schema")!="quantbt.q121164.stage2_pure_admission.v1"
            or grant.get("status")!="OWNER_APPROVED_CODE_AND_PURE_GATES_ONLY"
            or grant.get("families")!=["stat_arb_pair","cross_exchange"]
            or grant.get("allowed_roles")!=list(ROLES)
            or grant.get("evidence_root")!=str(LANE.relative_to(ROOT))
            or grant.get("scratch_roots")!=[str(SCRATCH.relative_to(ROOT))]):
        raise ValueError("explicit Stage2 owner grant and exact scope required")
    for key,cap in LIMITS.items():
        if type(grant.get(key)) is not int or not 0<grant[key]<=cap:
            raise ValueError("unapproved pure ceiling: "+key)
    for key in ("maximum_native_sessions","maximum_native_restorations","maximum_network_requests","maximum_builds"):
        if type(grant.get(key)) is not int or grant[key]!=0:
            raise ValueError("zero native/restore/network/build operations required")
    for key,floor in (("minimum_disk_reserve_bytes",5*1024**3),
        ("incremental_peak_forecast_bytes",512*1024**2),("minimum_available_ram_bytes",512*1024**2),
        ("minimum_free_inodes",10000)):
        if type(grant.get(key)) is not int or grant[key]<floor:
            raise ValueError("unapproved pure resource floor: "+key)
    return grant


def roster():
    paths=sorted((ROOT/"tests/tools").glob("test_stage2164_*.py"))
    if not paths or any(shared.safe_path(p)!=p or not p.is_file() for p in paths):
        raise ValueError("nonempty frozen Stage2 roster required")
    return [str(p.relative_to(ROOT)) for p in paths]


def source_pins():
    pins=shared.source_pins()
    pins.update({str(p.relative_to(ROOT)):q.digest(shared.safe_path(p)) for p in (ADMISSION,PROPOSAL,INVENTORY)})
    return pins


def custody():
    result=shared.financial_custody()
    grant=shared.read_json(ROOT/"docs/upgrades/q121-16-4/stage1_band_admission.json")
    shared.rounds.validate_round_grant(grant)
    result["original-stage1"]=grant["protected_original_pins"]
    completed=PARENT/"stage1-native-bands-v2"
    paths=sorted((completed/"native-session-intents").glob("*.json"))
    if [p.name for p in paths]!=[f"{i:02}.json" for i in range(1,9)]:
        raise ValueError("eight previous successor intents must remain intact")
    result["successor-intents"]={str(p.relative_to(ROOT)):q.digest(shared.safe_path(p)) for p in paths}
    cold_path=completed/"commands/readback-01/cold.json"
    cold=shared.read_json(cold_path)
    receipt=shared.read_json(cold_path.with_name("receipt.json"))
    if (cold.get("status")!=shared.READBACK_PASS or receipt.get("status")!="PASS"
            or receipt.get("output_sha256",{}).get("cold.json")!=q.digest(cold_path)):
        raise ValueError("passing predecessor cold receipt required")
    if any(q.digest(shared.safe_path(ROOT/n))!=sha for n,sha in cold["pins"].items()):
        raise ValueError("predecessor full packet custody changed")
    result["successor-output"]=cold["pins"]|{str(cold_path.relative_to(ROOT)):q.digest(cold_path)}
    stage=(PARENT/"scratch/observation-v2-import",ROOT/".maturin/q121-16-3/attempt-001/scratch/native-import-v5")
    if any(p.exists() or p.is_symlink() for p in stage):
        raise ValueError("native staging must remain absent")
    return result


def history():
    records=[]
    folder=LANE/"commands"
    for out in sorted(folder.iterdir()) if folder.exists() else ():
        entry=shared.read_json(out/"entry.json");receipt=shared.read_json(out/"receipt.json")
        cost=receipt.get("wall_seconds")
        if (entry.get("role") not in ROLES or receipt.get("status") not in ("PASS","FAIL_RETAINED")
                or receipt.get("entry_sha256")!=q.digest(out/"entry.json")
                or type(cost) not in (int,float) or not math.isfinite(cost) or cost<0):
            raise ValueError("unknown prior pure work/cost; no reset")
        records.append((out,entry,receipt))
    return records


def used_seconds():
    costs=[r["wall_seconds"] for p,e,r in history()]
    for prefix in ("cleanup-", "readback-", "docs-final-"):
        for folder in sorted(LANE.glob(prefix+'*')):
            receipt=shared.read_json(folder/'receipt.json')
            for key in ('seconds','read_only_diagnostic_seconds'):
                value=receipt.get(key,0) if key!='seconds' else receipt.get(key)
                if type(value) not in (int,float) or not math.isfinite(value) or value<0:
                    raise ValueError("unknown terminal pure cost")
                costs.append(value)
    return math.fsum(costs)


def resources(grant,forecast=False):
    shared.safe_path(SCRATCH)
    fs=os.statvfs(ROOT)
    ram=next(int(r.split()[1])*1024 for r in Path('/proc/meminfo').read_text().splitlines() if r.startswith('MemAvailable:'))
    result=dict(free_bytes=fs.f_bavail*fs.f_frsize,free_inodes=fs.f_favail,available_ram_bytes=ram,
        scratch_bytes=q.scratch_bytes(SCRATCH),retained_bytes=q.retained_bytes(PARENT),tree_rss_bytes=q.owned_rss(os.getpid()))
    if (result['free_bytes']<grant['minimum_disk_reserve_bytes']+grant['incremental_peak_forecast_bytes']
        or result['free_inodes']<grant['minimum_free_inodes'] or ram<grant['minimum_available_ram_bytes']
        or result['scratch_bytes']>grant['maximum_scratch_bytes'] or result['tree_rss_bytes']>grant['maximum_rss_bytes']
        or result['retained_bytes']+(grant['incremental_retained_forecast_bytes'] if forecast else 0)>grant['maximum_entire_phase_retained_bytes']):
        raise ValueError("pure resource gate: "+json.dumps(result,sort_keys=True))
    return result


def environment():
    env={k:v for k,v in os.environ.items() if not k.startswith(("PYTHON","PYTEST_","Q121_","QUANTBT_"))}
    env.update(PYTHONPATH=str(ROOT/"src"),PYTHONDONTWRITEBYTECODE="1",PYTHONNOUSERSITE="1",
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
        TMPDIR=str(SCRATCH),TMP=str(SCRATCH),TEMP=str(SCRATCH),NUMBA_CACHE_DIR=str(SCRATCH/"numba"),
        MPLCONFIGDIR=str(SCRATCH/"matplotlib"),HYPOTHESIS_STORAGE_DIRECTORY=str(SCRATCH/"hypothesis"))
    env.update({k:"1" for k in ("OMP_NUM_THREADS","OMP_THREAD_LIMIT","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS",
        "NUMBA_NUM_THREADS","NUMEXPR_NUM_THREADS","ARROW_NUM_THREADS","RAYON_NUM_THREADS","RUST_TEST_THREADS")})
    env[OWNER_ENV]="APPROVED_SERIAL_GUARD"
    return env


def verify_output(role,out):
    boundary=shared.read_json(out/"boundary.json")
    if boundary.get("status")!="PASS_PURE_BOUNDARY" or boundary.get("violation_count")!=0:
        raise ValueError("sticky pure boundary did not pass")
    name="junit.xml" if role=="tests" else "gate.json"
    if role=="tests":
        suites=list(ET.parse(out/name).getroot().iter('testsuite'))
        if not suites or sum(int(s.get('tests','0')) for s in suites)==0 or any(int(s.get(k,'0')) for s in suites for k in ('failures','errors','skipped')):
            raise ValueError("all pure tests must actually pass without skips")
    elif shared.read_json(out/name).get('status')!=PREFLIGHT_PASS:
        raise ValueError("pure request gate did not pass")
    return {n:q.digest(shared.safe_path(out/n)) for n in ('boundary.json',name)}


def run(args,lock_fd):
    started=time.monotonic();grant=validate_grant(shared.read_json(ADMISSION));prior=used_seconds();records=history()
    initial=resources(grant,forecast=not records);pins=source_pins();old=custody();tests=roster()
    if prior>=grant['maximum_total_seconds']:
        raise ValueError("pure budget exhausted")
    if args.role=='preflight':
        candidates=[(p,e,r) for p,e,r in records if e['role']=='tests']
        if not candidates:
            raise ValueError("passing same-source pure tests required")
        p,e,r=candidates[-1]
        if r['status']!='PASS' or shared.read_json(p/'source-pins.json')!=pins or verify_output('tests',p)!=r.get('outputs'):
            raise ValueError("latest same-source tests required, not an older green run")
    out=LANE/'commands'/args.name;shared.safe_path(out).mkdir(parents=True,exist_ok=False)
    command=[shared.PYTHON,'-B','-s','-m',CHILD_MODULE,'--entry',str(out/'entry.json')]
    entry=dict(role=args.role,command=command,test_roster=tests,prior_seconds=prior,admission_sha256=q.digest(ADMISSION),
        initial_resources=initial,financial_execution='NOT_AUTHORIZED')
    q.save(out/'entry.json',entry);q.save(out/'source-pins.json',pins);q.save(out/'custody.json',old)
    child=None;code=None;reason=None;peak=initial['tree_rss_bytes'];scratch=initial['scratch_bytes'];terminal={};outputs={}
    try:
        SCRATCH.mkdir(parents=True,exist_ok=True)
        with (out/'command.log').open('x') as log:
            child=subprocess.Popen(command,cwd=ROOT,env=environment(),stdout=log,stderr=subprocess.STDOUT,start_new_session=True,pass_fds=(lock_fd,))
            try:
                while child.poll() is None:
                    snap=resources(grant);peak=max(peak,snap['tree_rss_bytes']);scratch=max(scratch,snap['scratch_bytes'])
                    if prior+time.monotonic()-started>=grant['maximum_total_seconds']:
                        raise ValueError("aggregate pure budget guard")
                    time.sleep(.1)
            finally:
                code=shared.stop_child(child)
        if code!=0:
            raise ValueError("pure child failed; retain evidence")
        outputs=verify_output(args.role,out)
    except BaseException as exc:
        if child is not None:code=shared.stop_child(child)
        reason=type(exc).__name__+':'+str(exc)
    checks={}
    for key,check in (("source_unchanged",lambda:source_pins()==pins),
        ("financial_custody_unchanged",lambda:custody()==old),("roster_unchanged",lambda:roster()==tests)):
        try: checks[key]=check()
        except Exception as exc:
            checks[key]=False
            reason=reason or key+":"+type(exc).__name__+":"+str(exc)
    try:terminal=resources(grant)
    except ValueError as exc:reason=reason or str(exc)
    elapsed=time.monotonic()-started
    if prior+elapsed>grant['maximum_total_seconds']:reason=reason or 'aggregate pure budget exceeded'
    receipt=dict(status='PASS' if code==0 and reason is None and all(checks.values()) else 'FAIL_RETAINED',
        exit_code=code,stop_reason=reason,wall_seconds=elapsed,aggregate_seconds=prior+elapsed,**checks,
        outputs=outputs,entry_sha256=q.digest(out/'entry.json'),source_pins_sha256=q.digest(out/'source-pins.json'),
        custody_sha256=q.digest(out/'custody.json'),log_sha256=q.digest(out/'command.log'),peak_tree_rss_bytes=peak,
        peak_scratch_bytes=scratch,terminal=terminal,new_native_sessions=0,native_restorations=0,builds=0,network_requests=0,
        publication='NOT_AUTHORIZED')
    q.save(out/'receipt.json',receipt);print(json.dumps(receipt,sort_keys=True))
    return 0 if receipt['status']=='PASS' else 1


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--name',required=True);parser.add_argument('--role',choices=ROLES,required=True)
    args=parser.parse_args()
    if not args.name.isascii() or not args.name.replace('-','').isalnum():raise ValueError('safe fresh command name required')
    def interrupted(_number,_frame):raise InterruptedError('pure owner interrupted')
    previous=signal.signal(signal.SIGTERM,interrupted)
    try:
        with runtime_owner(ROOT/'.maturin/q121-runtime-owner.lock',phase='q121-16-4-stage2-pure',command=sys.argv,inherit_to_child=True) as owner:
            return run(args,owner['lock_fd'])
    finally:signal.signal(signal.SIGTERM,previous)


if __name__=='__main__':raise SystemExit(main())
