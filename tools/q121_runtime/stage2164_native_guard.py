"""Stage 2 configuration of the existing serial native owner; no engine here.

Importing this module does not configure or execute its shared owner. Only the
CLI binds its separate lane/grant/hooks before entering the single-owner lock.
Fresh preparation/finance children keep the original Stage 1 globals untouched.
"""
import argparse
import os
from pathlib import Path
import signal
import sys
import time

from . import qualify as q
from . import spot164_native_guard as shared
from .owner import runtime_owner

ROOT=q.ROOT
PARENT=ROOT/'.maturin/q121-16-4/attempt-001'
LANE=PARENT/'stage2-native'
SCRATCH=PARENT/'scratch/stage2-native-pytest'
TARGET=PARENT/'scratch/observation-v2-import'
ADMISSION=ROOT/'docs/upgrades/q121-16-4/stage2_native_admission.json'
INVENTORY=ROOT/'docs/upgrades/q121-16-4/STAGE2_NATIVE_INVENTORY.md'
PROPOSAL=ROOT/'docs/upgrades/q121-16-4/STAGE2_NATIVE_ADMISSION.md'
FAMILIES=('stat_arb_pair','cross_exchange')
SCENARIOS=('base','adverse')
FACADES=('family','generic')
ROLES=('tests','preflight','restore','finance','readback')
FINANCE_PASS='PASS_BOUNDED_STAGE2_PILOT'
PREFLIGHT_PASS='PASS_STAGE2_NATIVE_PREPARATION'
READBACK_PASS='PASS_EIGHT_STAGE2_NATIVE_READBACK'
LIMITS=dict(maximum_native_sessions=8,maximum_run_seconds=120,maximum_total_seconds=1200,
    maximum_rss_bytes=2*1024**3,maximum_scratch_bytes=64*1024**2,
    maximum_entire_phase_retained_bytes=128*1024**2,target_retained_bytes=128*1024**2,
    incremental_retained_forecast_bytes=48*1024**2)
_SOURCE=shared.source_pins
_CUSTODY=shared.financial_custody
_ENVIRONMENT=shared.environment
_OLD_ADMISSION=shared.ADMISSION
_FINANCE_COMMAND=shared.finance_command_accepted


def validate_grant(grant):
    if (grant.get('schema')!='quantbt.q121164.stage2_native_admission.v1'
        or grant.get('status')!='OWNER_APPROVED_PREPARATION_THEN_EIGHT_IF_GATES_PASS'):
        raise ValueError('explicit Stage2 native grant required')
    for name,ceiling in LIMITS.items():
        if type(grant.get(name)) is not int or not 0<grant[name]<=ceiling:raise ValueError('unapproved ceiling: '+name)
    for name,value in (('maximum_workers',1),('numeric_threads',1),('maximum_network_requests',0),('maximum_builds',0)):
        if type(grant.get(name)) is not int or grant[name]!=value:raise ValueError('serial/no-network/no-build grant required')
    for name,floor in (('minimum_disk_reserve_bytes',5*1024**3),('incremental_peak_forecast_bytes',512*1024**2),
                       ('minimum_available_ram_bytes',512*1024**2),('minimum_free_inodes',10000)):
        if type(grant.get(name)) is not int or grant[name]<floor:raise ValueError('unapproved floor: '+name)
    expected=dict(families=list(FAMILIES),scenarios=list(SCENARIOS),facades=list(FACADES),allowed_roles=list(ROLES),
        evidence_root=str(LANE.relative_to(ROOT)),scratch_roots=[str(p.relative_to(ROOT)) for p in (SCRATCH,TARGET)],
        native_candidate=str((PARENT/'native-candidate-observation-v2.json').relative_to(ROOT)),
        pure_gate=str((PARENT/'stage2-pure/commands/preflight-03/gate.json').relative_to(ROOT)),
        pure_closeout=str((PARENT/'stage2-pure/docs-final-02/receipt.json').relative_to(ROOT)))
    if any(grant.get(k)!=v for k,v in expected.items()):raise ValueError('unregistered native scope or paths')
    for name in ('pure_gate_sha256','pure_closeout_sha256','native_wheel_sha256','native_extension_sha256'):
        value=grant.get(name)
        if type(value) is not str or len(value)!=64 or any(c not in '0123456789abcdef' for c in value):
            raise ValueError('exact artifact/source digest required')
    return grant


