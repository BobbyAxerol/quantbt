"""Actual parent outcomes authorize late children, independently of audit retention."""
from __future__ import annotations

import pandas as pd
import pytest

from quantbt.backends.native_event import NativeEventBackend, NativeEventConfig
from quantbt.core.event_contracts import EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE, EVENT_LIFECYCLE_V3_NEXT_OPEN
from quantbt.core.orders import OrderAction, OrderActivationPolicy, OrderCommand
from quantbt.core.schema import AccountConfig, ExecutionConfig, OrderSide, OrderType, TimeInForce


CLOCKS = [EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE, EVENT_LIFECYCLE_V3_NEXT_OPEN]
CASES = ['late_full', 'late_first_clipped', 'late_full_clipped', 'terminal_no_fill',
         'waiting_expiry', 'alias_chain']


class OutcomeSchedule:
    def __init__(self, schedule):
        self.schedule = schedule

    def initialize(self, context):
        return ()

    def on_bar_close(self, context):
        return self.schedule.get(context.bar_index + 1, ())

    def finalize(self, context):
        return ()


def fixture(case, side=1):
    index = pd.date_range('2026-01-01', periods=7, freq='1h', tz='UTC')
    frame = pd.DataFrame({'open': 100., 'high': 101., 'low': 99., 'close': 100., 'volume': 1000.}, index=index)
    buy, sell = (OrderSide.BUY, OrderSide.SELL) if side > 0 else (OrderSide.SELL, OrderSide.BUY)

    def command(name, bar=1, direction=buy, qty=1., parent=None, full=False, limit=None, **kwargs):
        return OrderCommand(timestamp=index[bar], symbol='BTC', side=direction,
            order_type=OrderType.MARKET if limit is None else OrderType.LIMIT, qty=qty, price=limit,
            order_id=name, parent_order_id=parent,
            activation_policy=(OrderActivationPolicy.ON_PARENT_FULL_FILL if full else
                               OrderActivationPolicy.ON_PARENT_FIRST_FILL) if parent else OrderActivationPolicy.IMMEDIATE,
            **kwargs)

    distant = 50. if side > 0 else 150.
    if case == 'late_full':
        schedule = {1: (command('parent'),), 3: (command('child', 3, sell, parent='parent', full=True, reduce_only=True),)}
    elif case in {'late_first_clipped', 'late_full_clipped'}:
        schedule = {1: (command('seed', qty=3.),),
                    2: (command('parent', 2, sell, qty=10., reduce_only=True),),
                    4: (command('child', 4, parent='parent', full=case == 'late_full_clipped'),)}
    elif case == 'terminal_no_fill':
        schedule = {1: (command('parent', limit=distant),),
                    2: (OrderCommand(timestamp=index[2], action=OrderAction.CANCEL, target_order_id='parent', order_id='cancel'),),
                    3: (command('child', 3, parent='parent'),)}
    elif case == 'waiting_expiry':
        schedule = {1: (command('child', parent='parent', tif=TimeInForce.GTD, expires_at=index[2]),),
                    3: (command('parent', 3),)}
    elif case == 'alias_chain':
        schedule = {1: (command('a', limit=distant),),
                    2: (command('b', 2, limit=distant, action=OrderAction.REPLACE, target_order_id='a'),),
                    3: (command('c', 3, action=OrderAction.REPLACE, target_order_id='b'),),
                    4: (command('child', 4, sell, parent='a', full=True, reduce_only=True),)}
    else:
        raise ValueError('closed outcome case roster')
    return frame, schedule


def run_case(case, clock, mode, side=1, audit='native_trace', level='audit'):
    frame, schedule = fixture(case, side)
    return run_schedule(frame, schedule, clock, mode, audit=audit, level=level)


