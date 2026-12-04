"""Two explicit adverse clock-successor slots; all eight old intents readonly."""
import math
import os
import sys

from . import shared164_guard as base

q,ROOT,PARENT,shared=base.q,base.ROOT,base.PARENT,base.shared
LANE=PARENT/'stage3-shared-clock'
SCRATCH=PARENT/'scratch/shared-clock-pytest';TARGET=PARENT/'scratch/shared-clock-import'
ADMISSION=base.DOCS/'stage3_shared_clock_admission.json'
PROPOSAL=base.DOCS/'STAGE3_SHARED_CLOCK_ADMISSION.md'
FAMILIES=('portfolio',);SCENARIOS=('adverse',);FACADES=base.FACADES;ROLES=base.ROLES
ORIGINAL_SESSIONS=8;ROUND_NAME='shared-clock-v2'
FINANCE_PASS=base.FINANCE_PASS;PREFLIGHT_PASS='PASS_SHARED_CLOCK_V2_PREPARATION'
READBACK_PASS='PASS_SHARED_BASE_REUSE_AND_ADVERSE_V2_ACCOUNTING_PARITY'
qualify_behavior=base.qualify_behavior;qualify_packet=base.qualify_packet


def validate_grant(grant):
    expected=base.validate_grant(shared.read_json(base.ADMISSION)).copy()
    expected.update(schema='quantbt.q121164.shared_clock_admission.v1',
        status='OWNER_APPROVED_PREPARATION_THEN_TWO_IF_GATES_PASS',scenarios=['adverse'],
        input_clock_contract='modeled_source_sequence_v2',maximum_native_sessions=2,original_native_sessions=8,
        maximum_cumulative_stage3_sessions=10,maximum_total_seconds=600,
        incremental_retained_forecast_bytes=8*1024**2,evidence_root=str(LANE.relative_to(ROOT)),
        scratch_roots=[str(p.relative_to(ROOT)) for p in (SCRATCH,TARGET)])
    if set(grant)!=set(expected) or any(type(grant[k]) is not type(v) or grant[k]!=v for k,v in expected.items()):
        raise ValueError('exact two-slot clock successor grant required')
    return grant


def roster():return sorted(set(base.roster()+[
    'tests/tools/test_clock164_successor.py','tests/tools/test_clock164_recovery.py']))


def source_pins():
    pins={k:v for k,v in base._SOURCE().items() if k.startswith(('src/','rust/','tools/','tests/'))}
    pins.update({str(p.relative_to(ROOT)):q.digest(shared.safe_path(p)) for p in (ADMISSION,PROPOSAL)})
    from .clock164_recovery import AUTHORITY,ORIGINAL_AUTHORITY,WIRING_AUTHORITY
    for path in (ORIGINAL_AUTHORITY,WIRING_AUTHORITY,AUTHORITY):
        if path.is_file():pins[str(path.relative_to(ROOT))]=q.digest(shared.safe_path(path))
    return pins


def financial_custody():
    for folder,count in ((base.original.LANE,5),(base.LANE,3)):
        if len(list((folder/'native-session-intents').glob('*.json')))!=count:
            raise ValueError('five original plus three prior successor intents required')
    paths=[]
    for root in (PARENT,ROOT/'.maturin/q121-16-3/attempt-001'):
        paths.extend(p for p in root.rglob('*') if p.is_file()
            and not p.is_relative_to(root/'scratch') and not p.is_relative_to(LANE))
    return {str(p.relative_to(ROOT)):q.digest(shared.safe_path(p)) for p in sorted(paths)}


def case_key(family,scenario,facade):
    if family not in FAMILIES or scenario not in SCENARIOS or facade not in FACADES:
        raise ValueError('only two adverse clock successor cases allowed; base reuse only')
    return '-'.join((family,scenario,facade))