def roster():
    paths=sorted((ROOT/'tests/tools').glob('test_stage2164_*.py'))
    paths.append(ROOT/'tests/tools/test_spot164_native_guard.py')
    paths=sorted(paths)
    if not paths or any(not shared.safe_path(p).is_file() for p in paths):raise ValueError('frozen Stage2 roster required')
    return [str(p.relative_to(ROOT)) for p in paths]


def source_pins():
    pins=_SOURCE()
    pins.update({str(p.relative_to(ROOT)):q.digest(shared.safe_path(p))
                 for p in (_OLD_ADMISSION,ADMISSION,INVENTORY,PROPOSAL)})
    recovery=ROOT/'docs/upgrades/q121-16-4/stage2_native_recovery.json'
    if recovery.is_file():pins[str(recovery.relative_to(ROOT))]=q.digest(shared.safe_path(recovery))
    recovery=ROOT/'docs/upgrades/q121-16-4/stage2_native_recovery_v2.json'
    if recovery.is_file():pins[str(recovery.relative_to(ROOT))]=q.digest(shared.safe_path(recovery))
    return pins


def financial_custody():
    result=_CUSTODY()
    grant=validate_grant(shared.read_json(ADMISSION))
    for path_key,sha_key in (('pure_gate','pure_gate_sha256'),('pure_closeout','pure_closeout_sha256')):
        if q.digest(shared.safe_path(ROOT/grant[path_key]))!=grant[sha_key]:raise ValueError('original pure seal changed')
    pure=shared.read_json(ROOT/grant['pure_closeout'])
    if pure.get('status')!='PASS' or pure.get('four_financial_payloads_unchanged') is not True:
        raise ValueError('completed predecessor pure gate required')
    # Every old pure artifact stays immutable, while current source is qualified
    # separately. Do not demand that old test pins certify new tooling.
    folder=PARENT/'stage2-pure'
    result['stage2-pure']={str(p.relative_to(ROOT)):q.digest(shared.safe_path(p))
        for p in sorted(folder.rglob('*')) if p.is_file()}
    previous=shared.read_json(ROOT/'docs/upgrades/q121-16-4/stage1_band_admission.json')
    shared.rounds.validate_round_grant(previous)
    result['original-stage1']=previous['protected_original_pins']
    stage1=PARENT/'stage1-native-bands-v2'
    cold_path=stage1/'commands/readback-01/cold.json'
    cold=shared.read_json(cold_path)
    receipt=shared.read_json(cold_path.with_name('receipt.json'))
    if (cold.get('status')!='PASS_EIGHT_SPOT_NATIVE_READBACK' or receipt.get('status')!='PASS'
        or receipt.get('output_sha256',{}).get('cold.json')!=q.digest(cold_path)):
        raise ValueError('passing predecessor native cold receipt required')
    if any(q.digest(shared.safe_path(ROOT/n))!=sha for n,sha in cold['pins'].items()):raise ValueError('predecessor output custody changed')
    paths=sorted((stage1/'native-session-intents').glob('*.json'))
    if [p.name for p in paths]!=[f'{i:02}.json' for i in range(1,9)]:raise ValueError('eight Stage1 successor intents required')
    result['stage1-successor']=cold['pins']|{str(p.relative_to(ROOT)):q.digest(p) for p in paths}
    return result


def command_for(role,family,scenario,facade,out):
    base=[shared.PYTHON,'-B','-s','-m']
    if role in ('tests','preflight'):
        return base+['tools.q121_runtime.stage2164_native_prepare','--role',role,'--output',str(out/'gate.json'),
            '--basetemp',str(SCRATCH/(out.name+'-fixtures')),'--junit',str(out/'junit.xml')]
    if role=='restore':return base+['tools.q121_runtime.observation164_candidate','--restore']
    if role=='finance':
        case_key(family,scenario,facade)
        return base+['tools.q121_runtime.stage2164_native_execute','--family',family,'--scenario',scenario,'--facade',facade]
    if role=='readback':
        module='stage2164_native_recovery' if out.name=='reconcile-first-02' else 'stage2164_native_readback'
        return base+['tools.q121_runtime.'+module,'--output',str(out/'cold.json')]
    raise ValueError('unregistered Stage2 role')


def case_key(family,scenario,facade):
    if family not in FAMILIES or scenario not in SCENARIOS or facade not in FACADES:raise ValueError('registered Stage2 case required')
    return '-'.join((family,scenario,facade))


def environment(role,out=None):
    env=_ENVIRONMENT(role,out)
    env['Q121_STAGE2_NATIVE_OWNER']='APPROVED_SERIAL_GUARD'
    return env


