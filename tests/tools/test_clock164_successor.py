"""Clock amendment, causal negatives and two-slot controls; no native calls."""
from copy import deepcopy
from dataclasses import replace
import json

import pytest

from tools.q121_runtime import clock164_guard as owner
from tools.q121_runtime.clock164_inputs import amend, corrected, prove_patch, validate_sources
from tools.q121_runtime.stage3164_shared import make_shared
from tests.tools.test_spot164_facts import market


@pytest.fixture(scope='module')
def pilots():
    # These controls mutate typed source fields on a literal synthetic tape.
    tape = market()
    return {scenario: make_shared(tape, scenario) for scenario in ('base', 'adverse')}


@pytest.mark.parametrize('scenario',['base','adverse'])
def test_only_approved_field_changes_and_old_snapshots_stay_identical(pilots,scenario):
    from quantbt.contracts._shared import canonical_json
    old=pilots[scenario];before=canonical_json(old);new=amend(old)
    proof=prove_patch(old,new)
    assert canonical_json(old)==before
    assert proof['prefix_identity_unchanged'] and proof['all_other_request_and_policy_fields_unchanged']
    assert len(proof['changes'])==(scenario=='adverse')
    assert validate_sources(new)['violations']==[]
    if scenario=='base':assert new is old
    else:
        assert proof['changes'][0]['before']==40001 and proof['changes'][0]['after']==30000
        assert [e.source_sequence for e in old.request.order_bundle.opportunities if e.event_id==40001]==[40001]


@pytest.mark.parametrize('field,value',[
    ('source_sequence',30002),('economic_at',1),('available_at',2),('received_at',3),
    ('price_ticks',1),('lots',2),('liquidity_id',40002),('event_id',40002),('microstep',1)])
def test_amendment_cannot_change_price_capacity_identity_clock_or_unapproved_sequence(pilots,field,value):
    old=pilots['adverse'];new=amend(old);bundle=new.request.order_bundle
    def changed(e):
        if e.event_id!=40001:return e
        replacement=e.available_at-1 if field=='available_at' else e.received_at+1 if field=='received_at' else value
        return replace(e,**{field:replacement})
    quotes=tuple(changed(e) for e in bundle.opportunities)
    changed=replace(new,request=replace(new.request,order_bundle=replace(bundle,opportunities=quotes)))
    with pytest.raises(ValueError,match='only the approved'):prove_patch(old,changed)


@pytest.mark.parametrize('fault',['duplicate-id','duplicate-sequence','retrograde','conflicting-source','future-clock'])
def test_full_external_source_gate_rejects_duplicates_conflicts_and_retrograde(pilots,fault):
    new=amend(pilots['adverse']);bundle=new.request.order_bundle;quotes=bundle.opportunities
    event=quotes[0]
    if fault=='duplicate-id':quotes=quotes+(event,)
    elif fault=='duplicate-sequence':quotes=quotes+(replace(event,event_id=60001),)
    elif fault=='retrograde':quotes=tuple(replace(e,source_sequence=40001) if e.event_id==40001 else e for e in quotes)
    elif fault=='conflicting-source':quotes=quotes+(replace(event,source_id=9,price_ticks=event.price_ticks+1),)
    else:
        with pytest.raises(ValueError,match='event times'):
            replace(event,available_at=event.received_at+1)
        return
    altered=replace(new,request=replace(new.request,order_bundle=replace(bundle,opportunities=quotes)))
    with pytest.raises(ValueError):validate_sources(altered)


def test_original_adverse_still_invalid_and_cannot_be_amended_twice(pilots):
    with pytest.raises(ValueError,match='retrograde'):validate_sources(pilots['adverse'])
    with pytest.raises(ValueError,match='exact original'):amend(amend(pilots['adverse']))