def intents():
    folder=shared.safe_path(LANE/'native-session-intents')
    paths=sorted(folder.iterdir()) if folder.exists() else []
    if len(paths)>2 or [p.name for p in paths]!=[f'{i:02}.json' for i in range(1,len(paths)+1)]:
        raise ValueError('two create-only clock slots required')
    rows=[(p,shared.read_json(p)) for p in paths];keys=[r['key'] for _,r in rows]
    if len(keys)!=len(set(keys)) or any(k not in {case_key('portfolio','adverse',f) for f in FACADES} for k in keys
        ) or any(ROOT/r['output']!=LANE/r['key'] for _,r in rows):
        raise ValueError('clock ledger case/output differs')
    return rows


def admit_session(ledger,key,maximum=2):
    if (os.environ.get('Q121_SHARED_CLOCK_OWNER')!='APPROVED_SERIAL_GUARD'
        or ledger!=LANE/'native-session-intents' or type(maximum) is not int or maximum!=2):
        raise ValueError('registered clock owner/two-slot ledger required')
    validate_grant(shared.read_json(ADMISSION));rows=intents()
    if key not in {case_key('portfolio','adverse',f) for f in FACADES} or len(rows)>=2 or any(
        r['key']==key or not finance_case_accepted(ROOT/r['output']) for _,r in rows):
        raise ValueError('clock case exhausted/failed; no automatic retry')
    return len(rows)+1


def inherited_seconds(grant):
    total=validate_grant(grant)['external_charge_seconds']
    from .clock164_recovery import AUTHORITY,authority
    if AUTHORITY.is_file():total+=authority()['read_only_diagnosis_charge_seconds']
    for path in LANE.glob('cleanup-*/receipt.json'):
        value=shared.read_json(path)['seconds']
        if type(value) not in (int,float) or not math.isfinite(value) or value<0:
            raise ValueError('unknown clock cleanup cost')
        total+=value
    return total


def history():
    records=base._HISTORY()
    for _,_,receipt in records:
        count=receipt.get('successor_native_sessions')
        if count is not None and (type(count) is not int or not 0<=count<=2
            or receipt.get('original_native_sessions')!=8 or receipt.get('cumulative_native_sessions')!=8+count):
            raise ValueError('clock cumulative counter reset')
    return records


def candidate(grant,pins,*,staged):
    from .shared164_candidate import verify
    return verify(grant,pins,staged=staged,runtime=sys.modules[__name__])


def sources_and_pilot(family,scenario):
    from .clock164_inputs import corrected
    return corrected(family,scenario)


def command_for(role,family,scenario,facade,out):
    if role not in ROLES:raise ValueError('registered clock role required')
    command=[shared.PYTHON,'-B','-s','-m','tools.q121_runtime.clock164_child','--role',role]
    if role=='finance':
        case_key(family,scenario,facade);return command+['--scenario',scenario,'--facade',facade]
    return command+['--output',str(out/('gate.json' if role=='preflight' else 'cold.json')),
        '--basetemp',str(SCRATCH/(out.name+'-fixtures')),'--junit',str(out/'junit.xml')]


def environment(role,out=None):
    return base.environment(role,out)|dict(Q121_SHARED_CLOCK_OWNER='APPROVED_SERIAL_GUARD')


def finance_case_accepted(folder):
    if base.finance_case_accepted(folder):return True
    from .clock164_recovery import recovered
    return recovered(folder)


def finance_command_accepted(out,entry,receipt,pins):
    if (receipt['status']=='PASS' and receipt.get('source_unchanged') is True
        and shared.read_json(out/'source-pins.json')==pins):return True
    from .clock164_recovery import CASE,recovered
    return out==LANE/'commands'/CASE and recovered(LANE/CASE,pins)


def scope_continuation_allowed(pins):
    from .clock164_recovery import CASE,recovered
    return recovered(LANE/CASE,pins)


def readback_accepted(out):
    from .clock164_recovery import COMMAND,validate_cold
    if out==LANE/'commands'/COMMAND:return validate_cold(out)['status'].startswith('PASS_')
    return shared.read_json(out/'cold.json').get('status')==READBACK_PASS


def configure():
    runtime=base.configure(runtime=sys.modules[__name__])
    for name in ('finance_command_accepted','scope_continuation_allowed','readback_accepted'):
        setattr(runtime,name,globals()[name])
    return runtime


if __name__=='__main__':raise SystemExit(base.main(runtime=sys.modules[__name__]))