def admit_session(ledger,key):
    if os.environ.get('Q121_STAGE2_NATIVE_OWNER')!='APPROVED_SERIAL_GUARD':raise ValueError('Stage2 owner required')
    allowed={case_key(f,s,a) for f in FAMILIES for s in SCENARIOS for a in FACADES}
    if ledger!=LANE/'native-session-intents' or key not in allowed:raise ValueError('registered Stage2 ledger/case required')
    paths=sorted(ledger.glob('*.json'))
    if len(paths)>=8 or [p.name for p in paths]!=[f'{i:02}.json' for i in range(1,len(paths)+1)]:raise ValueError('native intent ceiling/order changed')
    previous=[shared.read_json(p) for p in paths]
    if len({r['key'] for r in previous})!=len(previous):raise ValueError('duplicate prior native intent')
    for row in previous:
        if (row['key']==key or ROOT/row['output']!=LANE/row['key']
            or not finance_case_accepted(ROOT/row['output'])):
            raise ValueError('prior finance incomplete/failed/duplicate; no retry')
    return len(paths)+1


def finance_case_accepted(folder):
    if shared.read_json(folder/'receipt.json').get('status')==FINANCE_PASS:return True
    from .stage2164_native_recovery import recovered
    return recovered(folder)


def finance_command_accepted(out,entry,receipt,pins):
    if _FINANCE_COMMAND(out,entry,receipt,pins):return True
    if out!=LANE/'commands/pair-base-family':return False
    from .stage2164_native_recovery import recovered
    return recovered(LANE/'stat_arb_pair-base-family',pins)


def readback_accepted(out):
    result=shared.read_json(out/'cold.json')
    if result.get('status')==READBACK_PASS:return True
    from .stage2164_native_recovery import authority,PASS,AUTHORITY
    grant=authority()
    return (out==LANE/'commands'/grant['reconciliation_command'] and result.get('status')==PASS
        and result.get('new_native_sessions')==0 and result.get('failed_receipts_preserved') is True
        and result.get('authority_sha256')==q.digest(AUTHORITY)
        and result.get('oracle_sha256')==q.digest(out/'oracle.json')
        and result.get('pure_boundary',{}).get('status')=='PASS_PURE_BOUNDARY')


def inherited_seconds(grant):
    from .stage2164_native_recovery import authority
    total=authority()['read_only_diagnosis_charge_seconds']
    for prefix in ('cleanup-','metadata-'):
        for path in LANE.glob(prefix+'*/receipt.json'):
            value=shared.read_json(path)['seconds']
            if type(value) not in (int,float) or not 0<=value<1200:raise ValueError('unknown external cost')
            total+=value
    return total


def configure():
    shared.ACTIVE_ROUND='stage2'
    for name,value in dict(LANE=LANE,ADMISSION=ADMISSION,SCRATCH=SCRATCH,TARGET=TARGET,
        ROLES=ROLES,FAMILIES=FAMILIES,SCENARIOS=SCENARIOS,FACADES=FACADES,LIMITS=LIMITS,
        FINANCE_PASS=FINANCE_PASS,PREFLIGHT_PASS=PREFLIGHT_PASS,READBACK_PASS=READBACK_PASS,
        validate_grant=validate_grant,roster=roster,source_pins=source_pins,financial_custody=financial_custody,
        command_for=command_for,environment=environment,finance_case_accepted=finance_case_accepted,
        finance_command_accepted=finance_command_accepted,readback_accepted=readback_accepted,
        inherited_seconds=inherited_seconds).items():setattr(shared,name,value)


def main():
    started=time.monotonic()
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--name',required=True);p.add_argument('--role',choices=ROLES,required=True)
    p.add_argument('--family',choices=FAMILIES);p.add_argument('--scenario',choices=SCENARIOS);p.add_argument('--facade',choices=FACADES)
    args=p.parse_args();configure()
    def interrupted(_number,_frame):raise InterruptedError('Stage2 owner interrupted')
    previous=signal.signal(signal.SIGTERM,interrupted)
    try:
        with runtime_owner(ROOT/'.maturin/q121-runtime-owner.lock',phase='q121-16-4-stage2-native',command=sys.argv,inherit_to_child=True) as owner:
            return shared.run(args,owner['lock_fd'],started=started)
    finally:signal.signal(signal.SIGTERM,previous)


if __name__=='__main__':raise SystemExit(main())
