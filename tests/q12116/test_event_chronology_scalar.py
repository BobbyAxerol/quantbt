"""Pure scalar admission/storage witnesses; never execute a financial owner."""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from types import MethodType, SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt.backends import _native_event_rust as bridge
from quantbt.backends import native_event as routing
from quantbt.backends import native_event_chronological_public as public
from quantbt.backends import native_event_chronological_score as scalar
from quantbt.backends.native_event_chronological_rust import RustChronologyProjection
from quantbt.backends.native_event_chronological_tape import bind_commands, validate_native_scopes
from quantbt.backends.native_event_parent_outcomes import ParentOutcomeStore
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
from quantbt.core.order_compiler import (
    CompiledOrderCommandArrays, command_tape_fingerprint, compile_order_commands,
)
from quantbt.core.orders import OrderAction, OrderCommand
from quantbt.core.preprocessor import PreparedMarketArrays, build_market_arrays, market_data_signature
from quantbt.core.results import NativeEventScalarScoreResult
from quantbt.core.runtime_governance import RuntimeBudgetError, RuntimeBudgetV1, RuntimeCanceledError
from quantbt.core.schema import AccountConfig, OrderSide, OrderType, TimeInForce


UNSUPPORTED_NATIVE_SCOPES = (
    pytest.param({"tag": "selected"}, id="tag"),
    pytest.param({"tag_prefix": "selected-"}, id="tag_prefix"),
    pytest.param({"metadata": {"campaign_id": "campaign"}}, id="campaign_id"),
    pytest.param({"metadata": {"cycle_id": "cycle"}}, id="cycle_id"),
    pytest.param({"metadata": {"level_id": "level"}}, id="level_id"),
)


def forbidden(*args, **kwargs):
    pytest.fail("pure scalar witness reached an account, native constructor/import, or kernel")


@pytest.fixture(autouse=True)
def no_account_native_or_kernel(monkeypatch):
    monkeypatch.setattr(bridge, "_load_extension", forbidden)
    # Patch the classes themselves so aliases imported by other modules are guarded too.
    for constructor in (
        routing._NativeEventReactiveSession, bridge.RustFullRunner,
        bridge.RustBatchedRunner, bridge.RustBatchedSession,
        bridge.RustReactiveSessionAdapter, bridge.RustReactiveNumericCoRuntime,
        bridge.RustReactiveCandidateBatchCoRuntime, routing._OnlineScoreState,
        RustChronologyProjection,
    ):
        monkeypatch.setattr(constructor, "__init__", forbidden)
    monkeypatch.setattr(routing.NativeEventBackend, "_create_reactive_session", forbidden)
    monkeypatch.setattr(routing, "_engine_event_v1", forbidden)
    monkeypatch.setattr(routing, "_engine_event_v2", forbidden)


@dataclass(frozen=True)
class ScalarInputs:
    idx: pd.DatetimeIndex
    profile: ChronologicalOHLCV1
    commands: tuple[OrderCommand, ...]
    compiled: CompiledOrderCommandArrays
    market: PreparedMarketArrays
    opens: np.ndarray


def order(idx, bar, order_id, **changes):
    values = dict(timestamp=idx[bar], symbol="A", side=OrderSide.BUY,
                  order_type=OrderType.STOP_LIMIT, qty=1.0, price=99.0,
                  trigger_price=101.0, order_id=order_id)
    values.update(changes)
    return OrderCommand(**values)


@pytest.fixture
def prepared():
    idx = pd.date_range("2024-01-01", periods=6, freq="h", tz="UTC").as_unit("ns")
    profile = ChronologicalOHLCV1(
        tuple(int(value) - 45 * 60 * 10**9 for value in idx.asi8), "OHLC")
    commands = (order(idx, 3, "late"), order(idx, 1, "early"), order(idx, 1, "tie"))
    compiled = compile_order_commands(idx, commands, {"A": 0})
    market = build_market_arrays(
        symbols=["A"], idx=idx,
        closes_dict={"A": pd.Series(100.0, index=idx)},
        highs_dict={"A": pd.Series(104.0, index=idx)},
        lows_dict={"A": pd.Series(96.0, index=idx)},
        funding_dict={"A": pd.Series(0.0, index=idx)})
    opens = np.full((len(idx), 1), 100.0)
    opens.setflags(write=False)
    return ScalarInputs(idx, profile, commands, compiled, market, opens)