def test_exact_grant_and_eight_plus_two_not_reset():
    grant=owner.shared.read_json(owner.ADMISSION)
    assert owner.validate_grant(grant) is grant
    assert grant['original_native_sessions']==8 and grant['maximum_cumulative_stage3_sessions']==10
    for key,value in [('maximum_native_sessions',3),('original_native_sessions',0),('maximum_total_seconds',601),
        ('numeric_threads',True),('native_wheel_sha256','0'*64),('maximum_builds',1),('maximum_network_requests',1)]:
        with pytest.raises(ValueError):owner.validate_grant(grant|{key:value})


def test_two_slots_refuse_base_prior_ledgers_duplicate_failed_or_third_call(monkeypatch,tmp_path):
    monkeypatch.setattr(owner,'ROOT',tmp_path);monkeypatch.setattr(owner,'LANE',tmp_path/'clock')
    monkeypatch.setattr(owner,'validate_grant',lambda _:None)
    monkeypatch.setattr(owner.shared,'read_json',lambda p:json.loads(p.read_text()) if p.is_file() else {})
    monkeypatch.setenv('Q121_SHARED_CLOCK_OWNER','APPROVED_SERIAL_GUARD')
    ledger=owner.LANE/'native-session-intents';ledger.mkdir(parents=True)
    with pytest.raises(ValueError):owner.case_key('portfolio','base','family')
    with pytest.raises(ValueError):owner.admit_session(owner.base.LANE/'native-session-intents','portfolio-adverse-family')
    for i,facade in enumerate(owner.FACADES,1):
        key=owner.case_key('portfolio','adverse',facade)
        assert owner.admit_session(ledger,key)==i
        folder=owner.LANE/key;folder.mkdir()
        receipt=folder/'receipt.json';receipt.write_text(json.dumps({'status':'FAIL_RETAINED'}))
        (ledger/f'{i:02}.json').write_text(json.dumps({'key':key,'output':str(folder.relative_to(tmp_path))}))
        with pytest.raises(ValueError):owner.admit_session(ledger,'portfolio-adverse-generic')
        receipt.write_text(json.dumps({'status':owner.FINANCE_PASS}))
        with pytest.raises(ValueError):owner.admit_session(ledger,key)
    with pytest.raises(ValueError):owner.admit_session(ledger,'portfolio-adverse-family')


def test_full_base_evidence_reused_without_native_import_or_rerun():
    import sys
    from tools.q121_runtime.clock164_readback import reuse_base
    assert '_quantbt_native' not in sys.modules
    proof=reuse_base()
    assert proof['full_facade_comparisons']==1 and proof['new_native_sessions']==0
    assert all(row['reused'] and row['oracle']['original_fills']==4 for row in proof['cases'])
    assert '_quantbt_native' not in sys.modules


def test_child_binds_handlers_lazily_before_pure_boundary():
    import ast
    from pathlib import Path
    from tools.q121_runtime import clock164_child
    tree=ast.parse(Path(clock164_child.__file__).read_text())
    modules=[node.module for node in tree.body if isinstance(node,ast.ImportFrom)]
    assert 'clock164_inputs' not in modules and 'clock164_readback' not in modules
    assert callable(clock164_child.preflight) and callable(clock164_child.run)


def test_saved_adverse_fill_retains_latest_pending_cancel_command_not_place_id():
    from tools.q121_runtime.stage3164_native_packet import read_packet
    from tools.q121_runtime.family164_oracle import _array
    from tools.q121_runtime.stage3164_shared_actual import audit
    _,pilot,_=corrected('portfolio','adverse')
    result=read_packet(owner.LANE/'portfolio-adverse-family');order=result.native.order_execution
    ids=_array(order,'report_ids',6,kind='iu');codes=_array(order,'report_codes',2,kind='iu')
    times=_array(order,'report_times',3,kind='i')
    late=[i for i,row in enumerate(ids) if int(codes[i,0])==3 and int(row[2])==201
        and pilot.policy_setup.cancel_at<int(times[i,0])<pilot.policy_setup.cancel_at+1_000_000]
    assert len(late)==1 and int(ids[late[0],3])==301
    assert int(ids[late[0],1])==201*256 and int(ids[late[0],4])==1
    assert audit(result,pilot.request)['status'].startswith('RECONCILED')
