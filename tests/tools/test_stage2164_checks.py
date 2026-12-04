from dataclasses import replace
import pytest
from test_stage2164_pair import trending
from test_spot164_facts import changed
from tools.q121_runtime.stage2164_pair import make_pair_pilot
from tools.q121_runtime.stage2164_checks import inspect_pair


@pytest.mark.parametrize('scenario',['base','adverse'])
def test_full_pair_request_is_admitted_with_explicit_conditional_output_bound(scenario):
    market=trending();result=inspect_pair(market,make_pair_pilot(market,scenario))
    assert result['status']=='PASS_PAIR_PURE_NOT_EXECUTED'
    assert result['conditional_snapshots_bound']<=12000
    assert result['conditional_history_numeric_bytes_bound']<5*1024**2
    assert result['financial_accounting']=='NATIVE_PILOT_NOT_RUN'


def test_override_does_not_keep_a_qualified_request_identity():
    market=trending();pilot=make_pair_pilot(market)
    with pytest.raises(ValueError,match='override'):
        inspect_pair(market,replace(pilot,principal_count=pilot.principal_count+1))


def test_stage1_excessive_band_is_not_silently_reintroduced():
    market=trending();pilot=make_pair_pilot(market)
    first=replace(pilot.request.order_bundle.instruments[0],upper_price_ticks=10**12)
    bundle=replace(pilot.request.order_bundle,instruments=(first,pilot.request.order_bundle.instruments[1]))
    with pytest.raises(ValueError):
        inspect_pair(market,replace(pilot,request=replace(pilot.request,order_bundle=bundle)))


def test_source_outside_prefix_band_is_blocked_not_clipped():
    market=changed(trending(),value='99999')
    with pytest.raises(ValueError,match='band'):
        inspect_pair(market,make_pair_pilot(market))