def backend(prepared, *, profile=None, budget=None):
    return routing.NativeEventBackend(routing.NativeEventConfig(
        account=AccountConfig(initial_capital=1000.0, leverage=2.0),
        execution_contract=prepared.profile if profile is None else profile,
        native_backend="python", report_level="score", audit_sink="none", use_funding=False,
        runtime_budget=RuntimeBudgetV1() if budget is None else budget))


def score(engine, prepared, **changes):
    arguments = dict(datetime_index=prepared.idx, compiled_commands=prepared.compiled,
                     market_arrays=prepared.market, opens=prepared.opens)
    arguments.update(changes)
    return engine.run_compiled_tape_score(**arguments)


def changed_primitive(compiled, name, *, reseal):
    values = getattr(compiled, name).copy()
    values[0] += 1
    values.setflags(write=False)
    changed = replace(compiled, **{name: values})
    return replace(changed, tape_fingerprint=command_tape_fingerprint(changed)) if reseal else changed


def test_scalar_and_public_share_binding_and_static_driver():
    assert scalar.bind_commands is public.bind_commands is bind_commands
    assert scalar.advance_static is public.advance_static
    assert scalar.validate_native_scopes is public.validate_native_scopes is validate_native_scopes


@pytest.mark.parametrize("action", (OrderAction.PLACE, OrderAction.AMEND, OrderAction.CANCEL))
def test_scalar_v4_compiled_tape_rejects_non_label_source_clock(prepared, action):
    for offset in (-1, 1):
        at = prepared.idx[2] + pd.Timedelta(offset, unit="ns")
        if action is OrderAction.PLACE:
            command = OrderCommand(timestamp=at, symbol="A", order_id="market",
                                   side=OrderSide.BUY, order_type=OrderType.MARKET, qty=1.)
        else:
            command = OrderCommand(timestamp=at, order_id=action.value, action=action,
                                   target_order_id="working", price=110. if action is OrderAction.AMEND else None)
        compiled = compile_order_commands(prepared.idx, (command,), {"A": 0})
        with pytest.raises(ValueError, match="exact effective close label"):
            score(backend(prepared), prepared, compiled_commands=compiled)


def test_declared_lot_rules_reach_the_scalar_owner_before_account_construction(prepared,monkeypatch):
    engine=backend(prepared)
    class Captured(Exception):pass
    def create(**kwargs):
        rules=kwargs['constraints']
        assert rules.symbols==('A',)
        assert rules.qty_step[0]==.001 and rules.min_qty[0]==.1 and rules.min_notional[0]==5.
        raise Captured()
    monkeypatch.setattr(engine,'_create_reactive_session',create)
    with pytest.raises(Captured):score(engine,prepared,qty_step=.001,min_qty=.1,min_notional=5.)


@pytest.mark.parametrize("scope", UNSUPPORTED_NATIVE_SCOPES)
@pytest.mark.parametrize("falsey", (False, True))
def test_native_cancel_all_rejects_each_unencoded_scope(prepared, scope, falsey):
    if falsey:
        scope = ({"metadata": dict.fromkeys(scope["metadata"])} if "metadata" in scope
                 else dict.fromkeys(scope, ""))
    command = OrderCommand(timestamp=prepared.idx[2], action=OrderAction.CANCEL_ALL, **scope)
    with pytest.raises(NotImplementedError, match="CANCEL_ALL tag/metadata scopes.*native command ABI"):
        validate_native_scopes((prepared.commands[1], command))


