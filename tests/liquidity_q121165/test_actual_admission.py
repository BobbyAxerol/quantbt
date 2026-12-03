"""Exact case authorization and metadata refinement, with native denied."""
from dataclasses import FrozenInstanceError, replace
import hashlib
import subprocess
from types import SimpleNamespace as NS

import pytest

from tools.q121_runtime.campaign164_store import json_object
from tools.q121_runtime.limited165.actual_admission import (
    CASES, ROOT, ActualAdmission, bounded_plan, control_plan, inventory,
    metadata_literal_limit, source_admission, restore_descriptor,
)
from tools.q121_runtime.limited165.actual_counts import derive
from tools.q121_runtime.limited165.actual_domains import plan_for
from tools.q121_runtime.limited165.request import controls, typed


@pytest.mark.parametrize('case_id', CASES)
def test_all_six_fixed_metadata_domains_fit_without_changing_packet_limits(case_id):
    raw,sha=inventory(case_id); counts=derive(raw)
    before=plan_for(counts,ROOT); after=bounded_plan(counts)
    a=source_admission(case_id)
    assert a.inventory_sha256==sha and a.capture_plan_sha256==after.identity
    assert after.preflight()['status']=='DECLARED_WIRE_DOMAIN_FITS'
    assert after.preflight()['array_bytes']==before.preflight()['array_bytes']
    assert after.preflight()['array_count']==before.preflight()['array_count']==123
    assert after.native==before.native and after.masks==before.masks
    assert after.preflight()['header_bytes']<=262144
    assert not after.preflight()['actual_source_certified']
    with pytest.raises(FrozenInstanceError):
        a.artifact_sha256='0'*64


def test_metadata_bound_comes_from_the_fixed_adapter_dictionaries(tmp_path):
    profile = "a2c183b2c755a1d6e6d1dc2976a0ca6176633ca6"
    adapters = "src/quantbt/backends"
    expected = {
        "financial_replay_adapter.py": "72df28fb847d432f2895a1978d9d457e6ba811e05ac1a37f88b6839fdb661190",
        "financial_order_adapter.py": "a79b0a97e73bf8607ca8661cc2dff8120a482b332c6f2b645aacd8a78adcf1d0",
    }
    (tmp_path / adapters).mkdir(parents=True)
    for name, digest in expected.items():
        relative = f"{adapters}/{name}"
        raw = subprocess.check_output(["git", "show", f"{profile}:{relative}"], cwd=ROOT)
        assert hashlib.sha256(raw).hexdigest() == digest
        (tmp_path / relative).write_bytes(raw)
    assert 0 < metadata_literal_limit(tmp_path) <= 128
    with pytest.raises(ValueError, match="single declared metadata dictionary"):
        metadata_literal_limit()


def test_restored_fx_arrays_preserve_hash_and_do_not_alias_mutable_json():
    value={'fx':[dict(payload=[1,250],causes=[12],fees=[])]}
    result=restore_descriptor(value)
    assert result['fx'][0]['payload']==(1,250) and result['fx'][0]['causes']==(12,)
    value['fx'][0]['payload'][0]=0
    assert result['fx'][0]['payload']==(1,250)


@pytest.mark.parametrize('base,fx,nav,valid',[
    (0,None,200.0,True), (2,100.0,400.0,True), (2,None,None,False),
])
def test_independent_terminal_nav_keeps_missing_fx_separate_from_zero_base(base,fx,nav,valid):
    from tools.q121_runtime.limited165.native_case import _valuation
    from tools.q121_runtime.limited165.cold import SpotUnits
    from quantbt.core.financial_replay import FinancialPrice
    u=SpotUnits(0,0,1,0,'1','1','1','1','0',200,0,30)
    price=None if fx is None else FinancialPrice(fx,0,0,maximum_age_ns=30)
    envelope=NS(financial=NS(fx=(FinancialPrice(1.0,0,0),price)))
    native=NS(nav=nav,account_ids=[0],account_nav_valid=[valid],account_nav=[nav or 0.0])
    money=dict(acquired_base_counts=base,principal_counts=0,fee_counts=0)
    result=_valuation(native,{'fx':[]},envelope,money,u)
    assert result['status']==('PASS' if valid else 'PASS_EXPECTED_UNAVAILABLE')
    if not valid:
        native.nav=200.0
        with pytest.raises(ValueError,match='must invalidate NAV'):
            _valuation(native,{'fx':[]},envelope,money,u)


def test_original_held_default_is_not_silently_relabelled():
    desc={'execution_readiness':'HELD_ACTUAL_FX_OUTPUT_BOUND'}
    with pytest.raises(ValueError,match='HELD_ACTUAL_FX_OUTPUT_BOUND'):
        typed(desc)
    assert desc=={'execution_readiness':'HELD_ACTUAL_FX_OUTPUT_BOUND'}
    with pytest.raises(ValueError,match='ACTUAL_ADMISSION_TYPE_OR_DOMAIN'):
        typed(desc,authorization=object())


@pytest.mark.parametrize('field,value',[
    ('descriptor_sha256','0'*64),('inventory_sha256','0'*64),
    ('capture_plan_sha256','0'*64),('artifact_sha256','0'*64),
])
def test_forged_admission_cannot_authorize_a_descriptor(field,value):
    auth=replace(source_admission('W0-BASE'),**{field:value})
    with pytest.raises(ValueError,match='source admission binding'):
        auth.verify_descriptor({'execution_readiness':'HELD_ACTUAL_FX_OUTPUT_BOUND'})


def test_unknown_case_and_fake_source_are_rejected():
    with pytest.raises(ValueError,match='registered source case'):
        source_admission('unregistered')
    with pytest.raises(ValueError,match='source admission binding'):
        source_admission('W1-GAP').verify_descriptor({'execution_readiness':'HELD_ACTUAL_FX_OUTPUT_BOUND'})
    with pytest.raises(ValueError,match='ACTUAL_ADMISSION_REQUIRES_ORIGINAL_HELD_DESCRIPTOR'):
        typed({'execution_readiness':'fake-PASS'},authorization=source_admission('W0-BASE'))


@pytest.mark.parametrize('index',[0,1])
def test_exact_synthetic_control_stays_cold_and_mutation_is_not_authorized(index):
    tasks=json_object((ROOT/'docs/upgrades/q121-16-5/limited_pilot_task_manifest.json').read_bytes())
    d=controls(tasks)[index]
    plan=control_plan(d)
    assert plan.preflight()['status']=='DECLARED_WIRE_DOMAIN_FITS'
    request=typed(d,control=True)
    assert request.financial.retention=='audit'
    bad=dict(d,end=d['end']+1)
    with pytest.raises(ValueError,match='exact registered synthetic control'):
        control_plan(bad)
