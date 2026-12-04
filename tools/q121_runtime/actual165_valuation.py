"""Expected-unpriceable successor custody and scheduling, not an oracle."""
import hashlib
from pathlib import Path
import subprocess

from .campaign164_store import BlobStore, json_bytes, json_object, read_file, require

UNUSED=('W0-COMPETE','W0-GAP','W1-BASE','W1-COMPETE','W1-GAP')
ORDER=('pure','cold','stage','identity',*UNUSED)
TESTS=('tests/liquidity_q121165/test_expected_unpriceable.py',
       'tests/liquidity_q121165/test_actual_valuation_harness.py')
PRIOR_SOURCE_BYTES=6176768
SOURCE_SECONDS=453.95143706897466
EXECUTION_SECONDS=326.235311770346
CHANGED=frozenset(('tools/q121_runtime/actual165_execute.py',
    'tools/q121_runtime/limited165/cold.py','tools/q121_runtime/limited165/source_audit.py',
    'tools/q121_runtime/limited165/native_case.py'))


def compact_reports(reports):
    """Index repeated node IDs; retain every report in its original order."""
    require(all(set(r)=={'nodeid','when','outcome'} for r in reports),'VALUATION_REPORT_FIELDS')
    nodeids=list(dict.fromkeys(r['nodeid'] for r in reports))
    indices={nodeid:index for index,nodeid in enumerate(nodeids)}
    return dict(report_format='indexed_nodeid_when_outcome_v1',report_nodeids=nodeids,
                reports=[[indices[r['nodeid']],r['when'],r['outcome']] for r in reports])


def resolve_entry(c,path,seen=()):
    """Resolve only the three registered entries, authenticating each edge."""
    allowed={c.INITIAL/'entry.json',c.RECOVERY/'entry.json',c.LANE/'entry.json'}
    require(path in allowed and path.resolve()==path and path not in seen and len(seen)<3,
            'VALUATION_BOUNDED_ENTRY_REFERENCE')
    raw=c.load(path); result=dict(raw)
    base={}
    if 'base_entry' in raw:
        relative=Path(raw['base_entry'])
        require(not relative.is_absolute() and '..' not in relative.parts,'VALUATION_ENTRY_PATH')
        parent=c.ROOT/relative
        require(parent in allowed and parent not in (*seen,path),'VALUATION_BOUNDED_ENTRY_REFERENCE')
        require(c.sha(parent)==raw['base_entry_sha256'],'VALUATION_BASE_ENTRY_CHANGED')
        base=resolve_entry(c,parent,(*seen,path))
    for name in ('pins','evidence_pins'):
        result[name]={**base.get(name,{}),**raw.get(name,{})}
    if 'historical_delta' in raw:
        require('historical_stats' not in raw and bool(base),'VALUATION_HISTORY_REFERENCE')
        prior=base['historical_stats']; delta=raw['historical_delta']
        recovery=str(c.RECOVERY.relative_to(c.ROOT))+'/'
        require(not prior.keys() & delta.keys() and all(n.startswith(recovery) for n in delta),
                'VALUATION_HISTORY_DELTA_SCOPE')
        result['historical_stats']={**prior,**delta}
    return result


def input_manifest(c,e):
    path=c.RECOVERY/'inputs/manifest.json'
    require(e['input_manifest']==str(path.relative_to(c.ROOT))
            and c.sha(path)==e['input_manifest_sha256'],'VALUATION_INPUT_MANIFEST_CHANGED')
    manifest=c.load(path)
    require(manifest['status']=='PASS' and tuple(r['case_id'] for r in manifest['cases'])==c.CASES,
            'VALUATION_EXACT_RECOVERY_ROSTER')
    return manifest


def verify_successor(c):
    e=resolve_entry(c,c.LANE/'entry.json')
    require(e['source_carried_upper_seconds']==SOURCE_SECONDS
            and e['execution_carried_upper_seconds']==EXECUTION_SECONDS
            and (e['actual_calls_prior'],e['actual_calls_new_max'],e['actual_calls_max'])==(3,5,8),
            'VALUATION_CARRIED_LIMITS_CHANGED')
    require(all(c.sha(c.ROOT/n)==h for n,h in e['pins'].items()),'ACTUAL_NATIVE_SOURCE_CHANGED')
    require(all(c.sha(c.ROOT/n)==h for n,h in e['evidence_pins'].items()),'ACTUAL_NATIVE_EVIDENCE_CHANGED')
    require(c.historical()==e['historical_stats'],'ACTUAL_NATIVE_HISTORY_CHANGED')
    input_manifest(c,e); c.resources()
    return e


def _prior_calls(c):
    actual={str(p.relative_to(c.ROOT)) for lane in (c.INITIAL,c.RECOVERY)
            for p in (lane/'packets').glob('*.financial-call-intent.json')}
    expected={str((c.RECOVERY/'packets'/(cid+'.financial-call-intent.json')).relative_to(c.ROOT))
              for cid in ('K01','K02','W0-BASE')}
    require(actual==expected,'VALUATION_EXACT_THREE_PRIOR_CALLS')