@pytest.mark.parametrize("scope", (
    pytest.param({}, id="unfiltered"),
    pytest.param({"symbol": "A"}, id="symbol"),
    pytest.param({"group_id": "group"}, id="group"),
    pytest.param({"parent_order_id": "parent"}, id="parent"),
    pytest.param({"side": OrderSide.BUY}, id="side"),
    pytest.param({"order_type": OrderType.LIMIT}, id="type"),
    pytest.param({"oco_group_id": "oco"}, id="oco_group"),
    pytest.param({"tag": None, "tag_prefix": None, "metadata": {"note": "audit"}}, id="no_scope"),
    pytest.param({"symbol": "A", "group_id": "group", "parent_order_id": "parent",
                  "side": OrderSide.SELL, "order_type": OrderType.STOP_LIMIT,
                  "oco_group_id": "oco"}, id="combined"),
))
def test_native_cancel_all_accepts_filters_encoded_by_the_native_abi(prepared, scope):
    command = OrderCommand(timestamp=prepared.idx[2], action=OrderAction.CANCEL_ALL, **scope)
    assert validate_native_scopes((command,)) is None
    assert validate_native_scopes(()) is None


@pytest.mark.parametrize("scope", UNSUPPORTED_NATIVE_SCOPES)
def test_native_scope_guard_does_not_reject_place_metadata_or_tags(prepared, scope):
    command = replace(prepared.commands[1], **scope)
    assert command.action is OrderAction.PLACE
    assert validate_native_scopes((command,)) is None


@pytest.mark.parametrize("scope", UNSUPPORTED_NATIVE_SCOPES)
def test_fake_native_scalar_selection_rejects_unencoded_scope_before_owner_creation(
    prepared, monkeypatch, scope,
):
    engine = backend(prepared)
    engine.config = replace(engine.config, native_backend="rust")
    selection = replace(engine._backend_selection, requested="rust", resolved="rust")
    command = OrderCommand(timestamp=prepared.idx[2], action=OrderAction.CANCEL_ALL, **scope)
    compiled = compile_order_commands(prepared.idx, (command,), {"A": 0})
    selections, capabilities_read, creations = [], [], []

    def select(**kwargs):
        selections.append(kwargs)
        return selection

    def create(**kwargs):
        creations.append(kwargs)
        forbidden()

    def capabilities():
        capabilities_read.append(True)
        return {}

    monkeypatch.setattr(scalar, "resolve_native_event_backend", select)
    monkeypatch.setattr(bridge, "_require_r1_extension", lambda: SimpleNamespace(capabilities=capabilities))
    monkeypatch.setattr(engine, "_create_reactive_session", create)
    monkeypatch.setattr(scalar, "advance_static", forbidden)
    with pytest.raises(NotImplementedError, match="CANCEL_ALL scopes require native_event_cancel_creator_scope_v1") as caught:
        score(engine, prepared, compiled_commands=compiled)
    assert len(selections) == 1
    assert selections[0]["requested"] == "rust"
    assert selections[0]["workload_id"] == "event_chronological_v4"
    assert selections[0]["strategy_mode"] == "static_commands"
    assert selections[0]["profile"] == "score"
    assert capabilities_read == [True]
    assert creations == []
    assert not hasattr(caught.value, "quantbt_partial_owner")
    telemetry = engine.runtime_diagnostics["telemetry"]
    assert telemetry["python_runs"] == telemetry["native_runs"] == 0


def test_projection_scope_rejection_retains_owner_and_unsubmitted_commands_without_identity_mutation(prepared):
    previous = prepared.commands[0]
    owner = SimpleNamespace(_id_values=["existing"], _commands_by_id={"existing": previous})
    projection = object.__new__(RustChronologyProjection)
    projection.owner = owner
    projection.commands = (previous,)
    previous_commands = projection.commands
    projection.sequence = 7
    projection.sources = {6: previous}
    projection.creators = {0: previous}
    projection.anonymous = {1}
    commands = [
        replace(prepared.commands[1], order_id=None),
        OrderCommand(timestamp=prepared.idx[2], action=OrderAction.CANCEL_ALL, tag_prefix="selected-"),
    ]
    codes = np.full((2, 13), -1, dtype=np.int64)
    values = np.full((2, 3), 42.0)
    expiry = np.full(2, -1, dtype=np.int64)
    before = (codes.copy(), values.copy(), expiry.copy())

    with pytest.raises(NotImplementedError, match="CANCEL_ALL tag/metadata scopes.*native command ABI") as caught:
        projection.prepare(commands, codes, values, expiry)

    assert caught.value.quantbt_partial_owner is owner
    unsubmitted = caught.value.quantbt_unsubmitted_commands
    assert isinstance(unsubmitted, tuple) and len(unsubmitted) == len(commands)
    assert all(actual is original for actual, original in zip(unsubmitted, commands))
    assert projection.commands is previous_commands
    assert projection.sequence == 7
    assert projection.sources == {6: previous}
    assert projection.creators == {0: previous}
    assert projection.anonymous == {1}
    assert owner._id_values == ["existing"]
    assert owner._commands_by_id == {"existing": previous}
    for actual, original in zip((codes, values, expiry), before):
        np.testing.assert_array_equal(actual, original)


