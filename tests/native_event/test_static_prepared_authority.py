from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Event

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    AccountConfig,
    ExecutionConfig,
    NativeEventBackend,
    NativeEventConfig,
    OrderAction,
    OrderCommand,
    OrderIntent,
    OrderSide,
    OrderType,
    RustBatchedRunner,
    TimeInForce,
)


@pytest.fixture
def calendar():
    return pd.date_range("2026-02-01T06:00Z", periods=5, freq="h")


def _backend(runtime="python", *, abi="0.5", funding=False, fee=.001):
    if runtime == "rust":
        pytest.importorskip("_quantbt_native")
    return NativeEventBackend(NativeEventConfig(
        account=AccountConfig(initial_capital=1000., leverage=10.),
        execution=ExecutionConfig(slippage_bps=0.), native_backend=runtime,
        native_static_abi=abi, fee_rate=fee, use_funding=funding,
    ))


def _market(calendar, close=100.):
    return {"A": pd.Series(close, index=calendar, dtype=float)}


def _entry(calendar, *, kind=OrderCommand, qty=1., limit=None):
    return kind(
        calendar[1], symbol="A", side=OrderSide.BUY, qty=qty, order_id="first",
        price=limit, tif=TimeInForce.IOC,
        order_type=OrderType.MARKET if limit is None else OrderType.LIMIT,
    )


@pytest.mark.parametrize(("version", "runtime"), [(1, "python"), (2, "python"), (2, "rust")])
@pytest.mark.parametrize("changing", ["qty", "type", "population", "primitive", "dtype", "strides"])
def test_dual_input_tape_refuses_a_different_source_before_execution(calendar, version, runtime, changing):
    engine = _backend(runtime)
    compiler, run, kind, key = (
        (engine.compile_orders, engine.run_orders, OrderIntent, "compiled_orders") if version == 1 else
        (engine.compile_order_commands, engine.run_order_commands, OrderCommand, "compiled_commands")
    )
    first = _entry(calendar, kind=kind)
    market = _market(calendar, [100., 100., 110., 110., 110.])
    packed = compiler(calendar, (first,), symbols=["A"])
    control = run(calendar, (replace(first),), market, **{key: packed})
    assert [(f.qty, f.price, f.fee) for f in control.fills] == [(1., 100., .1)]
    assert control.equity.iloc[-1] == pytest.approx(1009.9)

    raw = (first,)
    field = "order_qty" if version == 1 else "command_qty"
    if changing == "qty":
        packed = compiler(calendar, (replace(first, qty=2.),), symbols=["A"])
    elif changing == "type":
        raw = (_entry(calendar, kind=kind, limit=95.),)
    elif changing == "population":
        raw = ()
    elif changing == "primitive":
        imported = replace(packed, **{field: getattr(packed, field).copy()})
        replayed = run(calendar, raw, market, **{key: imported})
        assert replayed.fills == control.fills
        packed = replace(packed, **{field: np.array([2.])})
    elif changing == "dtype":
        getattr(packed, field).dtype = np.int64
    else:
        raw = (first, replace(first, timestamp=calendar[2], qty=2., order_id="second"))
        packed = compiler(calendar, raw, symbols=["A"])
        getattr(packed, field).strides = (0,)
        assert getattr(packed, field).tolist() == [1., 1.]
    with pytest.raises(ValueError, match="compiled tape contradicts"):
        run(calendar, raw, market, **{key: packed})


@pytest.mark.parametrize("runtime", ["python", "rust"])
def test_dual_input_cancel_and_quantity_preflight_obey_raw_tape(calendar, runtime):
    engine = _backend(runtime)
    close = _market(calendar)
    resting = replace(_entry(calendar, qty=1.49, limit=100.), tif=TimeInForce.GTC)
    cancel = OrderCommand(calendar[1], action=OrderAction.CANCEL, target_order_id="first")
    original = (resting, cancel)
    exact = engine.compile_order_commands(calendar, original, symbols=["A"])
    # Quantity preflight will replace the working quantity on the valid tape.
    accepted = engine.run_order_commands(calendar, original, close, compiled_commands=exact, qty_step=1.)
    assert not accepted.fills
    assert accepted.equity.iloc[-1] == 1000.
    stale = engine.compile_order_commands(calendar, (resting,), symbols=["A"])
    with pytest.raises(ValueError, match="compiled tape contradicts"):
        engine.run_order_commands(calendar, original, close, compiled_commands=stale, qty_step=1.)


