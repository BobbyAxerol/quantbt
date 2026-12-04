"""Cold successor harness controls; oracle mathematics are tested separately."""
import ast
import hashlib
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools.q121_runtime import actual165_valuation as v
from tools.q121_runtime.campaign164_store import json_bytes, write_file


def digest(raw): return hashlib.sha256(raw).hexdigest()


def test_compact_reports_preserve_every_phase_outcome_repeat_and_order():
    reports=[dict(nodeid=nodeid,when=when,outcome=outcome) for nodeid,when,outcome in (
        ('one','setup','passed'),('one','call','passed'),('one','teardown','passed'),
        ('two','setup','passed'),('two','call','failed'),('two','call','failed'),
        ('two','teardown','skipped'))]
    result=v.compact_reports(reports)
    assert result['report_format']=='indexed_nodeid_when_outcome_v1'
    assert result['report_nodeids']==['one','two']
    restored=[dict(nodeid=result['report_nodeids'][index],when=when,outcome=outcome)
              for index,when,outcome in result['reports']]
    assert restored==reports and v.compact_reports([])['reports']==[]
    with pytest.raises(ValueError,match='REPORT_FIELDS'):
        v.compact_reports([dict(reports[0],extra='must not disappear')])


def context(tmp_path):
    phase=tmp_path/'phase'
    c=SimpleNamespace(ROOT=tmp_path,PHASE=phase,INITIAL=phase/'actual-case-execution-01',
        RECOVERY=phase/'actual-case-recovery-01',LANE=phase/'actual-valuation-cold-01',
        CASES=('K01','K02','W0-BASE',*v.UNUSED))
    c.SCRATCH=phase/'scratch'/c.LANE.name; c.TARGET=c.SCRATCH/'import'
    c.docs={}; c.load=lambda path:c.docs[path]; c.sha=lambda path:digest(json_bytes(c.docs[path]))
    c.save=lambda path,value:c.docs.__setitem__(path,value)
    return c


def entries(c):
    initial=c.INITIAL/'entry.json'; recovery=c.RECOVERY/'entry.json'; current=c.LANE/'entry.json'
    c.docs[initial]=dict(pins={'old.py':'old','changed.py':'old'},evidence_pins={'old-evidence':'old'},
        historical_stats={'old':[1,2,3,4]})
    c.docs[recovery]=dict(base_entry=str(initial.relative_to(c.ROOT)),base_entry_sha256=c.sha(initial),
        pins={'changed.py':'recovery'},evidence_pins={'recovery-evidence':'recovery'},
        historical_stats={'old':[1,2,3,4],'initial':[5,6,7,8]})
    delta={str((c.RECOVERY/'cleanup.json').relative_to(c.ROOT)):[9,10,11,12]}
    c.docs[current]=dict(base_entry=str(recovery.relative_to(c.ROOT)),base_entry_sha256=c.sha(recovery),
        pins={'changed.py':'valuation','new.py':'new'},evidence_pins={'new-evidence':'new'},
        historical_delta=delta)
    return initial,recovery,current


def test_recursive_entries_reuse_pins_and_history_without_mutating_predecessors(tmp_path):
    c=context(tmp_path); initial,recovery,current=entries(c)
    before={path:json_bytes(value) for path,value in c.docs.items()}
    result=v.resolve_entry(c,current)
    assert result['pins']=={'old.py':'old','changed.py':'valuation','new.py':'new'}
    assert result['evidence_pins']=={'old-evidence':'old','recovery-evidence':'recovery','new-evidence':'new'}
    assert result['historical_stats']=={**c.docs[recovery]['historical_stats'],**c.docs[current]['historical_delta']}
    assert all(json_bytes(c.docs[path])==raw for path,raw in before.items())
    assert 'historical_stats' not in c.docs[current]


@pytest.mark.parametrize('mutation',['hash','cycle','outside','traversal','history-overlap','history-outside'])
def test_recursive_references_and_stat_deltas_are_bounded(tmp_path,mutation):
    c=context(tmp_path); initial,recovery,current=entries(c); entry=c.docs[current]
    if mutation=='hash': entry['base_entry_sha256']='0'*64
    if mutation=='cycle': entry['base_entry']=str(current.relative_to(c.ROOT))
    if mutation=='outside': entry['base_entry']='unregistered/entry.json'
    if mutation=='traversal': entry['base_entry']='phase/../entry.json'
    if mutation=='history-overlap': entry['historical_delta']={'old':[1,2,3,4]}
    if mutation=='history-outside': entry['historical_delta']={'other-lane/file':[1,2,3,4]}
    with pytest.raises(ValueError,match='VALUATION_'):
        v.resolve_entry(c,current)