def test_binding_preserves_exact_objects_stable_order_and_implicit_source(prepared):
    expected = (prepared.commands[1], prepared.commands[2], prepared.commands[0])
    assert [original for original, _ in prepared.compiled.sorted_commands] == [1, 2, 0]
    explicit, timing = bind_commands(chronology=prepared.profile, compiled=prepared.compiled,
                                     idx=prepared.idx, commands=prepared.commands)
    implicit, again = bind_commands(chronology=prepared.profile, compiled=prepared.compiled,
                                   idx=prepared.idx)
    assert all(actual is original for actual, original in zip(explicit, expected))
    assert all(actual is original for actual, original in zip(implicit, expected))
    assert len(explicit) == len(implicit) == 3
    assert timing == again and len(timing) == 64
    assert prepared.compiled.tape_fingerprint == command_tape_fingerprint(prepared.compiled)


@pytest.mark.parametrize("mismatch", ("equal_copy", "reordered", "missing"))
def test_binding_rejects_nonoriginal_source_objects(prepared, mismatch):
    commands = prepared.commands
    if mismatch == "equal_copy":
        commands = tuple(replace(command) for command in commands)
        assert commands == prepared.commands
        assert all(copy is not original for copy, original in zip(commands, prepared.commands))
    elif mismatch == "reordered":
        commands = commands[::-1]
    else:
        commands = commands[:-1]
    with pytest.raises(ValueError, match="must own the exact command objects"):
        bind_commands(chronology=prepared.profile, compiled=prepared.compiled,
                      idx=prepared.idx, commands=commands)


@pytest.mark.parametrize("damage", ("missing", "duplicate", "outside", "negative", "not_command"))
def test_binding_requires_complete_typed_source_permutation(prepared, damage):
    rows = list(prepared.compiled.sorted_commands)
    if damage == "missing":
        rows.pop()
    elif damage == "duplicate":
        rows[0] = (rows[1][0], rows[0][1])
    elif damage == "outside":
        rows[0] = (len(rows), rows[0][1])
    elif damage == "negative":
        rows[0] = (-1, rows[0][1])
    else:
        rows[0] = (rows[0][0], None)
    broken = replace(prepared.compiled, sorted_commands=tuple(rows))
    with pytest.raises(ValueError, match="complete command permutation"):
        bind_commands(chronology=prepared.profile, compiled=broken, idx=prepared.idx)


def test_binding_requires_actual_compiled_command_arrays(prepared):
    with pytest.raises(TypeError, match="CompiledOrderCommandArrays"):
        bind_commands(chronology=prepared.profile, compiled=prepared.market, idx=prepared.idx)


@pytest.mark.parametrize("name", (
    "command_qty", "command_price", "command_trigger_price", "command_bar",
    "command_ptr", "original_index",
))
@pytest.mark.parametrize("reseal", (False, True))
def test_binding_rejects_primitive_source_mismatch_even_with_recomputed_digest(prepared, name, reseal):
    broken = changed_primitive(prepared.compiled, name, reseal=reseal)
    assert (command_tape_fingerprint(broken) == broken.tape_fingerprint) is reseal
    with pytest.raises(ValueError, match="primitives do not match source commands/calendar"):
        bind_commands(chronology=prepared.profile, compiled=broken, idx=prepared.idx)


