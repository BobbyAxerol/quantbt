"""Stage3 routing, fixed seals, bounded policy and full cold transport tests."""
from dataclasses import asdict
import json
from types import SimpleNamespace as NS

import numpy as np
import pytest

from tools.q121_runtime import stage3164_native_guard as guard
from tools.q121_runtime.stage3164_calendar import make_calendar
from tools.q121_runtime.stage3164_native_inputs import sources_and_pilot,RecordedPolicy,reconcile_policy
from tools.q121_runtime.stage3164_native_packet import ARRAYS,FIELDS,write_packet,read_packet,read_extra
from tools.q121_runtime.stage3164_packet import hand_result
from tools.q121_runtime.stage3164_shared import make_shared
from tools.q121_runtime.stage3164_native_oracle import require_behavior,audit
from tests.tools.test_spot164_facts import market as synthetic_spot_market
from tests.tools.test_stage3164_requests import synthetic_calendar_request


@pytest.mark.parametrize('family',['calendar_spread','portfolio'])
@pytest.mark.parametrize('scenario',['base','adverse'])
def test_original_four_complete_intents_still_match_source_spec_policy(family,scenario):
    market,pilot,encoded=sources_and_pilot(family,scenario)
    assert market.identity and encoded and pilot.family==family
    assert pilot.new_strategy() is not pilot.new_strategy()


def context(at,ident,*,near=0,far=0,eth=50_000_000,btc=0,reserved=0,ccy=3):
    return NS(received_at=at,decision_id=ident,
        known_position_count=lambda a,i:(near,far)[i],
        known_balance_count=lambda a,c,b:reserved if b==1 else ((0,eth,btc)[c] if b==0 else 0))


@pytest.mark.parametrize('family',['calendar_spread','portfolio'])
def test_recorded_policy_replays_from_received_facts_without_finance(family, synthetic_calendar_request):
    pilot = (make_calendar(synthetic_calendar_request) if family == 'calendar_spread'
             else make_shared(synthetic_spot_market()))
    r = RecordedPolicy(pilot)
    s = pilot.policy_setup
    r.on_order_event(context(s.entry_at-1,1,ccy=len(pilot.request.currencies)))
    r.on_order_event(context(s.entry_at,2))
    if family=='calendar_spread':
        r.on_order_event(context(s.entry_at+1,3,near=5))
        r.on_order_event(context(s.exit_at,4,near=5,far=-5))
        r.on_order_event(context(s.exit_at+1,5,near=0,far=-5))
    else:
        r.on_order_event(context(s.cancel_at,3))
        r.on_order_event(context(s.exit_at,4,eth=50_030_000,btc=300))
    evidence=json.loads(json.dumps(r.snapshot()))
    assert reconcile_policy(pilot,evidence)['status']=='RECONCILED_RECEIVED_POLICY_ONLY'
    evidence['records'][-1]['commands'][0]['demand_count']+=1
    with pytest.raises(ValueError,match='saved command'):reconcile_policy(pilot,evidence)


def fixture():
    result=hand_result(True);native=result.native
    for name in ARRAYS:
        dtype=np.bool_ if name.endswith('_valid') else np.float64 if name in (
            'account_nav','position_posting_basis','product_trace_basis','product_trade_basis',
            'product_risk_values','product_profile_strike','product_scenario_values','risk_unit_values') else np.int64
        setattr(native,name,np.empty(0,dtype=dtype))
    native.reservation_metadata_u64=np.array([2**63+1,2**64-1],dtype=np.uint64)
    native.product_profile_metadata=np.array([0,0,0,0,19,20,20,20,25],dtype=np.int64)
    native.product_trace_basis=np.array([-0.0,np.nan])
    for name in FIELDS:setattr(native,name,None)
    native.schema_version=1;native.product_status=['HAND_ONLY_NOT_OBSERVED'];native.valuation_issues=[]
    native.risk_discrepancies=[];native.risk_summary=lambda:None
    return result


def test_extra_native_product_wallet_reservation_fields_roundtrip_exact(tmp_path):
    original=fixture();out=tmp_path/'case';out.mkdir()
    entry=dict(request=' {"hand_only":true,"amount":1.00}\n')
    write_packet(out,original,store_dir=tmp_path/'blobs',entry=entry,policy=dict(hand_only=True))
    restored=read_packet(out);manifest,header,arrays=read_extra(out)
    for name in ARRAYS:
        a,b=getattr(original.native,name),getattr(restored.native,name)
        assert a.dtype==b.dtype and a.shape==b.shape and a.tobytes()==b.tobytes()
    assert restored.native.product_status==['HAND_ONLY_NOT_OBSERVED']
    assert restored.native.reservation_metadata_u64.tolist()==[2**63+1,2**64-1]
    assert len(manifest['arrays'])==len(ARRAYS)


def test_extra_object_dtype_refused_without_loading_pickle(tmp_path):
    result=fixture();result.native.product_status=[]
    result.native.product_trace_basis=np.array([object()],dtype=object)
    out=tmp_path/'bad';out.mkdir()
    with pytest.raises(ValueError,match='object'):
        write_packet(out,result,store_dir=tmp_path/'blobs',entry=dict(request='{}'),policy={})


def test_extra_missing_array_roster_or_corrupt_blob_never_silently_drops(tmp_path):
    out=tmp_path/'case';out.mkdir()
    write_packet(out,fixture(),store_dir=tmp_path/'blobs',entry=dict(request='{}'),policy={})
    path=out/'stage3-native-extra.json';manifest=json.loads(path.read_bytes())
    blob=tmp_path/'blobs'/(manifest['blobs']['arrays']['encoded_sha256']+'.blob')
    blob.chmod(0o600)  # Deliberately corrupt this test-owned immutable-store fixture.
    blob.write_bytes(blob.read_bytes()+b'corrupt')
    with pytest.raises(ValueError):read_packet(out)


def test_behavior_and_accounting_are_not_inactive_account_acceptance():
    p=NS(family='calendar_spread',scenario='base')
    valid=dict(observations_checked=2,original_fills=4,terminal_position_lots=[0,0])
    assert require_behavior(valid,p)
    for patch in ({'original_fills':0},{'terminal_position_lots':[1,0]}):
        with pytest.raises(ValueError):require_behavior(valid|patch,p)
    with pytest.raises(ValueError):audit(None,None,'unregistered')
