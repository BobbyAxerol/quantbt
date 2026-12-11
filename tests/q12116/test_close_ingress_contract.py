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


@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("source,phase", (
    ("event_lifecycle_v3_next_open", "OPEN"),
    ("event_lifecycle_v2_next_bar_close", "CLOSE"),
))
@pytest.mark.parametrize("role,source_row", (("observed_close", 1), ("effective_bar_label", 2)))
@pytest.mark.parametrize("gap", (0, 15), ids=("shared-boundary", "gap"))
def test_migration_only_executes_exact_calendar_labels(backend, source, phase, role, source_row, gap):
    from quantbt import QuantBTEndpoint

    idx, openings, _ = fixture()
    open_ns = tuple(at + (gap * 60 * 10**9 if row == 2 else 0) for row, at in enumerate(openings))
    source_clock = idx[source_row]
    command = OrderCommand(timestamp=source_clock, symbol="A", side=OrderSide.BUY,
                           order_type=OrderType.MARKET, qty=1.0, order_id="exact")
    before = replace(command, timestamp=source_clock - pd.Timedelta(1, unit="ns"), order_id="before")
    after = replace(command, timestamp=source_clock + pd.Timedelta(1, unit="ns"), order_id="after")
    source_commands = (before, command, after)
    migrated = migrate_legacy_order_commands(
        source_commands, idx, source_contract=source, timestamp_role=role,
        opening_ns=open_ns, path="OHLC")
    assert migrated.source_commands == source_commands
    assert [row[1] for row in migrated.dispositions] == [item.timestamp.value for item in source_commands]
    assert [row[3] for row in migrated.dispositions] == [
        "SOURCE_CLOCK_NOT_ON_CALENDAR", "MIGRATED", "SOURCE_CLOCK_NOT_ON_CALENDAR"]
    assert migrated.commands == (replace(command, timestamp=idx[2]),)

    levels = [100.0, 105.0, 110.0, 125.0]
    bars = pd.DataFrame({name: levels for name in ("open", "high", "low", "close")}, index=idx)
    bars["volume"] = 1000.0
    endpoint = QuantBTEndpoint.event_driven_chronological(
        chronology=migrated.chronology, input_mode="orders", backend=backend, profile="audit",
        initial_capital=1000.0, leverage=2.0, fee_rate=0.0, slippage_bps=0.0,
        qty_step=1.0, use_funding=False)
    result = endpoint.simulate(data=bars, symbols=["A"], order_commands=migrated.commands)
    fill, = result.fills
    assert (fill.order_id, fill.qty, fill.price, fill.timestamp) == ("exact", 1.0, 110.0, idx[2])
    assert fill.metadata["phase"] == phase
    assert (fill.metadata["opening_timestamp_ns"], fill.metadata["close_timestamp_ns"]) == (open_ns[2], idx[2].value)
    if role == "observed_close":
        assert fill.metadata["opening_timestamp_ns"] >= source_clock.value
    assert result.equity.iloc[-1] == 1015.0


def test_migration_refuses_open_before_previous_close():
    idx, openings, _ = fixture()
    invalid = (*openings[:2], idx[1].value - 1, openings[3])
    command = OrderCommand(timestamp=idx[1], symbol="A", side=OrderSide.BUY,
                           order_type=OrderType.MARKET, qty=1.0, order_id="exact")
    with pytest.raises(ValueError, match="opening/closing intervals overlap"):
        migrate_legacy_order_commands(
            (command,), idx, source_contract="event_lifecycle_v3_next_open",
            timestamp_role="observed_close", opening_ns=invalid, path="OHLC")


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