def test_binding_rejects_changed_source_even_when_primitive_digest_is_intact(prepared):
    rows = list(prepared.compiled.sorted_commands)
    original, command = rows[0]
    rows[0] = (original, replace(command, qty=2.0))
    broken = replace(prepared.compiled, sorted_commands=tuple(rows))
    assert command_tape_fingerprint(broken) == broken.tape_fingerprint
    with pytest.raises(ValueError, match="primitives do not match source commands/calendar"):
        bind_commands(chronology=prepared.profile, compiled=broken, idx=prepared.idx)


@pytest.mark.parametrize("field", ("qty", "price", "trigger_price"))
def test_binding_rejects_nan_even_when_source_and_primitive_hashes_agree(prepared, field):
    command = replace(prepared.commands[1])
    compiled = compile_order_commands(prepared.idx, (command,), {"A": 0})
    # A restored source and primitive tape can predate typed numeric validation.
    object.__setattr__(command, field, np.nan)
    name = f"command_{field}"
    values = getattr(compiled, name).copy()
    values[0] = np.nan
    values.setflags(write=False)
    compiled = replace(compiled, **{name: values})
    compiled = replace(compiled, tape_fingerprint=command_tape_fingerprint(compiled))
    assert command_tape_fingerprint(compiled) == compiled.tape_fingerprint
    with pytest.raises(ValueError, match="prices/quantities must be finite"):
        bind_commands(chronology=prepared.profile, compiled=compiled, idx=prepared.idx)


@pytest.mark.parametrize("action", (OrderAction.PLACE, OrderAction.REPLACE))
def test_binding_rejects_reused_place_or_replacement_ids(prepared, action):
    commands = (order(prepared.idx, 1, "same"),
                order(prepared.idx, 2, "same", action=action,
                      target_order_id="same" if action is OrderAction.REPLACE else None))
    compiled = compile_order_commands(prepared.idx, commands, {"A": 0})
    with pytest.raises(ValueError, match="order IDs must be unique"):
        bind_commands(chronology=prepared.profile, compiled=compiled, idx=prepared.idx)


def test_binding_allows_amend_cancel_and_anonymous_commands(prepared):
    commands = (
        order(prepared.idx, 1, "named"), order(prepared.idx, 1, None), order(prepared.idx, 1, None),
        OrderCommand(timestamp=prepared.idx[2], action=OrderAction.AMEND,
                     order_id="named", target_order_id="named", qty=2.0),
        OrderCommand(timestamp=prepared.idx[3], action=OrderAction.CANCEL,
                     order_id="named", target_order_id="named"),
    )
    compiled = compile_order_commands(prepared.idx, commands, {"A": 0})
    ordered, _ = bind_commands(chronology=prepared.profile, compiled=compiled, idx=prepared.idx)
    assert all(actual is original for actual, original in zip(ordered, commands))


def test_binding_rejects_bar_zero_commands(prepared):
    compiled = compile_order_commands(prepared.idx, (order(prepared.idx, 0, "too_early"),), {"A": 0})
    with pytest.raises(ValueError, match="must follow the opening observation"):
        bind_commands(chronology=prepared.profile, compiled=compiled, idx=prepared.idx)


@pytest.mark.parametrize("expiry", ("inside_bar", "naive_boundary"))
def test_binding_rejects_expiry_without_exact_aware_boundary(prepared, expiry):
    value = (prepared.idx[2] - pd.Timedelta(nanoseconds=1) if expiry == "inside_bar"
             else prepared.idx[2].tz_localize(None))
    compiled = compile_order_commands(prepared.idx, (
        order(prepared.idx, 1, "expiry", tif=TimeInForce.GTD, expires_at=value),), {"A": 0})
    message = "explicit opening or closing boundary" if expiry == "inside_bar" else "explicit timezone"
    with pytest.raises(ValueError, match=message):
        bind_commands(chronology=prepared.profile, compiled=compiled, idx=prepared.idx)


