"""Zero-account admission and compilation checks for explicit cycle closure."""
from dataclasses import replace

import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
from quantbt.core.orders import OrderCommand, OrderAction, order_intents_to_lifecycle_commands
from quantbt.core.schema import OrderSide, OrderType, TimeInForce
from quantbt.core.structured_orders import DcaGridSpec, build_dca_grid_order_plan


def spec(**kwargs):
    return DcaGridSpec(symbol='A', entry_timestamp='2026-01-01T00:15:00Z',
        side=OrderSide.BUY, base_qty=1., safety_order_count=1, safety_qty=1.,
        entry_price=100., take_profit_price=103., stop_loss_price=95.,
        cycle_policy='cancel_pending_on_exit_v1', **kwargs)


def clock():
    idx=pd.date_range('2026-01-01', periods=4, freq='15min', tz='UTC').as_unit('ns')
    return ChronologicalOHLCV1(tuple(int(v)-900_000_000_000 for v in idx.asi8), 'OHLC')


@pytest.mark.parametrize('change', [dict(entry_price=None), dict(entry_price=float('nan')),
    dict(base_qty=float('inf')), dict(safety_qty=-1.), dict(safety_order_count=1.5),
    dict(reduce_only_exits=False), dict(safety_tif=TimeInForce.IOC),
    dict(exit_tif=TimeInForce.FOK), dict(exit_timestamp='2026-01-01T00:30:00Z'),
    dict(take_profit_price=None,stop_loss_price=None), dict(package_id='')])
def test_cycle_spec_refuses_unsafe_contract(change):
    with pytest.raises((ValueError,TypeError), match='cycle|finite|reference|positive'):
        replace(spec(), **change)


@pytest.mark.parametrize('backend', ['auto','replay_certified',None])
def test_cycle_requires_explicit_python_backend_before_account(backend):
    with pytest.raises(ValueError, match='Python V4|python'):
        QuantBTEndpoint.native_event_dca_grid(spec(), execution_contract=clock(), native_backend=backend)


def test_cycle_requires_actual_rust_owned_transport_before_account(monkeypatch):
    monkeypatch.setattr('quantbt.backends._native_event_rust._require_r1_extension',lambda:object())
    with pytest.raises(NotImplementedError,match='transport'):
        QuantBTEndpoint.native_event_dca_grid(spec(),execution_contract=clock(),native_backend='rust')


@pytest.mark.parametrize('execution_contract',[None,'event_lifecycle_v2_next_bar_close','event_lifecycle_v3_next_open'])
def test_cycle_refuses_legacy_clock_before_account(execution_contract):
    reason = 'EVENT_V3_RETIRED' if execution_contract == 'event_lifecycle_v3_next_open' else 'Python V4|chronolog'
    with pytest.raises(ValueError, match=reason):
        QuantBTEndpoint.native_event_dca_grid(spec(), execution_contract=execution_contract, native_backend='python')


def test_cycle_compiler_binds_safety_and_exits_to_actual_base_fill():
    s=spec(); close=pd.Series([1.,999.,2.,3.], index=pd.date_range('2026-01-01',periods=4,freq='15min',tz='UTC'))
    plan=build_dca_grid_order_plan(s,close=close)
    commands=order_intents_to_lifecycle_commands(plan.orders)
    assert [c.price for c in commands]==[None,99.,103.,None]
    assert all(c.parent_order_id==commands[0].order_id for c in commands[1:])
    assert [c.close_group_on_flat_fill for c in commands]==[False,False,True,True]
    assert all(c.group_id==s.package_id for c in commands)
    assert plan.metadata['reference_price_source']=='explicit_predeclared'


def test_cycle_legacy_default_remains_explicit():
    legacy=replace(spec(),cycle_policy='static_legacy',entry_price=None)
    from quantbt.core.ohlcv_sequence_notice import structured_dca_protection_assumptions
    info=structured_dca_protection_assumptions(legacy)
    assert info['can_reopen_after_exit'] is True
    assert info['reference_price_source']=='entry_bar_close'
    safe=structured_dca_protection_assumptions(spec())
    assert safe['can_reopen_after_exit'] is False
    assert safe['pending_safety_cancelled_on_exit'] is True
    assert safe['take_profit_basis']=='static_full_planned_ladder'


def closing(**kwargs):
    return OrderCommand(timestamp='2026-01-01T00:15:00Z',symbol='A',side=OrderSide.SELL,
        order_type=OrderType.LIMIT,qty=1.,price=103.,reduce_only=True,group_id='cycle',
        close_group_on_flat_fill=True,**kwargs)