def seal_successor(c):
    base=resolve_entry(c,c.RECOVERY/'entry.json')
    for action in ('pure','prepare','stage','identity','K01','K02'):
        path=c.RECOVERY/('pure' if action=='pure' else 'commands/'+action)/'receipt.json'
        require(c.load(path)['status']=='PASS','VALUATION_PREDECESSOR_GATES')
    require(c.load(c.RECOVERY/'commands/W0-BASE/receipt.json')['status']=='FAIL_RETAINED'
            and c.load(c.RECOVERY/'cleanup.json')['status']=='PASS','VALUATION_RETAINED_FAILURE')
    _prior_calls(c)
    require((c.ROOT/c.REG).is_file(),'VALUATION_REGISTRATION_REQUIRED')
    for name,h in base['pins'].items():
        raw=(subprocess.check_output(['git','show','6eb61d6:'+name],cwd=c.ROOT)
             if name in CHANGED else (c.ROOT/name).read_bytes())
        require(hashlib.sha256(raw).hexdigest()==h,'VALUATION_PREDECESSOR_SOURCE')
    names=subprocess.check_output(['git','ls-files','--cached','--others','--exclude-standard','-z','--',
        'src/quantbt','rust','tools/q121_runtime','tests/liquidity_q121165',
        'tools/check_module_architecture.py','contracts/module_ownership.json'],cwd=c.ROOT).decode().split('\0')
    names += [c.REG,*base['pins'],'tools/q121_runtime/actual165_valuation.py',*TESTS]
    require(all((c.ROOT/name).is_file() for name in TESTS),'VALUATION_FOCUSED_TESTS_REQUIRED')
    full={n:c.sha(c.ROOT/n) for n in sorted(set(names)) if n and (c.ROOT/n).is_file()}
    pins={n:h for n,h in full.items() if base['pins'].get(n)!=h}
    evidence={str(p.relative_to(c.ROOT)):c.sha(p) for p in c.RECOVERY.rglob('*') if p.is_file()}
    from .dust164_candidate import build_identity
    from .limited165.wire_schema import WHEEL_SHA256
    build=build_identity(c.BUILD,wheel_directory=c.WHEELS,require_output_seal=True)
    require(list(build['output_wheels'].values())==[WHEEL_SHA256],'VALUATION_EXACT_EXISTING_WHEEL')
    evidence[str(c.BUILD.relative_to(c.ROOT))]=c.sha(c.BUILD)
    evidence.update({str(p.relative_to(c.ROOT)):c.sha(p) for p in c.WHEELS.glob('*.whl')})
    history=c.historical(); delta={n:v for n,v in history.items() if n not in base['historical_stats']}
    prefix=str(c.RECOVERY.relative_to(c.ROOT))+'/'
    require(all(n.startswith(prefix) for n in delta)
            and history=={**base['historical_stats'],**delta},'VALUATION_PREDECESSOR_HISTORY')
    manifest=c.RECOVERY/'inputs/manifest.json'
    metadata=c.RECOVERY/'packets/W0-BASE/limited-output-commit.json'
    e=dict(schema='quantbt.q121165.actual_valuation_entry.v1',baseline='6eb61d6',
        base_entry=str((c.RECOVERY/'entry.json').relative_to(c.ROOT)),
        base_entry_sha256=c.sha(c.RECOVERY/'entry.json'),pins=pins,evidence_pins=evidence,
        historical_delta=delta,source_carried_upper_seconds=SOURCE_SECONDS,
        execution_carried_upper_seconds=EXECUTION_SECONDS,total_seconds=2400,
        prior_combined_source_proof_bytes=PRIOR_SOURCE_BYTES,actual_calls_prior=3,
        actual_calls_new_max=5,actual_calls_max=8,old_fx_attempts=45,no_retry=True,
        input_manifest=str(manifest.relative_to(c.ROOT)),input_manifest_sha256=c.sha(manifest),
        packet_metadata_sha256=c.sha(metadata),packet_manifest_sha256=c.load(metadata)['manifest_sha256'])
    input_manifest(c,e)
    require(c.load(c.RECOVERY/'cleanup.json')['resources']['combined_source_proof_bytes']==PRIOR_SOURCE_BYTES,
            'VALUATION_PRIOR_SOURCE_DEBIT')
    subprocess.run(['git','check-ignore','-q',str(c.SCRATCH.relative_to(c.ROOT))],cwd=c.ROOT,check=True)
    r=c.resources()
    require(r['combined_source_proof_bytes']+((len(json_bytes(e))+4095)//4096)*4096<=6*1024**2,
            'VALUATION_ENTRY_SOURCE_HEADROOM')
    c.save(c.LANE/'entry.json',e)
    return dict(status='SEALED_VALUATION_NATIVE_CONDITIONAL',source_pins=len(full),delta_pins=len(pins),resources=c.resources())


def _inputs(c,case_id):
    from quantbt.contracts._shared import canonical_json
    from .limited165.actual_admission import restore_descriptor,source_admission
    from .limited165.request import typed
    require(case_id in ('W0-BASE',*UNUSED),'VALUATION_NO_COMPLETED_ACCOUNT_REPLAY')
    e=c.load(c.LANE/'entry.json'); manifest=input_manifest(c,e)
    row=next(r for r in manifest['cases'] if r['case_id']==case_id)
    root=c.ROOT/row['blob_store']
    require(root in {c.INITIAL/'inputs/blobs',c.RECOVERY/'inputs/blobs'} and root.resolve()==root,
            'ACTUAL_NATIVE_INPUT_STORE_SCOPE')
    store=BlobStore(root)
    raw=store.get(row['refs']['descriptor'])
    require(hashlib.sha256(raw).hexdigest()==row['descriptor_sha256'],'VALUATION_DESCRIPTOR_HASH')
    descriptor=restore_descriptor(json_object(raw)); del raw
    require(descriptor['case_id']==case_id,'VALUATION_DESCRIPTOR_CASE')
    admission=source_admission(case_id); plan=admission.verify_descriptor(descriptor)
    request=typed(descriptor,control=False,authorization=admission)
    raw=store.get(row['refs']['request'])
    require(hashlib.sha256(raw).hexdigest()==row['request_sha256']
            and canonical_json(request).encode()==raw and plan.identity==row['capture_plan_sha256']
            and plan.preflight()['status']=='DECLARED_WIRE_DOMAIN_FITS',
            'ACTUAL_NATIVE_SEALED_REQUEST_OR_CAPTURE_CHANGED')
    return descriptor,request,plan,row


def cold_saved(c):
    from .limited165.native_case import audit_saved_case
    from .limited165.packets import COMMIT, MAX_HEADER, read_packet
    from .limited165.wire_schema import WHEEL_SHA256
    descriptor,request,plan,row=_inputs(c,'W0-BASE')
    output=c.RECOVERY/'packets/W0-BASE'; e=c.load(c.LANE/'entry.json')
    raw=read_file(output,COMMIT,MAX_HEADER)
    require(hashlib.sha256(raw).hexdigest()==e['packet_metadata_sha256'],'VALUATION_PACKET_METADATA_CHANGED')
    metadata=json_object(raw)
    require(metadata['manifest_sha256']==e['packet_manifest_sha256'],'VALUATION_PACKET_MANIFEST_CHANGED')
    packet=read_packet(output,manifest_sha256=metadata['manifest_sha256'])
    binding=packet.manifest['binding']
    expected=dict(case_id='W0-BASE',artifact_sha256=WHEEL_SHA256,
        descriptor_sha256=row['descriptor_sha256'],request_sha256=row['request_sha256'],
        closed_capture_sha256=plan.identity)
    require(all(binding.get(n)==v for n,v in expected.items())
            and packet.manifest['provenance']['kind']=='actual_native','VALUATION_PACKET_INPUT_BINDING')
    report=audit_saved_case(descriptor,request,packet,expected_unpriceable=True)
    require(report['status']=='PASS','VALUATION_COLD_AUDIT_NOT_PASS')
    return dict(status='PASS',report=report,manifest_sha256=packet.manifest_sha256,
                native_calls=0,source_checkpoint_reads=0,reused_case_id='W0-BASE')


def financial(c,case_id):
    from .limited165.native_case import run_case
    from .limited165.packets import RESERVE_BYTES
    from .limited165.wire_schema import WHEEL_SHA256
    require(case_id in UNUSED,'VALUATION_NO_COMPLETED_ACCOUNT_REPLAY')
    _prior_calls(c)
    previous=UNUSED[:UNUSED.index(case_id)]
    actual={p.name for p in (c.LANE/'packets').glob('*.financial-call-intent.json')}
    require(actual=={cid+'.financial-call-intent.json' for cid in previous},'VALUATION_FIVE_UNUSED_CALLS_ONLY')
    require_predecessors(c,case_id)
    descriptor,request,plan,row=_inputs(c,case_id)
    r=c.resources()
    require(r['retained_bytes']+RESERVE_BYTES<=40*1024**2
            and r['phase_nonraw_bytes']+RESERVE_BYTES<=96*1024**2,'ACTUAL_NATIVE_EMERGENCY_RESERVE')
    c.save(c.LANE/'commands'/case_id/'packet-reservation.json',dict(bytes=RESERVE_BYTES,case_id=case_id,no_retry=True))
    return run_case(descriptor,request,plan,c.LANE/'packets'/case_id,WHEEL_SHA256,expected_unpriceable=True)


def require_predecessors(c,action):
    require(action in ORDER,'VALUATION_REGISTERED_ACTION')
    for previous in ORDER[:ORDER.index(action)]:
        path=c.LANE/('pure' if previous=='pure' else 'commands/'+previous)/'receipt.json'
        require(c.load(path)['status']=='PASS','ACTUAL_NATIVE_PRIOR_STAGE_NOT_PASS')


def stage_guard(c):
    from .cleanup import host_owners
    pids,busy=host_owners([c.SCRATCH])
    require(not busy and not c.SCRATCH.is_symlink() and c.SCRATCH.resolve()==c.SCRATCH
            and not c.TARGET.exists() and not c.TARGET.is_symlink(),'VALUATION_FRESH_INACTIVE_STAGE')
    return dict(host_pids_checked=pids,busy=busy)