def test_open_and_close_expiry_collide_only_in_frozen_primitive_fingerprint(prepared):
    opening = pd.Timestamp(prepared.profile.opening_ns[2], tz="UTC")
    closing = prepared.idx[2]
    assert opening.value != closing.value
    tapes, identities = [], []
    for expiry in (opening, closing):
        command = order(prepared.idx, 1, "expiry", tif=TimeInForce.GTD, expires_at=expiry)
        compiled = compile_order_commands(prepared.idx, (command,), {"A": 0})
        ordered, timing = bind_commands(chronology=prepared.profile, compiled=compiled, idx=prepared.idx)
        assert ordered[0] is command
        np.testing.assert_array_equal(compiled.command_expires_bar, [2])
        tapes.append(compiled)
        identities.append(timing)
    assert tapes[0].tape_fingerprint == tapes[1].tape_fingerprint
    assert command_tape_fingerprint(tapes[0]) == command_tape_fingerprint(tapes[1])
    assert identities[0] != identities[1]


def test_timing_identity_separates_path_and_full_opening_window(prepared):
    interior = list(prepared.profile.opening_ns)
    interior[2] += 1
    profiles = (
        prepared.profile, replace(prepared.profile, path="OLHC"),
        replace(prepared.profile, opening_ns=tuple(value + 1 for value in prepared.profile.opening_ns)),
        replace(prepared.profile, opening_ns=tuple(interior)),
    )
    timings = []
    primitive = prepared.compiled.tape_fingerprint
    for profile in profiles:
        profile.validate_market(prepared.idx, prepared.market, prepared.opens)
        _, timing = bind_commands(chronology=profile, compiled=prepared.compiled, idx=prepared.idx)
        timings.append(timing)
        assert prepared.compiled.tape_fingerprint == primitive
    assert len({profile.fingerprint for profile in profiles}) == len(set(timings)) == 4


def test_scalar_requires_explicit_opens_before_owner_creation(prepared):
    with pytest.raises(ValueError, match="event_lifecycle_v4_chronological requires explicit opens"):
        score(backend(prepared), prepared, opens=None)


@pytest.mark.parametrize("damage", ("length", "overlap", "opening_at_close", "nat"))
def test_scalar_rejects_invalid_window_clocks_before_owner_creation(prepared, damage):
    openings = list(prepared.profile.opening_ns)
    if damage == "length":
        openings.pop()
    elif damage == "overlap":
        openings[2] = int(prepared.idx.asi8[1]) - 1
    elif damage == "opening_at_close":
        openings[2] = int(prepared.idx.asi8[2])
    else:
        openings[0] = int(np.iinfo(np.int64).min)
    profile = replace(prepared.profile, opening_ns=tuple(openings))
    message = "aligned explicit UTC opening/closing clocks" if damage == "length" else "intervals overlap or are invalid"
    with pytest.raises(ValueError, match=message):
        score(backend(prepared, profile=profile), prepared)


def test_scalar_rejects_interior_calendar_alias_with_unchanged_outer_timestamps(prepared):
    calendar = list(prepared.idx)
    calendar[2] += pd.Timedelta(nanoseconds=1)
    different = pd.DatetimeIndex(calendar)
    signature = market_data_signature(different, ["A"])
    original = prepared.market.signature
    assert signature != original
    assert replace(signature, calendar_sha256=None) == replace(original, calendar_sha256=None)
    market = replace(prepared.market, idx=different)
    with pytest.raises(ValueError, match="full exact reporting calendar"):
        score(backend(prepared), prepared, market_arrays=market)


@pytest.mark.parametrize("bad_opens", ("nan", "zero", "missing_symbol", "shape"))
def test_scalar_rejects_invalid_open_prices_before_owner_creation(prepared, bad_opens):
    opens = prepared.opens.copy()
    message = "aligned finite positive OHLC arrays"
    if bad_opens == "nan":
        opens[2, 0] = np.nan
    elif bad_opens == "zero":
        opens[2, 0] = 0.0
    elif bad_opens == "missing_symbol":
        opens = {}
    else:
        opens = opens[:-1]
        message = r"opens must match prepared market \(bars, symbols\) shape"
    with pytest.raises(ValueError, match=message):
        score(backend(prepared), prepared, opens=opens)


