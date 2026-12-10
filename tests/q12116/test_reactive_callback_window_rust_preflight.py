"""Pure Rust-adapter preflight/projection tests; no native import or account run."""

from types import ModuleType, SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt.backends import _native_event_rust as bridge
from quantbt.backends.native_reactive_window import ReactiveWindowV1


WINDOW_CAPABILITY = "native_event_callback_window_v1"
PATHS = (
    "equity_path", "pos_path", "fee_path", "turnover_path", "funding_path",
    "initial_margin_path", "maintenance_margin_path", "rejected_bar", "canceled_bar",
)


@pytest.fixture(autouse=True)
def no_native_import(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("pure callback-window tests must not load a native extension")

    monkeypatch.setattr(bridge, "_load_extension", forbidden)


@pytest.fixture
def inputs():
    idx = pd.date_range("2024-01-01", periods=7, freq="h", tz="UTC")
    prices = np.arange(100.0, 114.0).reshape(7, 2)
    return dict(
        idx=idx, symbols=["A", "B"],
        market_arrays=SimpleNamespace(
            symbols=["A", "B"], highs=prices + 2, lows=prices - 2,
            closes=prices + 1, funding=np.zeros((7, 2)),
            is_funding_bar=np.zeros(7, dtype=np.bool_), observed_close=None,
        ),
        opens_arr=prices, volumes_arr=prices + 10,
        constraints=SimpleNamespace(
            enabled=False, qty_step=np.zeros(2), min_qty=np.zeros(2),
            min_notional=np.zeros(2),
        ),
        contract_sizes=np.ones(2), leverages=np.ones(2), fee_rates=np.zeros(2),
        initial_capital=1000.0, maintenance_ratio=0.0, slippage=0.0,
        use_funding=False,
    )


class OwnerConstructionReached(RuntimeError):
    """Stop at a fake constructor, before any native or financial work."""


@pytest.fixture
def old_wheel(monkeypatch):
    calls = []
    owner_calls = []

    def stop_at_owner(name):
        owner_calls.append(name)
        raise OwnerConstructionReached(name)

    class FullCore:
        def __new__(cls, *args, **kwargs):
            return stop_at_owner("account")

        @classmethod
        def from_prepared(cls, *args, **kwargs):
            return stop_at_owner("account")

        def begin_fresh_at(self, bar):
            pytest.fail("preflight must not seek an account")

    def prepare_market(*args, **kwargs):
        return stop_at_owner("market")

    module = ModuleType("_q12116_fake_callback_window_wheel")
    module.FullPreparedMarketCore = prepare_market
    module.FullReactiveSessionCore = FullCore
    module.PreparedMarketCore = prepare_market
    module.ReactiveSessionCore = FullCore
    status = bridge.NativeEventRustExtensionStatus(
        available=True, compatible=True, executable=True,
        version="fake", api_version=bridge.RUST_NATIVE_API_VERSION,
        capabilities={
            "native_event_v2_full_contract": True,
            "r2_stop_amend_replace_reduce_only_constraints": True,
        },
    )

    def require():
        calls.append("require")
        return module

    def probe(*, module):
        assert module is fake.module
        calls.append("probe")
        return status

    fake = SimpleNamespace(
        module=module, status=status, calls=calls, owner_calls=owner_calls,
    )
    monkeypatch.setattr(bridge, "_require_r1_extension", require)
    monkeypatch.setattr(bridge, "probe_native_event_rust_extension", probe)
    return fake


@pytest.mark.parametrize("start,end", [(0, 4), (3, None), (3, 5), (4, 5)])
@pytest.mark.parametrize("advertised_false", [False, True], ids=["absent", "false"])
@pytest.mark.parametrize("reuse_market", [False, True], ids=["fresh-market", "prepared-market"])
def test_old_wheel_refuses_nonfull_before_market_or_account_construction(
    inputs, old_wheel, start, end, advertised_false, reuse_market,
):
    if advertised_false:
        old_wheel.status.capabilities[WINDOW_CAPABILITY] = False
    with pytest.raises(bridge.NativeEventRustBackendError, match=WINDOW_CAPABILITY):
        bridge.RustReactiveSessionAdapter(
            **inputs, start_bar=start, end_bar=end,
            prepared_market_core=object() if reuse_market else None,
        )
    assert old_wheel.calls == ["require", "probe"]
    assert old_wheel.owner_calls == []


@pytest.mark.parametrize("end", [None, 7], ids=["implicit-full", "explicit-full"])
@pytest.mark.parametrize("reuse_market", [False, True])
def test_old_wheel_full_range_still_reaches_existing_owner_path(
    inputs, old_wheel, end, reuse_market,
):
    expected = "account" if reuse_market else "market"
    with pytest.raises(OwnerConstructionReached, match=expected):
        bridge.RustReactiveSessionAdapter(
            **inputs, start_bar=0, end_bar=end,
            prepared_market_core=object() if reuse_market else None,
        )
    assert old_wheel.calls == ["require", "probe"]
    assert old_wheel.owner_calls == [expected]


@pytest.mark.parametrize("missing", ["full-contract", "market-owner", "seek", "callable-seek"])
def test_window_flag_does_not_replace_required_full_owner_surface(inputs, old_wheel, missing):
    old_wheel.status.capabilities[WINDOW_CAPABILITY] = True
    if missing == "full-contract":
        old_wheel.status.capabilities["native_event_v2_full_contract"] = False
    elif missing == "market-owner":
        del old_wheel.module.FullPreparedMarketCore
    elif missing == "seek":
        del old_wheel.module.FullReactiveSessionCore.begin_fresh_at
    else:
        old_wheel.module.FullReactiveSessionCore.begin_fresh_at = None
    with pytest.raises(bridge.NativeEventRustBackendError, match=WINDOW_CAPABILITY):
        bridge.RustReactiveSessionAdapter(**inputs, start_bar=3, end_bar=5)
    assert old_wheel.calls == ["require", "probe"]
    assert old_wheel.owner_calls == []


@pytest.fixture
def window_owner(inputs):
    session = bridge.RustReactiveSessionAdapter.__new__(bridge.RustReactiveSessionAdapter)
    session.__dict__.update(inputs)
    session.window = ReactiveWindowV1.resolve(len(session.idx), 3, 5)
    session.result_idx = session.idx[3:5]
    calls = []
    payloads = {
        3: dict(
            equity=1001.0, positions=(1.0, -2.0), fee=0.25, turnover=2.0,
            funding=0.5, initial_margin=11.0, maintenance_margin=1.0,
            event_count=0, rejected_count=1, canceled_count=2,
        ),
        4: dict(
            equity=1002.0, positions=(3.0, -4.0), fee=0.75, turnover=5.0,
            funding=1.5, initial_margin=22.0, maintenance_margin=2.0,
            event_count=0, rejected_count=3, canceled_count=4,
        ),
    }

    def step(bar, codes, values, expiry):
        assert codes.shape[0] == values.shape[0] == expiry.shape[0] == 0
        calls.append(("step", bar))
        return payloads[bar]

    # The fallback argument to getattr(step_typed, step) is evaluated eagerly.
    session._core = SimpleNamespace(
        step=step, step_typed=step,
        reset=lambda: calls.append(("reset",)),
        begin_fresh_at=lambda bar: calls.append(("seek", bar)),
    )
    session.symbols_tuple = tuple(session.symbols)
    session._projection = bridge._RustNativeProjection(np.zeros(2), session.initial_capital)
    session._full_contract = session._r2_capable = True
    session._chronology_projection = session._chronology_last_payload = None
    session._owned_projection = None
    session.native_order_ambiguity_capture_limit = None
    session.chronology = session.online_score = None
    session.closed = session.poisoned = False
    session.processed_bar = session.window.start - 1
    session.generation = session.reset_count = 0
    session._full_command_buffer = bridge.RustFullCommandBuffer()
    session._command_buffer = bridge.RustCommandBuffer()
    session.scheduled, session._scheduled_primitive = {}, {}
    session._commands_by_id, session._id_to_code, session._id_values = {}, {}, []
    session._writer_order_handles = set()
    session.fills, session.events = [], []
    session.fills_by_bar, session.events_by_bar = {}, {}
    session.empty_fills = session.empty_events = session.empty_active_orders = ()
    session._active_snapshot_cache = ()
    session.emit_context_margin = session.emit_context_positions = True
    session.emit_context_fills = session.emit_context_events = True
    session.emit_context_active_orders = True
    session.retain_fill_ledger = session.retain_event_ledger = True
    session.size_helper = session._size_order
    session.execution_counters = dict.fromkeys((
        "bars_processed", "commands_compiled", "command_buffer_growths",
        "bytes_copied_to_rust", "pyo3_calls", "gil_reacquisitions",
        "command_bytes_copied", "active_snapshot_materializations",
        "order_delta_rows", "position_delta_rows", "callback_projection_bytes",
        "result_bytes_copied", "contexts_materialized",
    ), 0)
    for name in PATHS:
        shape = (session.window.size, 2) if name == "pos_path" else session.window.size
        dtype = np.int64 if name in {"rejected_bar", "canceled_bar"} else np.float64
        setattr(session, name, np.zeros(shape, dtype=dtype))
    return SimpleNamespace(session=session, calls=calls)


def test_process_window_writes_only_local_result_rows(window_owner):
    session = window_owner.session
    session.process_bar(4)
    session.process_bar(4)
    assert window_owner.calls == [("step", 3), ("step", 4)]
    assert session.processed_bar == 4
    assert session.execution_counters["bars_processed"] == 2
    expected = {
        "equity_path": [1001.0, 1002.0], "pos_path": [[1.0, -2.0], [3.0, -4.0]],
        "fee_path": [0.25, 0.75], "turnover_path": [2.0, 5.0],
        "funding_path": [0.5, 1.5], "initial_margin_path": [11.0, 22.0],
        "maintenance_margin_path": [1.0, 2.0],
        "rejected_bar": [1, 3], "canceled_bar": [2, 4],
    }
    for name, values in expected.items():
        np.testing.assert_array_equal(getattr(session, name), values)
    pd.testing.assert_index_equal(session.result_idx, session.idx[3:5])


def test_context_uses_absolute_market_bar_and_window_local_margin(window_owner):
    session = window_owner.session
    for bar, equity, margin, maintenance, positions in (
        (3, 1001.0, 11.0, 1.0, {"A": 1.0, "B": -2.0}),
        (4, 1002.0, 22.0, 2.0, {"A": 3.0, "B": -4.0}),
    ):
        context = session.context(bar)
        assert context.bar_index == bar
        assert context.timestamp == session.idx[bar]
        assert context.equity == equity
        assert context.initial_margin == margin
        assert context.maintenance_margin == maintenance
        assert context.available_equity == equity - margin
        assert context.positions == positions
        for name, source in (
            ("open", session.opens_arr), ("high", session.market_arrays.highs),
            ("low", session.market_arrays.lows), ("close", session.market_arrays.closes),
            ("volume", session.volumes_arr),
        ):
            np.testing.assert_array_equal(getattr(context, name), source[bar])
    assert window_owner.calls == [("step", 3), ("step", 4)]


@pytest.mark.parametrize("bar", [2, 5, 6])
def test_process_rejects_preload_and_suffix_before_fake_step(window_owner, bar):
    with pytest.raises(ValueError, match="window"):
        window_owner.session.process_bar(bar)
    assert window_owner.calls == []
    assert window_owner.session.processed_bar == 2
    for name in PATHS:
        assert not np.any(getattr(window_owner.session, name))


def test_reset_reseeks_window_and_clears_local_buffers_without_replacing_market(window_owner):
    session = window_owner.session
    session.process_bar(4)
    paths = {name: getattr(session, name) for name in PATHS}
    idx, market, opens = session.idx, session.market_arrays, session.opens_arr
    session.scheduled[4] = [object()]
    session._scheduled_primitive[4] = [object()]
    session._writer_order_handles.add(1)
    session.fills.append(object())
    session.events.append(object())
    session.fills_by_bar[4] = [object()]
    session.events_by_bar[4] = [object()]
    session._commands_by_id["old"] = object()
    session._id_to_code["old"] = 0
    session._id_values.append("old")
    session._active_snapshot_cache = (object(),)
    session.poisoned = True

    session.reset()

    assert window_owner.calls == [("step", 3), ("step", 4), ("reset",), ("seek", 3)]
    assert session.processed_bar == 2
    assert session.generation == session.reset_count == 1
    assert not session.poisoned
    assert session.equity == session.initial_capital
    np.testing.assert_array_equal(session.current_pos, [0.0, 0.0])
    assert session.last_initial_margin == session.last_maintenance_margin == 0.0
    for name, path in paths.items():
        assert getattr(session, name) is path
        assert not np.any(path)
    for name in (
        "scheduled", "_scheduled_primitive", "_writer_order_handles", "fills", "events",
        "fills_by_bar", "events_by_bar", "_commands_by_id", "_id_to_code", "_id_values",
        "_active_snapshot_cache",
    ):
        assert not getattr(session, name)
    assert session.idx is idx
    assert session.market_arrays is market
    assert session.opens_arr is opens
    pd.testing.assert_index_equal(session.result_idx, idx[3:5])

    context = session.context(3)
    assert window_owner.calls[-1] == ("step", 3)
    assert context.bar_index == 3
    assert context.timestamp == idx[3]
    assert context.initial_margin == 11.0
    assert context.available_equity == 990.0
    assert session.equity_path[1] == 0.0