@pytest.mark.parametrize("abi", ["0.5", "0.4_compat"])
@pytest.mark.parametrize("change", ["funding", "mark", "missing", "clock", "open"])
def test_static_native_market_core_binds_exact_observations(calendar, abi, change):
    engine = _backend("rust", abi=abi, funding=True, fee=0.)
    close = _market(calendar)
    current = dict(funding_rate=0.)
    stale_calendar, stale_close, stale = calendar, close, dict(current)
    expected_nav, fill = 1000., 8.
    if change == "funding":
        current["funding_rate"] = _market(calendar, [0., 0., .02, 0., 0.])
        expected_nav = 984.
    elif change == "mark":
        close = _market(calendar, [100., 100., 110., 110., 110.])
        expected_nav = 1080.
    elif change == "missing":
        close = _market(calendar, [100., np.nan, 100., 100., 100.])
        fill = 0.
    elif change == "clock":
        stale_calendar = calendar + pd.Timedelta(hours=1)
        stale_close = _market(stale_calendar)
        current["funding_rate"] = stale["funding_rate"] = .02
        expected_nav = 984.
    else:
        current["opens"] = _market(calendar, 101.)

    old = engine.prepare_rust_batched_runner(stale_calendar, stale_close, **stale)
    with pytest.raises(ValueError, match="prepared native market core"):
        engine.prepare_rust_batched_runner(calendar, close, prepared_market_core=old.prepared_market_core, **current)
    fresh = engine.prepare_rust_batched_runner(calendar, close, **current)
    reused = engine.prepare_rust_batched_runner(calendar, close, prepared_market_core=fresh.prepared_market_core, **current)
    assert reused.prepared_market_core is fresh.prepared_market_core
    tape = engine.compile_order_commands(calendar, (_entry(calendar, qty=8.),), symbols=["A"])
    result = reused.run_tape_audit(tape)
    assert result.equity[-1] == reused.run_tape_score(tape)["final_equity"] == expected_nav
    assert result.positions[-1, 0] == fill
    if abi == "0.5":
        assert reused.run_tape_compact(tape)["equity"][-1] == expected_nav


@pytest.mark.parametrize("abi", ["0.5", "0.4_compat"])
@pytest.mark.parametrize("profile", ["score", "audit", "compact"])
@pytest.mark.parametrize("change", ["strides", "dtype", "calendar", "symbols"])
def test_compiled_only_cache_checks_tape_before_reuse(calendar, abi, profile, change):
    engine = _backend("rust", abi=abi, fee=0.)
    close = _market(calendar, [100., 100., 110., 120., 120.])
    first = _entry(calendar)
    second = replace(first, timestamp=calendar[2], order_id="second", qty=2.)
    tape = engine.compile_order_commands(calendar, (first, second), symbols=["A"])
    warm = engine.prepare_rust_batched_runner(calendar, close)
    cold = engine.prepare_rust_batched_runner(calendar, close)

    def nav(owner, compiled):
        if profile == "score":
            return owner.run_tape_score(compiled)["final_equity"]
        if profile == "audit":
            return owner.run_tape_audit(compiled).equity[-1]
        return owner.run_tape_compact(compiled)["equity"][-1]

    assert nav(warm, tape) == 1040.
    imported = replace(tape, command_qty=tape.command_qty.copy())
    assert nav(warm, imported) == 1040.
    if change == "calendar":
        shifted = engine.compile_order_commands(calendar + pd.Timedelta(hours=1), (first, second), symbols=["A"])
        changed = replace(tape, index_signature=shifted.index_signature)
    elif change == "symbols":
        changed = replace(tape, symbols=("B",))
    else:
        changed = tape
        if change == "strides":
            changed.command_qty.strides = (0,)
        else:
            changed.command_qty.dtype = np.int64
    for runner in (warm, cold):
        with pytest.raises(ValueError, match="compiled (tape contradicts|commands do not match)"):
            nav(runner, changed)
    assert nav(warm, imported) == nav(cold, imported) == 1040.