def manifest(c):
    path=c.RECOVERY/'inputs/manifest.json'
    c.docs[path]=dict(status='PASS',cases=[dict(case_id=cid) for cid in c.CASES])
    e=dict(input_manifest=str(path.relative_to(c.ROOT)),input_manifest_sha256=c.sha(path))
    return path,e


def test_manifest_is_exact_recovery_input_not_new_preparation(tmp_path):
    c=context(tmp_path); path,e=manifest(c)
    assert v.input_manifest(c,e) is c.docs[path]
    c.docs[path]['native_calls']=1
    with pytest.raises(ValueError,match='INPUT_MANIFEST_CHANGED'): v.input_manifest(c,e)


@pytest.mark.parametrize('mutation',['path','roster','order','status'])
def test_manifest_rejects_wrong_lane_or_roster_even_with_a_matching_hash(tmp_path,mutation):
    c=context(tmp_path); path,e=manifest(c)
    if mutation=='path': e['input_manifest']=str((c.LANE/'inputs/manifest.json').relative_to(c.ROOT))
    if mutation=='roster': c.docs[path]['cases'].pop()
    if mutation=='order': c.docs[path]['cases'].reverse()
    if mutation=='status': c.docs[path]['status']='FAIL_RETAINED'
    e['input_manifest_sha256']=c.sha(path)
    with pytest.raises(ValueError,match='VALUATION_'): v.input_manifest(c,e)


def test_inputs_reuse_only_the_manifest_blob_store_and_hashes(tmp_path,monkeypatch):
    from quantbt.contracts import _shared
    from tools.q121_runtime.limited165 import actual_admission,request
    c=context(tmp_path); path,e=manifest(c); c.docs[c.LANE/'entry.json']=e
    descriptor=dict(case_id='W1-GAP'); raw=json_bytes(descriptor); envelope=object()
    row=c.docs[path]['cases'][-1]
    row.update(blob_store=str((c.RECOVERY/'inputs/blobs').relative_to(c.ROOT)),
        descriptor_sha256=digest(raw),request_sha256=digest(b'{}'),capture_plan_sha256='capture',
        refs=dict(descriptor='descriptor',request='request'))
    e['input_manifest_sha256']=c.sha(path)
    plan=SimpleNamespace(identity='capture',preflight=lambda:dict(status='DECLARED_WIRE_DOMAIN_FITS'))
    roots=[]; reads=[]
    def store(root):
        roots.append(root)
        def get(ref):
            reads.append(ref)
            return {'descriptor':raw,'request':b'{}'}[ref]
        return SimpleNamespace(get=get)
    monkeypatch.setattr(v,'BlobStore',store)
    monkeypatch.setattr(actual_admission,'restore_descriptor',lambda d:d)
    monkeypatch.setattr(actual_admission,'source_admission',lambda cid:SimpleNamespace(verify_descriptor=lambda d:plan))
    monkeypatch.setattr(request,'typed',lambda *a,**k:envelope)
    monkeypatch.setattr(_shared,'canonical_json',lambda value:'{}')
    assert v._inputs(c,'W1-GAP')==(descriptor,envelope,plan,row)
    assert roots==[c.RECOVERY/'inputs/blobs'] and reads==['descriptor','request']
    row['blob_store']=str((c.LANE/'inputs/blobs').relative_to(c.ROOT)); e['input_manifest_sha256']=c.sha(path)
    with pytest.raises(ValueError,match='INPUT_STORE_SCOPE'): v._inputs(c,'W1-GAP')
    row['blob_store']=str((c.INITIAL/'inputs/blobs').relative_to(c.ROOT))
    row['descriptor_sha256']='0'*64; e['input_manifest_sha256']=c.sha(path)
    with pytest.raises(ValueError,match='DESCRIPTOR_HASH'): v._inputs(c,'W1-GAP')


