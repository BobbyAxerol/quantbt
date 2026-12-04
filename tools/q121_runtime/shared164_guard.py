"""Explicit four-slot successor bindings; historical Stage3 owner stays unchanged."""
from __future__ import annotations

import argparse
import math
import os
import signal
import sys
import time

from . import spot164_native_guard as shared, stage3164_native_guard as original
from .owner import runtime_owner

q, ROOT, PARENT = shared.q, shared.ROOT, shared.PARENT
LANE = PARENT / "stage3-shared-successor"
SCRATCH = PARENT / "scratch/shared-successor-pytest"
TARGET = PARENT / "scratch/shared-successor-import"
DOCS = ROOT / "docs/upgrades/q121-16-4"
ADMISSION = DOCS / "stage3_shared_successor_admission.json"
PROPOSAL = DOCS / "STAGE3_SHARED_SUCCESSOR_ADMISSION.md"
FAMILIES, SCENARIOS, FACADES = ("portfolio",), ("base", "adverse"), ("family", "generic")
ROLES = ("tests", "preflight", "restore", "finance", "readback")
ORIGINAL_SESSIONS = 5
FINANCE_PASS = original.FINANCE_PASS
PREFLIGHT_PASS = "PASS_SHARED_SUCCESSOR_PREPARATION"
READBACK_PASS = "PASS_FOUR_SHARED_SUCCESSOR_ACCOUNTS_AND_PARITY"
_SOURCE, _ENVIRONMENT, _HISTORY = shared.source_pins, shared.environment, shared.history


def validate_grant(grant):
    expected = dict(schema="quantbt.q121164.shared_successor_admission.v1",
        status="OWNER_APPROVED_PREPARATION_THEN_FOUR_IF_GATES_PASS",
        families=list(FAMILIES), scenarios=list(SCENARIOS), facades=list(FACADES),
        allowed_roles=list(ROLES), maximum_workers=1, numeric_threads=1,
        maximum_native_sessions=4, original_native_sessions=5, maximum_cumulative_stage3_sessions=9,
        maximum_run_seconds=120, maximum_total_seconds=1200, maximum_rss_bytes=2*1024**3,
        maximum_scratch_bytes=64*1024**2, maximum_entire_phase_retained_bytes=128*1024**2,
        target_retained_bytes=128*1024**2, incremental_retained_forecast_bytes=16*1024**2,
        minimum_disk_reserve_bytes=5*1024**3, incremental_peak_forecast_bytes=512*1024**2,
        minimum_available_ram_bytes=512*1024**2, minimum_free_inodes=10000,
        maximum_network_requests=0, maximum_builds=0, external_charge_seconds=30,
        evidence_root=str(LANE.relative_to(ROOT)),
        scratch_roots=[str(p.relative_to(ROOT)) for p in (SCRATCH,TARGET)],
        pure_gate=str(original.PURE_GATE.relative_to(ROOT)), pure_gate_sha256=original.PURE_GATE_SHA256,
        native_candidate=str((PARENT/'native-candidate-pending-dust.json').relative_to(ROOT)),
        native_qualification=str((PARENT/'pending-dust-native/final-native-qualification.json').relative_to(ROOT)),
        native_wheel_sha256="7b0fc622079364bc9523fb3801eb3fa1d1352c1343afa817bc4c363ac7c1f19c",
        native_extension_sha256="356c1e39e8194ec49468c9a63ec49dc6a99038766f522b032593a6f3736defc2")
    if set(grant)!=set(expected) or any(type(grant[k]) is not type(v) or grant[k]!=v for k,v in expected.items()):
        raise ValueError("exact owner-approved four-slot shared successor grant required")
    return grant


def roster():
    tests=sorted((ROOT/'tests/tools').glob('test_shared164_*.py'))
    if not {'test_shared164_successor.py','test_shared164_lifecycle.py'}<={p.name for p in tests}:
        raise ValueError('complete successor guard and lifecycle roster required')
    return sorted(set(original.roster()+[str(shared.safe_path(p).relative_to(ROOT)) for p in tests]))


def source_pins():
    pins={k:v for k,v in _SOURCE().items() if k.startswith(('src/','rust/','tools/','tests/'))}
    pins.update({str(p.relative_to(ROOT)):q.digest(shared.safe_path(p)) for p in (PROPOSAL,ADMISSION)})
    return pins


def financial_custody():
    paths=[]
    for root in (PARENT, ROOT/'.maturin/q121-16-3/attempt-001'):
        paths.extend(p for p in root.rglob('*') if p.is_file()
            and not p.is_relative_to(root/'scratch') and not p.is_relative_to(LANE))
    old=sorted((original.LANE/'native-session-intents').glob('*.json'))
    if len(old)!=ORIGINAL_SESSIONS:
        raise ValueError("exactly five historical Stage3 intents required")
    return {str(p.relative_to(ROOT)):q.digest(shared.safe_path(p)) for p in sorted(paths)}


def case_key(family,scenario,facade):
    if family not in FAMILIES or scenario not in SCENARIOS or facade not in FACADES:
        raise ValueError("only four registered shared successor cases allowed")
    return '-'.join((family,scenario,facade))