@pytest.mark.parametrize("runtime", ["python", "rust"])
def test_compiled_scalar_facade_rejects_changed_primitive_layout(calendar, runtime):
    engine = _backend(runtime, fee=0.)
    close = _market(calendar, [100., 100., 110., 120., 120.])
    first = _entry(calendar)
    rows = (first, replace(first, timestamp=calendar[2], order_id="second", qty=2.))
    market = engine.prepare_market_arrays(calendar, close)
    tape = engine.compile_order_commands(calendar, rows, symbols=["A"])
    assert engine.run_compiled_tape_score(calendar, tape, market_arrays=market).final_equity == 1040.
    tape.command_qty.strides = (0,)
    with pytest.raises(ValueError, match="compiled tape contradicts"):
        engine.run_compiled_tape_score(calendar, tape, market_arrays=market)


@pytest.mark.parametrize("abi", ["0.5", "0.4_compat"])
def test_prepared_native_owner_keeps_funding_when_caches_are_cleared(calendar, abi):
    engine = _backend("rust", abi=abi, funding=True, fee=0.)
    close = _market(calendar)
    funded = engine.prepare_rust_batched_runner(calendar, close, funding_rate=.02)
    unfunded = engine.prepare_rust_batched_runner(calendar, close, funding_rate=0.)
    tape = engine.compile_order_commands(calendar, (_entry(calendar, qty=8.),), symbols=["A"])
    assert funded.run_tape_score(tape)["final_equity"] == 984.
    funded.clear_caches()
    with pytest.raises(AttributeError, match="prepared_market_core"):
        funded.prepared_market_core = unfunded.prepared_market_core
    assert funded.run_tape_audit(tape).equity[-1] == 984.


@pytest.fixture
def single_symbol_tapes(calendar):
    engine = _backend("rust", fee=0.)
    close = _market(calendar, [100., 100., 110., 120., 120.])
    first = replace(_entry(calendar), tif=TimeInForce.GTC)
    rows = (first, replace(first, timestamp=calendar[2], order_id="second", qty=2.))
    return engine, close, rows


@pytest.mark.parametrize("profile", ["score", "audit", "sparse"])
def test_compatibility_runner_binds_compiled_only_requests(calendar, single_symbol_tapes, profile):
    engine, close, rows = single_symbol_tapes
    market = engine.prepare_market_arrays(calendar, close)
    warm, cold = (RustBatchedRunner(idx=calendar, symbols=["A"], market_arrays=market, leverage=10.)
                  for _ in range(2))
    tape = engine.compile_order_commands(calendar, rows, symbols=["A"])

    def execute(owner, compiled):
        if profile == "score":
            return owner.run_tape_score(compiled).final_equity
        if profile == "audit":
            return owner.run_tape_audit(compiled).equity[-1]
        return owner.open_sparse_session(compiled).run_until(4).final_equity

    assert execute(warm, tape) == 1040.
    imported = replace(tape, command_qty=tape.command_qty.copy())
    tape.command_qty.strides = (0,)
    for owner in (warm, cold):
        with pytest.raises(ValueError, match="compiled tape contradicts"):
            execute(owner, tape)
        assert execute(owner, imported) == 1040.