@pytest.mark.parametrize('change',[dict(group_id=None),dict(reduce_only=False),
    dict(action=OrderAction.AMEND,target_order_id='old'),dict(close_group_on_flat_fill=1)])
def test_typed_group_closure_refuses_invalid_commands(change):
    with pytest.raises((ValueError,TypeError),match='close_group_on_flat_fill'):
        replace(closing(),**change)


def test_command_conversion_cannot_silently_lose_fill_action():
    with pytest.raises(ValueError,match='close_group_on_flat_fill'):
        closing().to_intent()


def test_tape_fingerprint_includes_fill_action():
    from quantbt.core.order_compiler import compile_order_commands
    idx=pd.date_range('2026-01-01',periods=4,freq='15min',tz='UTC')
    a=compile_order_commands(idx,[closing()],{'A':0})
    b=compile_order_commands(idx,[replace(closing(),close_group_on_flat_fill=False)],{'A':0})
    assert a.tape_fingerprint!=b.tape_fingerprint


def test_native_batch_cannot_silently_ignore_fill_action():
    from quantbt.backends._native_event_rust import compile_rust_full_reactive_batch
    with pytest.raises(ValueError,match='close_group_on_flat_fill|Python V4'):
        compile_rust_full_reactive_batch([closing()], symbols=['A'],intern_id=lambda v:0,
            idx=pd.date_range('2026-01-01',periods=4,freq='15min',tz='UTC'))


def test_cycle_notional_sizing_refuses_without_a_multiplier_contract():
    with pytest.raises(ValueError,match='quantities'):
        replace(spec(),base_qty=None,base_notional=100.)


def test_portfolio_capability_matrix_does_not_inherit_conditional_order_support():
    from quantbt.core.portfolio import portfolio_capability_matrix
    matrix=portfolio_capability_matrix()
    assert not matrix.conditional_order_matcher.any()
    assert set(matrix.target_fill_phase)=={'close'}
    assert set(matrix[matrix.vectorized_allocation_mode_supported]['mode'])=={'longshort'}
    assert set(matrix[matrix['mode']=='risk_parity'].risk_parity_method)=={'inverse_rolling_volatility'}


@pytest.mark.parametrize('backend',['auto','rust','replay_certified'])
def test_direct_static_backend_refuses_fill_policy_before_market_or_account(monkeypatch,backend):
    from quantbt.backends.native_event import NativeEventBackend,NativeEventConfig
    from quantbt.core.schema import AccountConfig
    runner=NativeEventBackend(NativeEventConfig(account=AccountConfig(initial_capital=1000.),
        native_backend='python',execution_contract=clock()))
    object.__setattr__(runner.config,'native_backend',backend)
    if backend=='rust':monkeypatch.setattr('quantbt.backends._native_event_rust._require_r1_extension',lambda:object())
    def forbidden(*a,**kw):pytest.fail('unsupported policy constructed an account')
    monkeypatch.setattr(runner,'_create_reactive_session',forbidden)
    with pytest.raises(NotImplementedError if backend=='rust' else ValueError,match='transport' if backend=='rust' else 'Python V4'):
        runner.run_order_commands(pd.date_range('2026-01-01',periods=4,freq='15min',tz='UTC'),
            [closing()],closes={'A':None})


def test_rust_full_and_r1_compilers_refuse_the_fill_action():
    from quantbt.backends._native_event_rust import compile_rust_full_tape,compile_rust_r1_command_batch
    from quantbt.core.order_compiler import compile_order_commands
    idx=pd.date_range('2026-01-01',periods=4,freq='15min',tz='UTC')
    compiled=compile_order_commands(idx,[closing()],{'A':0})
    with pytest.raises(ValueError,match='Python V4'):
        compile_rust_full_tape(compiled)
    with pytest.raises(ValueError,match='Python V4'):
        compile_rust_r1_command_batch([closing()],symbol='A',intern_id=lambda v:0)


def test_closed_group_replace_cannot_cancel_the_old_target():
    from types import SimpleNamespace
    from quantbt.backends.native_event import _NativeEventReactiveSession
    events=[]
    def forbidden(*a,**kw):pytest.fail('rejected replacement touched the old order')
    owner=SimpleNamespace(closed_order_groups={('A','cycle')},_lookup_pending=forbidden,
        _event=lambda *a,**kw:events.append((a,kw)))
    command=replace(closing(),action=OrderAction.REPLACE,target_order_id='protected-other-group')
    _NativeEventReactiveSession._apply_command(owner,2,command)
    assert len(events)==1 and events[0][1]['reject_code']==9