def run_schedule(frame, schedule, clock, mode, *, audit='native_trace', level='audit'):
    backend = NativeEventBackend(NativeEventConfig(account=AccountConfig(initial_capital=20_000., leverage=3.),
        execution=ExecutionConfig(slippage_bps=0.), fee_rate=.0004, use_funding=False,
        native_backend='python', reactive_kernel_mode='single_pass', audit_mode=audit,
        execution_contract=clock, diagnostics=True, report_level=level))
    kwargs = dict(datetime_index=frame.index, symbols=['BTC'],
        **{name+'s': {'BTC': frame[name]} for name in ('open', 'high', 'low', 'close')})
    if mode == 'static':
        return backend.run_order_commands(commands=tuple(c for row in schedule.values() for c in row), **kwargs)
    return backend.run_strategy(strategy=OutcomeSchedule(schedule), **kwargs)


def expected(case):
    return {
        'late_full': (['parent', 'child'], [1, 3], [1., 1.], 0.),
        'late_first_clipped': (['seed', 'parent', 'child'], [1, 2, 4], [3., 3., 1.], 1.),
        'late_full_clipped': (['seed', 'parent'], [1, 2], [3., 3.], 0.),
        'terminal_no_fill': ([], [], [], 0.),
        'waiting_expiry': (['parent'], [3], [1.], 1.),
        'alias_chain': (['c', 'child'], [3, 4], [1., 1.], 0.),
    }[case]


@pytest.mark.parametrize('case', CASES)
@pytest.mark.parametrize('clock', CLOCKS)
@pytest.mark.parametrize('mode', ['static', 'reactive'])
@pytest.mark.parametrize('side', [1, -1], ids=['long', 'short'])
def test_late_parent_actual_outcome(case, clock, mode, side):
    result = run_case(case, clock, mode, side)
    names, bars, quantities, position = expected(case)
    assert [fill.order_id for fill in result.fills] == names
    assert [result.equity.index.get_loc(fill.timestamp) for fill in result.fills] == bars
    assert [fill.qty for fill in result.fills] == quantities
    assert all(fill.price == 100. for fill in result.fills)
    assert result.equity.iloc[-1] == pytest.approx(20_000.-sum(quantities)*.04, abs=1e-9)
    assert result.positions['Position_BTC'].iloc[-1] == side*position
    events = result.metadata['order_events']
    if case in {'late_full_clipped', 'terminal_no_fill'}:
        assert any(event.order_id == 'child' and event.event_name == 'reject'
                   and event.reject_code == 7 for event in events.itertuples())
    if case == 'alias_chain':
        assert any(event.order_id == 'child' and event.event_name == 'activate'
                   and event.target_order_id == 'c' for event in events.itertuples())


@pytest.mark.parametrize('case', CASES)
@pytest.mark.parametrize('clock', CLOCKS)
@pytest.mark.parametrize('mode', ['static', 'reactive'])
@pytest.mark.parametrize('level', ['minimal', 'score'])
def test_parent_authority_is_not_optional_audit_retention(case, clock, mode, level):
    result = run_case(case, clock, mode, level=level)
    _, _, quantities, position = expected(case)
    assert result.equity.iloc[-1] == pytest.approx(20_000.-sum(quantities)*.04, abs=1e-9)
    assert result.positions['Position_BTC'].iloc[-1] == position