def saved_packet(c,monkeypatch):
    from tools.q121_runtime.limited165 import native_case,packets
    from tools.q121_runtime.limited165.wire_schema import WHEEL_SHA256
    row=dict(descriptor_sha256='descriptor',request_sha256='request')
    descriptor=dict(case_id='W0-BASE'); envelope=object(); plan=SimpleNamespace(identity='capture')
    metadata=dict(manifest_sha256='manifest'); raw=json_bytes(metadata)
    c.docs[c.LANE/'entry.json']=dict(packet_metadata_sha256=digest(raw),packet_manifest_sha256='manifest')
    packet=SimpleNamespace(manifest_sha256='manifest',manifest=dict(provenance=dict(kind='actual_native'),
        binding=dict(case_id='W0-BASE',artifact_sha256=WHEEL_SHA256,closed_capture_sha256='capture',**row)))
    calls=[]
    monkeypatch.setattr(v,'_inputs',lambda *a:(descriptor,envelope,plan,row))
    monkeypatch.setattr(v,'read_file',lambda *a:raw)
    def read(output,*,manifest_sha256):
        calls.append(('read',output,manifest_sha256)); return packet
    def audit(d,r,p,*,expected_unpriceable=False):
        calls.append(('audit',d,r,p,expected_unpriceable)); return dict(status='PASS',valuation='parent-oracle')
    def forbidden(*a,**k): raise AssertionError('financial replay is forbidden')
    monkeypatch.setattr(packets,'read_packet',read)
    monkeypatch.setattr(native_case,'audit_saved_case',audit,raising=False)
    monkeypatch.setattr(native_case,'run_case',forbidden)
    return packet,calls


def test_cold_action_uses_saved_metadata_hash_and_opt_in_without_an_account(tmp_path,monkeypatch):
    c=context(tmp_path); packet,calls=saved_packet(c,monkeypatch)
    report=v.cold_saved(c)
    assert calls[0]==('read',c.RECOVERY/'packets/W0-BASE','manifest')
    assert calls[1][0]=='audit' and calls[1][-1] is True and calls[1][3] is packet
    assert report['status']=='PASS' and report['native_calls']==report['source_checkpoint_reads']==0
    assert report['report']['valuation']=='parent-oracle'


@pytest.mark.parametrize('mutation',['metadata','manifest','request','wheel','capture','provenance'])
def test_cold_action_rejects_changed_packet_custody_before_oracle(tmp_path,monkeypatch,mutation):
    c=context(tmp_path); packet,calls=saved_packet(c,monkeypatch)
    entry=c.docs[c.LANE/'entry.json']; binding=packet.manifest['binding']
    if mutation=='metadata': entry['packet_metadata_sha256']='changed'
    if mutation=='manifest': entry['packet_manifest_sha256']='changed'
    if mutation=='request': binding['request_sha256']='changed'
    if mutation=='wheel': binding['artifact_sha256']='changed'
    if mutation=='capture': binding['closed_capture_sha256']='changed'
    if mutation=='provenance': packet.manifest['provenance']['kind']='synthetic_test'
    with pytest.raises(ValueError,match='VALUATION_PACKET_'): v.cold_saved(c)
    assert not any(call[0]=='audit' for call in calls)


def test_cold_failure_is_not_promoted_to_pass(tmp_path,monkeypatch):
    from tools.q121_runtime.limited165 import native_case
    c=context(tmp_path); saved_packet(c,monkeypatch)
    monkeypatch.setattr(native_case,'audit_saved_case',lambda *a,**k:dict(status='FAIL_RETAINED'))
    with pytest.raises(ValueError,match='COLD_AUDIT_NOT_PASS'): v.cold_saved(c)


def test_pure_and_cold_must_pass_before_staging_or_any_unused_case(tmp_path):
    c=context(tmp_path)
    c.docs[c.LANE/'pure/receipt.json']=dict(status='PASS')
    c.docs[c.LANE/'commands/cold/receipt.json']=dict(status='FAIL_RETAINED')
    v.require_predecessors(c,'cold')
    for action in ('stage','identity',*v.UNUSED):
        with pytest.raises(ValueError,match='PRIOR_STAGE_NOT_PASS'): v.require_predecessors(c,action)
    with pytest.raises(ValueError,match='REGISTERED_ACTION'): v.require_predecessors(c,'prepare')