def intents():
    folder=shared.safe_path(LANE/'native-session-intents')
    paths=sorted(folder.iterdir()) if folder.exists() else []
    if len(paths)>4 or [p.name for p in paths]!=[f'{i:02}.json' for i in range(1,len(paths)+1)]:
        raise ValueError("four create-only successor slots; no reset/retry")
    rows=[(p,shared.read_json(p)) for p in paths]
    keys=[r['key'] for _,r in rows]
    allowed={case_key('portfolio',s,f) for s in SCENARIOS for f in FACADES}
    if len(set(keys))!=len(keys) or any(k not in allowed for k in keys) or any(
        ROOT/r['output']!=LANE/r['key'] for _,r in rows):
        raise ValueError("successor case/output identity changed")
    return rows


def admit_session(ledger,key,maximum=4):
    if (os.environ.get('Q121_SHARED_SUCCESSOR_OWNER')!='APPROVED_SERIAL_GUARD'
        or ledger!=LANE/'native-session-intents' or type(maximum) is not int or maximum!=4):
        raise ValueError("registered successor owner/ledger/four slots required")
    validate_grant(shared.read_json(ADMISSION))
    rows=intents()
    if key not in {case_key('portfolio',s,f) for s in SCENARIOS for f in FACADES} or len(rows)>=4 or any(
        r['key']==key or not finance_case_accepted(ROOT/r['output']) for _,r in rows):
        raise ValueError("unspent unique successor case and all earlier PASS required; no retry")
    return len(rows)+1


def inherited_seconds(grant):
    total=validate_grant(grant)['external_charge_seconds']
    for path in LANE.glob('cleanup-*/receipt.json'):
        seconds=shared.read_json(path)['seconds']
        if type(seconds) not in (float,int) or not math.isfinite(seconds) or seconds<0:
            raise ValueError("unknown external successor cost")
        total+=seconds
    return total


def history():
    records=_HISTORY()
    for _,_,receipt in records:
        count=receipt.get('successor_native_sessions')
        if count is not None and (type(count) is not int or not 0<=count<=4
            or receipt.get('original_native_sessions')!=5 or receipt.get('cumulative_native_sessions')!=5+count):
            raise ValueError("five original plus at most four successor intents required")
    return records


def candidate(grant,pins,*,staged):
    from .shared164_candidate import verify
    return verify(grant,pins,staged=staged)


def command_for(role,family,scenario,facade,out):
    base=[shared.PYTHON,'-B','-s','-m','tools.q121_runtime.shared164_child','--role',role]
    if role not in ROLES:raise ValueError("registered successor role required")
    if role=='finance':
        case_key(family,scenario,facade)
        return base+['--scenario',scenario,'--facade',facade]
    return base+['--output',str(out/'gate.json' if role=='preflight' else out/'cold.json'),
        '--basetemp',str(SCRATCH/(out.name+'-fixtures')),'--junit',str(out/'junit.xml')]


def environment(role,out=None):
    env=_ENVIRONMENT(role,out)
    env.update(Q121_SHARED_SUCCESSOR_OWNER='APPROVED_SERIAL_GUARD',
        Q121_STAGE3_NATIVE_OWNER='APPROVED_SERIAL_GUARD')
    return env


def finance_case_accepted(folder):
    return shared.read_json(folder/'receipt.json').get('status')==FINANCE_PASS


def qualify_behavior(result,pilot):
    from .shared164_readback import behavior
    from .shared164_lifecycle import audit
    return behavior(result,pilot)|dict(lifecycle=audit(result,pilot))


def qualify_packet(live,cold,folder):
    from .shared164_readback import qualify_packet as check
    return check(live,cold,folder)


def configure(*,runtime=None):
    names=('ROOT','PARENT','LANE','ADMISSION','SCRATCH','TARGET','ROLES','FAMILIES','SCENARIOS','FACADES',
        'FINANCE_PASS','PREFLIGHT_PASS','READBACK_PASS','validate_grant','roster','source_pins',
        'financial_custody','case_key','intents','history','admit_session','inherited_seconds','candidate',
        'command_for','environment','finance_case_accepted')
    values=globals() if runtime is None else vars(runtime)
    for name in names:setattr(shared,name,values[name])
    shared.ACTIVE_ROUND='shared-successor' if runtime is None else runtime.ROUND_NAME
    return shared


def main(*,runtime=None):
    owner=sys.modules[__name__] if runtime is None else runtime
    started=time.monotonic()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--name',required=True);parser.add_argument('--role',choices=owner.ROLES,required=True)
    parser.add_argument('--family',choices=owner.FAMILIES);parser.add_argument('--scenario',choices=owner.SCENARIOS)
    parser.add_argument('--facade',choices=owner.FACADES);args=parser.parse_args();owner.configure()
    def interrupted(_number,_frame):raise InterruptedError('shared successor owner interrupted')
    prior=signal.signal(signal.SIGTERM,interrupted)
    try:
        with runtime_owner(owner.ROOT/'.maturin/q121-runtime-owner.lock',phase='q121-16-4-'+owner.LANE.name,
            command=sys.argv,inherit_to_child=True) as lease:
            return shared.run(args,lease['lock_fd'],started=started,original_native_sessions=owner.ORIGINAL_SESSIONS)
    finally:signal.signal(signal.SIGTERM,prior)


if __name__=='__main__':raise SystemExit(main())