@pytest.mark.parametrize("field", ("initial_capital", "maintenance_ratio", "slippage"))
def test_scalar_rejects_nan_account_overrides_before_owner_creation(prepared, field):
    with pytest.raises(ValueError, match="scalar account/execution inputs must be finite and valid"):
        score(backend(prepared), prepared, **{field: np.nan})


@pytest.mark.parametrize("field", ("contract_size", "leverage", "fee_rate"))
def test_scalar_rejects_nan_symbol_overrides_at_their_actual_ingress(prepared, field):
    with pytest.raises(ValueError, match="per-symbol financial configuration must be finite"):
        score(backend(prepared), prepared, **{field: {"A": np.nan}})


@pytest.mark.parametrize("trading_days", (True, False, 0, -1, 1.5))
def test_scalar_rejects_invalid_trading_days_before_owner_creation(prepared, trading_days):
    with pytest.raises(ValueError, match="trading_days must be a positive integer"):
        score(backend(prepared), prepared, trading_days=trading_days)


@pytest.mark.parametrize("field,code", (("max_commands", "MAX_COMMANDS"), ("max_orders", "MAX_ORDERS")))
def test_scalar_rejects_prelaunch_budget_before_owner_creation(prepared, field, code):
    engine = backend(prepared, budget=RuntimeBudgetV1(**{field: 1}))
    with pytest.raises(RuntimeBudgetError, match=field) as caught:
        score(engine, prepared)
    assert caught.value.code == code
    telemetry = engine.runtime_diagnostics["telemetry"]
    assert telemetry["budget_rejections"] == 1
    assert telemetry["python_runs"] == telemetry["native_runs"] == 0


def test_scalar_honors_cancellation_before_owner_creation(prepared):
    engine = backend(prepared)
    engine.cancel("scalar prelaunch witness")
    with pytest.raises(RuntimeCanceledError, match="scalar prelaunch witness"):
        score(engine, prepared)
    telemetry = engine.runtime_diagnostics["telemetry"]
    assert telemetry["canceled_runs"] == 1
    assert telemetry["python_runs"] == telemetry["native_runs"] == 0


def test_scalar_binds_arrays_to_source_before_owner_creation(prepared):
    broken = changed_primitive(prepared.compiled, "command_qty", reseal=True)
    with pytest.raises(ValueError, match="primitives do not match source commands/calendar"):
        score(backend(prepared), prepared, compiled_commands=broken)