def test_exact_three_prior_accounts_and_only_five_unused_slots(tmp_path,monkeypatch):
    from tools.q121_runtime.limited165 import native_case
    c=context(tmp_path)
    for cid in ('K01','K02','W0-BASE'):
        write_file(c.RECOVERY/'packets',cid+'.financial-call-intent.json',b'{}')
    v._prior_calls(c)
    calls=[]; descriptor=dict(case_id=v.UNUSED[0]); envelope=object(); plan=object()
    monkeypatch.setattr(v,'_inputs',lambda *a:(descriptor,envelope,plan,{}))
    c.resources=lambda:dict(retained_bytes=100,phase_nonraw_bytes=100)
    for action in v.ORDER[:4]:
        path=c.LANE/('pure' if action=='pure' else 'commands/'+action)/'receipt.json'
        c.docs[path]=dict(status='PASS')
    monkeypatch.setattr(native_case,'run_case',lambda *a,**k:calls.append((a,k)) or dict(status='PASS'))
    assert v.financial(c,v.UNUSED[0])['status']=='PASS'
    assert calls[0][0][:3]==(descriptor,envelope,plan) and calls[0][1]==dict(expected_unpriceable=True)
    assert calls[0][0][3]==c.LANE/'packets'/v.UNUSED[0]
    for cid in ('K01','K02','W0-BASE'):
        with pytest.raises(ValueError,match='NO_COMPLETED_ACCOUNT_REPLAY'): v.financial(c,cid)
    write_file(c.LANE/'packets',v.UNUSED[0]+'.financial-call-intent.json',b'{}')
    with pytest.raises(ValueError,match='FIVE_UNUSED_CALLS_ONLY'): v.financial(c,v.UNUSED[0])
    write_file(c.INITIAL/'packets','W1-GAP.financial-call-intent.json',b'{}')
    with pytest.raises(ValueError,match='EXACT_THREE_PRIOR_CALLS'): v._prior_calls(c)


def test_resource_accounting_keeps_prior_source_and_both_execution_lanes(tmp_path,monkeypatch):
    from tools.q121_runtime import actual165_execute as harness
    c=context(tmp_path); c.PRIOR=c.PHASE/'certificate'
    write_file(c.LANE,'entry.json',b'{}')
    for name in ('ROOT','PHASE','INITIAL','RECOVERY','LANE','SCRATCH','PRIOR'):
        monkeypatch.setattr(harness,name,getattr(c,name))
    monkeypatch.setattr(harness,'CONTEXT','valuation')
    sizes={c.LANE:100,c.INITIAL:200,c.RECOVERY:300,c.LANE/'pure':400}
    monkeypatch.setattr(harness,'scratch_bytes',lambda path:sizes.get(path,0))
    monkeypatch.setattr(harness,'load',lambda path:dict(resources=dict(combined_source_proof_bytes=1)))
    report=harness.resources(False)
    assert report['combined_source_proof_bytes']==v.PRIOR_SOURCE_BYTES+(c.LANE/'entry.json').stat().st_blocks*512+400
    assert report['retained_bytes']==600
    assert v.SOURCE_SECONDS==453.95143706897466 and v.EXECUTION_SECONDS==326.235311770346


def test_runner_preserves_no_retry_before_starting_a_command(tmp_path,monkeypatch):
    from tools.q121_runtime import actual165_execute as harness
    c=context(tmp_path); (c.LANE/'pure').mkdir(parents=True)
    monkeypatch.setattr(harness,'LANE',c.LANE)
    monkeypatch.setattr(harness,'ORDER',v.ORDER)
    monkeypatch.setattr(harness,'verify',lambda:{})
    with pytest.raises(ValueError,match='NO_RETRY'): harness.run('pure')


def test_context_has_exact_order_focused_tests_and_cold_native_denial():
    from tools.q121_runtime import actual165_execute as harness
    assert v.ORDER==('pure','cold','stage','identity','W0-COMPETE','W0-GAP','W1-BASE','W1-COMPETE','W1-GAP')
    assert v.TESTS==('tests/liquidity_q121165/test_expected_unpriceable.py',
                     'tests/liquidity_q121165/test_actual_valuation_harness.py')
    tree=ast.parse(Path(harness.__file__).read_text())
    worker=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='worker')
    assignment=next(node for node in worker.body if isinstance(node,ast.Assign)
                    and any(isinstance(t,ast.Name) and t.id=='cold' for t in node.targets))
    assert ast.literal_eval(assignment.value.comparators[0])==('pure','prepare','cold')
    run=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='run')
    cap=next(node for node in run.body if isinstance(node,ast.Assign)
             and any(isinstance(t,ast.Name) and t.id=='cap' for t in node.targets))
    assert ast.literal_eval(cap.value.test.comparators[0])==('pure','prepare','cold')
    assert {Path(harness.__file__).name,Path(v.__file__).name}=={'actual165_execute.py','actual165_valuation.py'}
