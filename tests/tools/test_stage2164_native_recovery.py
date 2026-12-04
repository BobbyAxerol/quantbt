"""Recovery is an explicit cold witness, not permission to retry finance."""
import json

import pytest

from tools.q121_runtime import qualify as q
from tools.q121_runtime import stage2164_native_guard as guard
from tools.q121_runtime import stage2164_native_recovery as recovery


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True))


@pytest.fixture
def saved(tmp_path, monkeypatch):
    lane=tmp_path/'lane'
    monkeypatch.setattr(q,'ROOT',tmp_path)
    monkeypatch.setattr(guard,'ROOT',tmp_path)
    monkeypatch.setattr(guard,'LANE',lane)
    monkeypatch.setattr(recovery,'AUTHORITY',tmp_path/'authority.json')
    first=lane/'stat_arb_pair-base-family'
    pins={}
    for i in range(14):
        path=first/f'preserved-{i:02}.json'
        write(path,dict(status='FAIL_RETAINED',i=i))
        pins[str(path.relative_to(tmp_path))]=q.digest(path)
    old=tmp_path/'docs/upgrades/q121-16-4/stage2_native_recovery.json'
    write(old,dict(status='original clock-only approval'))
    prior={}
    for i in range(5):
        path=lane/'commands/reconcile-first-01'/f'failure-{i}.json'
        write(path,dict(status='FAIL_RETAINED'))
        prior[str(path.relative_to(tmp_path))]=q.digest(path)
    grant=dict(schema='quantbt.q121164.stage2_native_recovery.v2',
        status='OWNER_APPROVED_FULL_COLD_RECONCILIATION_THEN_SEVEN_IF_PASS',
        case='stat_arb_pair-base-family',failed_command='pair-base-family',
        reconciliation_command='reconcile-first-02',maximum_cumulative_native_sessions=8,
        maximum_total_seconds=1200,read_only_diagnosis_charge_seconds=5,
        no_financial_rerun=True,protected_pins=pins,prior_authority_sha256=q.digest(old),
        protected_prior_reconciliation_pins=prior)
    write(recovery.AUTHORITY,grant)
    return first,grant


def test_authority_preserves_exact_failed_packet_and_budget(saved):
    first,grant=saved
    assert recovery.authority()==grant
    assert recovery.recovered(first) is False
    assert recovery.recovered(first.with_name('cross_exchange-base-family')) is False
    assert all(json.loads(p.read_bytes())['status']=='FAIL_RETAINED' for p in first.iterdir())


@pytest.mark.parametrize('name,value',[
    ('status','PASS'),('case','cross_exchange-base-family'),('no_financial_rerun',False),
    ('maximum_cumulative_native_sessions',9),('maximum_total_seconds',1201),
    ('read_only_diagnosis_charge_seconds',0),('maximum_cumulative_native_sessions',True),
])
def test_unapproved_scope_cannot_authorize_recovery(saved,name,value):
    _first,grant=saved
    write(recovery.AUTHORITY,grant|{name:value})
    with pytest.raises(ValueError,match='owner-approved'):recovery.authority()


def test_modified_failed_receipt_is_rejected_not_reinterpreted(saved):
    first,_grant=saved
    write(first/'preserved-00.json',dict(status='PASS'))
    with pytest.raises(ValueError,match='first failure changed'):recovery.authority()


def qualified(saved,monkeypatch):
    first,grant=saved
    output=guard.LANE/'commands/reconcile-first-02'
    source={'tools/current.py':'pinned'}
    write(output/'source-pins.json',source)
    write(output/'oracle.json',dict(wallets='independent'))
    cold=dict(status=recovery.PASS,protected_pins=grant['protected_pins'],
        authority_sha256=q.digest(recovery.AUTHORITY),oracle_sha256=q.digest(output/'oracle.json'),
        pure_boundary=dict(status='PASS_PURE_BOUNDARY'))
    write(output/'cold.json',cold)
    parent=dict(status='PASS',source_unchanged=True,new_native_sessions=0,
        source_pins_sha256=q.digest(output/'source-pins.json'),
        output_sha256={'cold.json':q.digest(output/'cold.json')})
    write(output/'receipt.json',parent)
    monkeypatch.setattr(guard,'source_pins',lambda:source)
    from tools.q121_runtime import campaign164_store
    monkeypatch.setattr(campaign164_store,'read_bundle',lambda folder:None)
    return first,output,parent,cold


def test_cold_success_is_separate_from_original_failed_output(saved,monkeypatch):
    first,output,_parent,_cold=qualified(saved,monkeypatch)
    assert recovery.recovered(first)
    assert (output/'oracle.json').is_file()
    assert all(json.loads(p.read_bytes())['status']=='FAIL_RETAINED' for p in first.iterdir())


@pytest.mark.parametrize('field,value',[
    ('status','FAIL_RETAINED'),('source_unchanged',False),('new_native_sessions',1),
    ('source_pins_sha256','wrong'),('output_sha256',{}),
])
def test_cold_parent_or_source_mismatch_fails_closed(saved,monkeypatch,field,value):
    first,output,parent,_cold=qualified(saved,monkeypatch)
    write(output/'receipt.json',parent|{field:value})
    with pytest.raises(ValueError,match='custody incomplete'):recovery.recovered(first)


@pytest.mark.parametrize('field,value',[
    ('status','PASS'),('authority_sha256','wrong'),('oracle_sha256','wrong'),
    ('protected_pins',{}),('pure_boundary',dict(status='FAIL_RETAINED')),
])
def test_cold_receipt_tamper_rejects_even_if_parent_digest_is_refreshed(saved,monkeypatch,field,value):
    first,output,parent,cold=qualified(saved,monkeypatch)
    write(output/'cold.json',cold|{field:value})
    write(output/'receipt.json',parent|{'output_sha256':{'cold.json':q.digest(output/'cold.json')}})
    with pytest.raises(ValueError,match='custody incomplete'):recovery.recovered(first)


def test_unrelated_failed_command_never_uses_first_case_exception(saved,monkeypatch):
    _first,_output,_parent,_cold=qualified(saved,monkeypatch)
    assert not guard.finance_command_accepted(guard.LANE/'commands/other',{},dict(status='FAIL_RETAINED'),{})