@pytest.mark.parametrize('clock', CLOCKS)
@pytest.mark.parametrize('mode', ['static', 'reactive'])
@pytest.mark.parametrize('case', ['amend', 'waiting_alias', 'unknown', 'cycle', 'self', 'replacement_waits'])
def test_parent_revision_and_cycle_boundaries(clock, mode, case):
    frame, schedule = fixture('alias_chain')
    idx = frame.index
    def place(name, bar, *, parent=None, full=False, limit=None, **kwargs):
        return OrderCommand(timestamp=idx[bar], symbol='BTC', side=OrderSide.BUY,
            order_type=OrderType.MARKET if limit is None else OrderType.LIMIT, price=limit,
            qty=1., order_id=name, parent_order_id=parent,
            activation_policy=(OrderActivationPolicy.ON_PARENT_FULL_FILL if full else
                               OrderActivationPolicy.ON_PARENT_FIRST_FILL) if parent else OrderActivationPolicy.IMMEDIATE,
            **kwargs)
    if case == 'amend':
        schedule = {1: (place('a', 1, limit=50.),),
                    2: (OrderCommand(timestamp=idx[2], action=OrderAction.AMEND, target_order_id='a', qty=2., price=100., order_id='amend'),),
                    4: (place('child', 4, parent='a', full=True),)}
        expected_names, expected_quantity = ['a', 'child'], [2., 1.]
    elif case == 'waiting_alias':
        schedule[1] = (place('child', 1, parent='a', full=True), *schedule[1])
        schedule.pop(4)
        expected_names, expected_quantity = ['c', 'child'], [1., 1.]
    elif case == 'unknown':
        schedule = {1: (place('child', 1, parent='future'),)}
        expected_names, expected_quantity = [], []
    elif case == 'self':
        schedule = {1: (place('a', 1, parent='a'),)}
        expected_names, expected_quantity = [], []
    elif case == 'cycle':
        schedule = {1: (place('a', 1, parent='b'), place('b', 1, parent='a'))}
        expected_names, expected_quantity = [], []
    else:
        schedule = {1: (place('a', 1, limit=50.),),
                    2: (place('b', 2, parent='future', action=OrderAction.REPLACE, target_order_id='a'),),
                    4: (place('future', 4),)}
        expected_names, expected_quantity = ['future', 'b'], [1., 1.]
    result = run_schedule(frame, schedule, clock, mode)
    assert [fill.order_id for fill in result.fills] == expected_names
    assert [fill.qty for fill in result.fills] == expected_quantity
    assert result.equity.iloc[-1] == pytest.approx(20_000.-sum(expected_quantity)*.04, abs=1e-9)
    events = result.metadata['order_events']
    if case in {'self', 'cycle'}:
        rows = events[events['event_name'] == 'reject']
        assert len(rows) == 1
        assert rows['reject_code'].tolist() == [7]
    elif case == 'unknown':
        assert not (events['event_name'] == 'activate').any()


def test_compact_parent_store_has_no_report_or_account_owner():
    from quantbt.backends.native_event_parent_outcomes import ParentOutcomeStore
    store = ParentOutcomeStore()
    a = store.register('a', ('a',))
    a.ever_filled = True
    a.terminal = True
    b = store.register('b', ('a', 'b'))
    assert store.lookup('a') is b
    assert not b.ever_filled and not b.full_fill_reached and not b.terminal
    assert a.ever_filled and a.terminal
    assert store.record_count == 2 and store.alias_count == 2
    store.clear()
    assert store.record_count == store.alias_count == 0
    assert store.lookup('a') is None


def test_old_wheel_parent_guard_precedes_tape_or_schedule_mutation(monkeypatch):
    from types import SimpleNamespace
    import numpy as np
    import quantbt.backends._native_event_rust as adapter
    from quantbt.backends._native_event_rust import (
        NativeEventRustBackendError, RustFullRunner, RustReactiveSessionAdapter,
    )
    from quantbt.backends.native_reactive_window import ReactiveWindowV1
    from quantbt.core.order_compiler import compile_order_commands
    from quantbt.core.preprocessor import market_data_signature

    def forbidden(*args, **kwargs):
        pytest.fail("missing parent capability must reject before native tape compilation")

    monkeypatch.setattr(adapter, "compile_rust_full_tape", forbidden)
    frame, schedule = fixture('late_full')
    commands = tuple(command for batch in schedule.values() for command in batch)
    full = object.__new__(RustFullRunner)
    full._parent_outcomes_capable = False
    full.idx = frame.index
    full.symbols = ('BTC',)
    full.market_arrays = SimpleNamespace(signature=market_data_signature(full.idx, list(full.symbols)))
    previous_tape = full._cached_tape_arrays = object()
    compiled = compile_order_commands(full.idx, commands, {'BTC': 0})
    with pytest.raises(NativeEventRustBackendError, match='native_event_parent_outcomes_v1'):
        full._tape_arrays(compiled)
    assert full._cached_tape_arrays is previous_tape
    reactive = object.__new__(RustReactiveSessionAdapter)
    reactive._parent_outcomes_capable = False
    reactive.window = ReactiveWindowV1.resolve(len(frame))
    reactive.chronology = None
    with pytest.raises(NativeEventRustBackendError, match='native_event_parent_outcomes_v1'):
        reactive.schedule(3, schedule[3])
    assert not hasattr(reactive, 'scheduled')
    reactive._full_contract = True
    reactive.idx = frame.index
    batch = SimpleNamespace(length=1, _check=lambda: None,
                            writer=SimpleNamespace(activation=np.array([1], dtype=np.int64)))
    with pytest.raises(NativeEventRustBackendError, match='native_event_parent_outcomes_v1'):
        reactive.schedule_command_batch(3, batch)
    assert not hasattr(reactive, '_writer_order_handles')