@pytest.mark.parametrize("failure_stage,error_type", (
    (None, RuntimeError), ("advance", RuntimeError), ("finalize", RuntimeError),
    ("result", RuntimeError), ("advance", KeyboardInterrupt),
))
def test_fake_scalar_owner_is_advanced_once_and_retained_exactly_on_failure(
    prepared, monkeypatch, failure_stage, error_type,
):
    engine = backend(prepared)
    owner = SimpleNamespace(online_score=SimpleNamespace(trading_days=None), execution_counters={})
    error = error_type("scalar fake-owner custody witness")
    calls, creations, advances, reductions = [], [], [], []
    assert scalar.advance_static is public.advance_static

    def create(**kwargs):
        calls.append("create")
        creations.append(kwargs)
        return owner

    def advance(actual_backend, **kwargs):
        assert actual_backend is engine
        calls.append("advance")
        advances.append(kwargs)
        if failure_stage == "advance":
            raise error

    def finalize():
        calls.append("finalize")
        if failure_stage == "finalize":
            raise error

    expected_result = NativeEventScalarScoreResult(
        final_equity=1000.0, final_positions=np.zeros(1), fill_count=0, rejection_count=0,
        cancellation_count=0, liquidated=False, liquidation_bar=-1, metrics={})

    def reduce(**kwargs):
        calls.append("result")
        reductions.append(kwargs)
        if failure_stage == "result":
            raise error
        return expected_result

    owner.finalize_context_observability = finalize
    monkeypatch.setattr(engine, "_create_reactive_session", create)
    monkeypatch.setattr(scalar, "advance_static", advance)
    monkeypatch.setattr(public, "advance_static", advance)
    monkeypatch.setattr(engine, "_reactive_session_score_result", reduce)
    monkeypatch.setattr(engine, "_reactive_session_result", forbidden)
    monkeypatch.setattr(engine, "_attach_reactive_accounting_trace", forbidden)

    if failure_stage is None:
        assert score(engine, prepared, trading_days=252) is expected_result
    else:
        with pytest.raises(error_type) as caught:
            score(engine, prepared, trading_days=252)
        assert caught.value is error
        assert caught.value.quantbt_partial_owner is owner

    expected_calls = ["create", "advance", "finalize", "result"]
    if failure_stage is not None:
        expected_calls = expected_calls[:expected_calls.index(failure_stage) + 1]
    assert calls == expected_calls
    assert len(creations) == len(advances) == 1
    created = creations[0]
    assert created["chronology"] is prepared.profile
    assert created["market_arrays"] is prepared.market
    assert created["retain_terminal_orders"] is False
    assert created["initial_capital"] == 1000.0
    assert created["use_funding"] is False
    requirements = created["score_requirements"]
    assert isinstance(requirements, routing.NativeEventScoreRequirements)
    assert {name for name, enabled in asdict(requirements).items() if enabled} == {"need_trade_stats"}
    assert owner.online_score.trading_days == 252
    assert advances[0]["owner"] is owner
    assert advances[0]["selection"] is created["backend_selection"]
    assert advances[0]["compiled"] is prepared.compiled
    assert advances[0]["idx"] is created["idx"]
    assert advances[0]["idx"].equals(prepared.idx)
    expected_order = tuple(command for _, command in prepared.compiled.sorted_commands)
    assert len(advances[0]["ordered"]) == len(expected_order)
    assert all(actual is original for actual, original in zip(advances[0]["ordered"], expected_order))
    if reductions:
        reduced = reductions[0]
        assert reduced["session"] is owner
        assert reduced["requirements"] is requirements
        assert reduced["trading_days"] == 252
        metadata = reduced["metadata"]
        assert metadata["authoritative_mutable_state_count"] == 1
        assert metadata["primary_engine_runs"] == 1
        assert metadata["oracle_engine_runs"] == 0
        assert metadata["compiled_tape_fingerprint"] == prepared.compiled.tape_fingerprint
        _, timing = bind_commands(chronology=prepared.profile, compiled=prepared.compiled, idx=prepared.idx)
        assert metadata["chronological_command_timing_fingerprint"] == timing


@pytest.mark.parametrize("chronological", (False, True))
@pytest.mark.parametrize("compact", (False, True))
def test_storage_only_preserves_v4_cancel_scope_metadata_without_an_account(prepared, chronological, compact):
    command = replace(prepared.commands[1], oco_group_id="protection", metadata={
        "campaign_id": "campaign", "cycle_id": "cycle", "level_id": "level"})
    events = []
    holder = SimpleNamespace(
        chronology=prepared.profile if chronological else None, compact_score_state=compact,
        symbol_to_col={"A": 0}, parent_outcomes=ParentOutcomeStore(), command_seq=0,
        pending=[], orders=[], retain_terminal_orders=False, id_to_order={},
        closed_order_groups=set(), actual_fill_groups={}, members_by_oco_group={},
        strategy_inventory=SimpleNamespace(enabled=False) if chronological else None,
        _parent_attachment_rejected=lambda command, aliases: False,
        _event=lambda *args, **kwargs: events.append((args, kwargs)))
    holder._oco_key = MethodType(routing._NativeEventReactiveSession._oco_key, holder)
    # Invoke storage only on this holder: no session initialization, matching, or bar processing.
    state = routing._NativeEventReactiveSession._place_order(holder, 1, command, "place")
    assert isinstance(state, routing._ReactiveOrderState)
    assert holder.pending == [state]
    assert holder.id_to_order[command.order_id] is state
    assert holder.members_by_oco_group == {(None, "protection"): [state]}
    assert holder.command_seq == 1 and len(events) == 1
    assert holder.orders == []
    if chronological or not compact:
        assert state.command is command
        assert state.command.metadata is command.metadata
    else:
        assert state.command is not command
        assert state.command.metadata == {}
    assert command.metadata == {"campaign_id": "campaign", "cycle_id": "cycle", "level_id": "level"}