def test_compatibility_market_fallback_binds_supplied_observations(calendar, single_symbol_tapes):
    engine, close, rows = single_symbol_tapes
    market = engine.prepare_market_arrays(calendar, close)
    stale = engine.prepare_market_arrays(calendar, _market(calendar))

    def runner(prepared, **kwargs):
        return RustBatchedRunner(idx=calendar, symbols=["A"], market_arrays=prepared, leverage=10., **kwargs)

    correct, wrong = runner(market), runner(stale)
    tape = engine.compile_order_commands(calendar, rows, symbols=["A"])
    assert wrong.run_tape_score(tape).final_equity == 1000.
    for supplied in (correct.prepared_market_core, wrong.prepared_market_core):
        with pytest.warns(RuntimeWarning, match="rebuilds the legacy prepared core from market_arrays"):
            rebound = runner(market, prepared_market_core=supplied)
        assert rebound.run_tape_score(tape).final_equity == 1040.
        assert rebound.run_tape_audit(tape).equity[-1] == 1040.
        with pytest.raises(AttributeError, match="prepared_market_core"):
            rebound.prepared_market_core = supplied

    changed = calendar.delete(2).insert(2, calendar[2] + pd.Timedelta(minutes=1))
    with pytest.raises(ValueError, match="calendar/symbols do not match"):
        RustBatchedRunner(idx=changed, symbols=["A"], market_arrays=market)


def test_compatibility_sparse_session_retains_its_bound_tape(calendar, single_symbol_tapes):
    engine, close, rows = single_symbol_tapes
    market = engine.prepare_market_arrays(calendar, close)
    runner = RustBatchedRunner(idx=calendar, symbols=["A"], market_arrays=market, leverage=10.)
    tape = engine.compile_order_commands(calendar, rows, symbols=["A"])
    malformed = replace(tape, command_qty=np.array([1., 1.]))
    session = runner.open_sparse_session()
    with pytest.raises(ValueError, match="compiled tape contradicts"):
        session.run_until(1, malformed)
    assert session.next_bar == 0 and session.compiled_commands is None
    assert session.run_until(1, tape).fill_qty.tolist() == [1.]
    tape.command_ptr.dtype = np.float64
    tape.command_expires_bar.dtype = np.float64
    terminal = session.run_until(4)
    assert terminal.fill_qty.tolist() == [2.]
    assert terminal.final_position == 3. and terminal.final_equity == 1040.
    session.reset()
    assert session.run_until(4).fill_qty.tolist() == [1., 2.]
    with pytest.raises(ValueError, match="compiled tape contradicts"):
        runner.open_sparse_session(tape)


@pytest.mark.parametrize("abi", ["0.5", "0.4_compat"])
def test_full_cache_keeps_pointer_layout_when_caller_changes_a_previous_tape(calendar, single_symbol_tapes, abi):
    _, close, rows = single_symbol_tapes
    engine = _backend("rust", abi=abi, fee=0.)
    owner = engine.prepare_rust_batched_runner(calendar, close)
    first = engine.compile_order_commands(calendar, rows, symbols=["A"])
    second = engine.compile_order_commands(calendar, rows, symbols=["A"])
    assert owner.run_tape_score(first)["final_equity"] == 1040.
    first.command_ptr.dtype = np.float64
    result = owner.run_tape_audit(second)
    assert result.fill_qty.tolist() == [1., 2.]
    assert result.equity[-1] == 1040.


def test_full_compat_runs_keep_their_own_buffer_when_sharing_a_runner(calendar, single_symbol_tapes, monkeypatch):
    _, close, rows = single_symbol_tapes
    engine = _backend("rust", abi="0.4_compat", fee=0.)
    owner = engine.prepare_rust_batched_runner(calendar, close)
    first = engine.compile_order_commands(calendar, rows, symbols=["A"])
    second = engine.compile_order_commands(
        calendar, (replace(rows[0], qty=2.), replace(rows[1], qty=1.)), symbols=["A"],
    )
    paused, release = Event(), Event()
    original_session = owner._new_session

    def pause_first():
        if not paused.is_set():
            paused.set()
            assert release.wait(10.)
        return original_session()

    monkeypatch.setattr(owner, "_new_session", pause_first)
    with ThreadPoolExecutor(max_workers=2) as executor:
        first_output = executor.submit(owner.run_tape_score, first)
        try:
            assert paused.wait(10.)
            second_output = executor.submit(owner.run_tape_score, second)
            # Give the second caller the opportunity to enter before the
            # first consumes its pointer and prices.
            try:
                second_output.result(timeout=.25)
            except TimeoutError:
                pass
        finally:
            release.set()
        assert first_output.result(timeout=10.)["final_equity"] == 1040.
        assert second_output.result(timeout=10.)["final_equity"] == 1050.