@pytest.mark.parametrize('clock', CLOCKS)
@pytest.mark.parametrize('mode', ['static', 'reactive'])
def test_old_alias_amends_latest_working_revision(clock, mode):
    frame, schedule = fixture('alias_chain')
    from dataclasses import replace
    schedule[3] = (replace(schedule[3][0], order_type=OrderType.LIMIT, price=50.),)
    schedule[4] = (OrderCommand(timestamp=frame.index[4], action=OrderAction.AMEND,
                                target_order_id='a', order_id='amend', qty=2., price=100.),)
    schedule[5] = (replace(fixture('late_full')[1][3][0], timestamp=frame.index[5], parent_order_id='a'),)
    result = run_schedule(frame, schedule, clock, mode)
    assert [fill.order_id for fill in result.fills] == ['c', 'child']
    assert [fill.qty for fill in result.fills] == [2., 1.]
    assert result.positions['Position_BTC'].iloc[-1] == 1.
    assert result.equity.iloc[-1] == pytest.approx(19_999.88, abs=1e-9)


def test_late_parent_capability_never_inferred_from_old_full_contract():
    from quantbt.core.native_event_capabilities import normalize_native_event_capabilities
    assert not normalize_native_event_capabilities({'native_event_v2_full_contract': True})['late_parent_attachment']
    assert normalize_native_event_capabilities({'native_event_parent_outcomes_v1': True})['late_parent_attachment']


@pytest.mark.parametrize('name,capability', [
    ('RustReactiveNumericCoRuntime', 'reactive_numeric_coruntime_r1'),
    ('RustReactiveCandidateBatchCoRuntime', 'reactive_candidate_batch_r3b'),
])
def test_arbitrary_numeric_callbacks_need_parent_capability_before_core_creation(monkeypatch, name, capability):
    import inspect
    from types import SimpleNamespace
    import quantbt.backends._native_event_rust as adapter
    core_created = []
    module = SimpleNamespace(ReactiveNumericRunnerCore=lambda *a, **kw: core_created.append(True),
                             ReactiveCandidateBatchRunnerCore=lambda *a, **kw: core_created.append(True))
    monkeypatch.setattr(adapter, '_require_r1_extension', lambda: module)
    monkeypatch.setattr(adapter, 'probe_native_event_rust_extension',
                        lambda **kw: SimpleNamespace(capabilities={capability: True}))
    runtime = getattr(adapter, name)
    arguments = {key: None for key, value in inspect.signature(runtime).parameters.items()
                 if value.default is inspect.Parameter.empty}
    if name == 'RustReactiveCandidateBatchCoRuntime':
        arguments['candidate_count'] = 1
    with pytest.raises(adapter.NativeEventRustBackendError, match='native_event_parent_outcomes_v1'):
        runtime(**arguments)
    assert not core_created
