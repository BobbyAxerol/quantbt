"""Version, immutable source roles and public preparation;0accounts."""
from dataclasses import replace
import pickle
import pandas as pd
import pytest
from quantbt.core.close_ingress import CloseIngressOHLCV1,migrate_legacy_order_commands
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
from quantbt.core.event_contracts import get_event_clock_contract
from quantbt.core.orders import OrderCommand
from quantbt.core.schema import OrderSide,OrderType

def fixture():
    idx=pd.date_range('2026-01-01',periods=4,freq='1h',tz='UTC').as_unit('ns')
    openings=tuple(int(t)-3600_000_000_000 for t in idx.asi8)
    return idx,openings,CloseIngressOHLCV1(openings,'OHLC')
def test_close_clock_is_additive_and_retains_exact_v4_bundle():
    _,openings,profile=fixture();base=ChronologicalOHLCV1(openings,'OHLC')
    assert get_event_clock_contract(base).contract_code==4
    assert get_event_clock_contract(base).registry_fingerprint=='3ce1a8cff2188f13a8f83576d5ea437e561fbae977b565057537032d4aa7d952'
    clock=get_event_clock_contract(profile);assert clock.contract_code==5
    assert 'CLOSE_COMMANDS' in clock.phase_sequence and profile.fingerprint!=base.fingerprint
    assert profile.to_metadata()['new_command_history']=='remaining_close_point_only'
    with pytest.raises(ValueError,match='immutable'):
        get_event_clock_contract(replace(clock,contract_version=6))
def test_close_profile_pickle_cannot_silently_become_open_ingress():
    _,_,profile=fixture();restored=pickle.loads(pickle.dumps(profile))
    assert type(restored) is CloseIngressOHLCV1 and restored.to_metadata()==profile.to_metadata()
@pytest.mark.parametrize('source,profile_type',[
    ('event_lifecycle_v2_next_bar_close',CloseIngressOHLCV1),('event_lifecycle_v3_next_open',ChronologicalOHLCV1)])
def test_migration_preserves_effective_order_labels_and_requires_observation_shift_explicitly(source,profile_type):
    idx,opening,_=fixture()
    command=OrderCommand(timestamp=idx[1],symbol='A',side=OrderSide.BUY,order_type=OrderType.MARKET,
        qty=1.,order_id='source',group_id='cycle',strategy_id='alpha')
    args=dict(source_contract=source,opening_ns=opening,path='OLHC')
    effective=migrate_legacy_order_commands([command],idx,timestamp_role='effective_bar_label',**args)
    observed=migrate_legacy_order_commands([command],idx,timestamp_role='observed_close',**args)
    assert type(effective.chronology) is profile_type
    assert effective.commands[0].timestamp==idx[1] and observed.commands[0].timestamp==idx[2]
    assert effective.commands[0].order_id==command.order_id and effective.commands[0].strategy_id=='alpha'
    assert command.timestamp==idx[1]
def test_migration_retains_initial_and_outside_dispositions_without_inventing_commands():
    idx,opening,_=fixture()
    def command(t):return OrderCommand(timestamp=t,symbol='A',side=OrderSide.BUY,order_type=OrderType.MARKET,qty=1.)
    result=migrate_legacy_order_commands([command(idx[0]),command(idx[-1]+pd.Timedelta('1h'))],idx,
        source_contract='event_lifecycle_v2_next_bar_close',timestamp_role='effective_bar_label',opening_ns=opening,path='OHLC')
    assert result.commands==() and [x[-1] for x in result.dispositions]==['INITIAL_SNAPSHOT_NOT_EXECUTABLE','OUTSIDE_TAPE']
    assert len(result.source_commands)==2 and result.calendar_ns==tuple(map(int,idx.asi8))
def test_missing_new_native_transport_refuses_before_account_construction(monkeypatch):
    from quantbt.backends.native_event import NativeEventConfig
    from quantbt.core.schema import AccountConfig
    _,_,profile=fixture()
    monkeypatch.setattr('quantbt.backends._native_event_rust._require_r1_extension',lambda:object())
    with pytest.raises(NotImplementedError,match='transport'):
        NativeEventConfig(account=AccountConfig(initial_capital=1000.),execution_contract=profile,native_backend='rust')
def test_existing_facade_prepares_the_explicit_close_profile_without_an_account():
    from quantbt import QuantBTEndpoint,CloseIngressOHLCV1 as PublicClose
    assert PublicClose is CloseIngressOHLCV1
    _,_,profile=fixture()
    endpoint=QuantBTEndpoint.event_driven_chronological(chronology=profile,input_mode='orders',backend='python',use_funding=False)
    assert type(endpoint.config.execution_contract) is CloseIngressOHLCV1


@pytest.mark.parametrize('workload,mode',[('static_command_tape','static_commands'),('python_callback','python_callback_compat')])
def test_close_profile_has_its_own_additive_workload_descriptor(workload,mode):
    from quantbt.core.native_event_promotion import native_event_workload_id,resolve_native_event_promotion,NativePromotionContext
    identifier=native_event_workload_id(workload=workload,strategy_mode=mode,
        execution_contract_id='event_lifecycle_v5_close_chronological')
    assert identifier=='event_chronological_close_v5'
    decision=resolve_native_event_promotion(NativePromotionContext(requested_backend='python',
        backend_policy=None,account_model='linear_quote_settled_gross_cross',
        workload_id=identifier,execution_contract_id='event_lifecycle_v5_close_chronological',strategy_mode=mode,profile='audit'),environment={})
    assert decision.resolved_backend=='python' and decision.workload_id==identifier
