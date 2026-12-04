"""Canonical source custody and bounded feedback; no native import/execution."""
from dataclasses import asdict
from hashlib import sha256
import json
from types import SimpleNamespace as NS
import pytest
from quantbt.contracts._shared import canonical_json
from tools.q121_runtime import stage2164_native_inputs as inputs
from tools.q121_runtime.campaign164_store import BlobStore
from tools.q121_runtime.stage2164_pair import make_pair_pilot, EXIT, MS
from test_stage2164_pair import trending
from test_stage2164_venue import sources


def original(tmp_path,monkeypatch):
    market=trending();daily=sources()[1];pilot=make_pair_pilot(market)
    store=BlobStore(tmp_path/'requests',max_store_bytes=2*1024**2)
    encoded=canonical_json(pilot.request).encode()
    row=dict(family=pilot.family,scenario='base',request_sha256=sha256(encoded).hexdigest(),spec_sha256=pilot.spec.fingerprint,
        request_ref=store.put(encoded),spec_ref=store.put(canonical_json(pilot.spec).encode()),
        policy_ref=store.put(canonical_json(pilot.policy_setup).encode()),
        decisions=json.loads(canonical_json([dict(view=asdict(v),fingerprint=f) for v,f in pilot.decisions])))
    gate=dict(market_custody_identity=market.identity,daily_custody_identity=daily.identity,requests=[row])
    monkeypatch.setattr(inputs,'original_gate',lambda:(tmp_path/'gate.json',gate))
    return market,daily,pilot,encoded,gate


def test_full_request_spec_policy_and_consumed_view_are_exact_seals(tmp_path,monkeypatch):
    market,daily,pilot,encoded,_=original(tmp_path,monkeypatch)
    assert inputs.sealed_pilot(market,daily,'stat_arb_pair','base')==(pilot,encoded)


@pytest.mark.parametrize('fault',['source','request','spec','policy','decision'])
def test_partial_hash_or_wrong_source_is_not_a_compatible_reuse(tmp_path,monkeypatch,fault):
    market,daily,pilot,encoded,gate=original(tmp_path,monkeypatch)
    if fault=='source':gate['daily_custody_identity']='a'*64
    elif fault=='request':gate['requests'][0]['request_sha256']='a'*64
    elif fault=='spec':gate['requests'][0]['spec_sha256']='a'*64
    elif fault=='policy':gate['requests'][0]['policy_ref']=gate['requests'][0]['spec_ref']
    else:gate['requests'][0]['decisions'][0]['view']['prices']=[]
    with pytest.raises(ValueError):inputs.sealed_pilot(market,daily,'stat_arb_pair','base')


def test_callback_record_does_not_become_an_account_or_repeat_exit(tmp_path,monkeypatch):
    _,_,pilot,_,_=original(tmp_path,monkeypatch);recorded=inputs.RecordedPolicy(pilot)
    with pytest.raises(ValueError):recorded.audit()
    values={0:0,1:0,3:1000000,4:1}
    context=NS(received_at=EXIT+MS,decision_id=1,known_balance_count=lambda a,c,b:values.get(b,0))
    commands=recorded.on_order_event(context)
    assert len(commands)==1 and recorded.audit()['exit']['commands'][0]['side']==1
    assert recorded.on_order_event(context)==() and recorded.calls==2
    assert recorded.audit()['exit']['received_at']==EXIT+MS


def test_driver_rejects_unowned_execution_before_reading_source(monkeypatch):
    from tools.q121_runtime import stage2164_native_execute as execute
    monkeypatch.delenv('Q121_STAGE2_NATIVE_OWNER',raising=False)
    with pytest.raises(ValueError,match='serial guard'):execute.run('stat_arb_pair','base','family')
