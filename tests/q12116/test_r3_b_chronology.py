"""Independent public clock, lifecycle and failure witnesses for R3 package B."""

from dataclasses import replace
from hashlib import sha256
import json

import pandas as pd
import pytest

from quantbt import (
    ChronologicalOHLCV1, CloseIngressOHLCV1, OrderAction, OrderActivationPolicy, OrderCommand,
    OrderSide, OrderType, QuantBTEndpoint, TimeInForce,
)
from quantbt.backends import native_event_commit
from quantbt.backends.native_event_chronological_rust import RustChronologyProjection
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.funding_clock import FundingEventRates
from quantbt.core.event import REJECT_PARENT_OUTCOME_NOT_ELIGIBLE
from quantbt.errors import ExecutionInvariantError, NativeProtocolError


FLAT = (100, 100, 100, 100)


def _market(*rows):
    index = pd.date_range("2026-01-01", periods=len(rows), freq="4h", tz="UTC")
    return pd.DataFrame(rows, columns=("open", "high", "low", "close"), dtype=float,
                        index=index).assign(volume=1000.0)


def _command(frame, bar, identifier, *, side=OrderSide.BUY, kind=OrderType.MARKET, qty=1.0, **kwargs):
    return OrderCommand(timestamp=frame.index[bar], order_id=identifier, symbol="X", side=side,
                        order_type=kind, qty=qty, **kwargs)


class _Schedule:
    def __init__(self, commands, index):
        self.commands = {}
        self.completed = []
        for command in commands:
            observation = index.get_loc(command.timestamp) - 1
            self.commands.setdefault(observation, []).append(command)

    def on_bar_close(self, context):
        self.completed.append(context.bar_index)
        return self.commands.get(context.bar_index, ())


def _endpoint(frame, version, backend, path="OHLC", *, capacity=None, route="orders", funding=None,
              fee=0.0, slippage_bps=0.0):
    cls = ChronologicalOHLCV1 if version == 4 else CloseIngressOHLCV1
    openings = tuple((frame.index - pd.Timedelta(hours=4)).asi8.tolist())
    cap = None if capacity is None else CandleFillCapacityV1(tuple((float(qty),) for qty in capacity))
    profile = cls(opening_ns=openings, path=path, fill_capacity=cap)
    return QuantBTEndpoint.event_driven_chronological(
        chronology=profile, input_mode=route, profile="audit", backend=backend,
        initial_capital=1000.0, leverage=10.0, fee_rate=fee, slippage_bps=slippage_bps,
        use_funding=funding is not None,
        funding_rate=0.0 if funding is None else funding, qty_step=1.0,
    )


def _run(frame, commands, version, backend, path="OHLC", *, route="orders", **options):
    endpoint = _endpoint(frame, version, backend, path, route=route, **options)
    selected = {"order_commands": commands} if route == "orders" else {
        "strategy": _Schedule(commands, frame.index),
    }
    result = endpoint.simulate(data=frame, symbols=["X"], **selected)
    assert result.metadata["native_event_backend_resolved"] == backend
    return result


def _fills(result):
    return [(f.order_id, f.signed_qty, f.price, f.metadata["phase"]) for f in result.fills]


def _commands(result):
    return result.metadata["chronological_command_outcomes_v1"].set_index("order_id")


def _prepare_registered_tape(frame):
    endpoint = _endpoint(frame, 4, "python")
    chronology = endpoint.config.execution_contract

    def close_threshold(window):
        assert max(window.close_ns) <= window.cutoff_ns
        assert window.close_ns[-1] < window.effective_close_ns
        if window.market[0][-1][window.columns.index("close")] < 100.:
            return ()
        return (OrderCommand(window.effective_close_ns, symbol="X", side=OrderSide.BUY,
                             order_type=OrderType.MARKET, order_id=str(window.effective_close_ns), qty=1.),)

    source = sha256(b"synthetic-close-threshold-policy-v1").hexdigest()
    schedule = ((frame.index[2], frame.index[1]), (frame.index[3], frame.index[2]))
    tape = chronology.prepare_order_tape(frame, symbols=("X",), schedule=schedule,
                                        lookback_bars=2, producer=close_threshold, producer_sha256=source)
    return tape, close_threshold, schedule, source


@pytest.mark.parametrize("backend", ("python", "rust"))
def test_cau13_registered_static_tape_matches_raw_v4_and_cold_custody(backend):
    frame = _market(FLAT, FLAT, (90., 95., 88., 94.), FLAT)
    tape, _, _, source = _prepare_registered_tape(frame)
    restored = type(tape).from_json(tape.payload, expected_sha256=tape.identity)
    endpoint = _endpoint(frame, 4, backend)
    qualified = endpoint.simulate(data=frame, symbols=("X",), order_commands=restored)
    raw = _run(frame, (_command(frame, 2, str(frame.index[2].value)),), 4, backend)
    assert _fills(qualified) == _fills(raw) == [(str(frame.index[2].value), 1., 90., "OPEN")]
    assert qualified.equity.equals(raw.equity)
    key = "chronological_static_tape_provenance_v1"
    assert raw.metadata[key]["source"] == "caller_supplied"
    receipt = qualified.metadata[key]
    assert receipt["source"] == "registered_producer_prefix_delivery"
    assert receipt["producer_sha256"] == source and receipt["tape_sha256"] == tape.identity
    assert [entry[-2:] for entry in receipt["batches"]] == [[0, 1], [1, 1]]


def test_cau13_future_market_mutation_keeps_prefix_and_rebinds_whole_tape():
    base = _market(FLAT, FLAT, (90., 95., 88., 94.), FLAT)
    mutated = _market(FLAT, FLAT, (90., 110., 88., 104.), FLAT)
    tape, _, _, _ = _prepare_registered_tape(base)
    changed, _, _, _ = _prepare_registered_tape(mutated)
    old, new = (json.loads(value.payload) for value in (tape, changed))
    assert old["batches"][0] == new["batches"][0] and old["commands"][0] == new["commands"][0]
    assert old["batches"][1][2] != new["batches"][1][2]
    assert len(old["commands"]) == 1 and len(new["commands"]) == 2
    assert tape.identity != changed.identity
    with pytest.raises(ValueError, match="custody digest"):
        type(tape).from_json(changed.payload, expected_sha256=tape.identity)
    with pytest.raises(ValueError, match="market, symbol or V4 chronology"):
        _endpoint(mutated, 4, "python").simulate(data=mutated, symbols=("X",), order_commands=tape)


@pytest.mark.parametrize("as_mapping", (False, True), ids=("direct", "symbol-map"))
def test_cau13_rejects_alternate_market_inputs_before_account(as_mapping, monkeypatch):
    frame = _market(FLAT, FLAT, (90., 95., 88., 94.), FLAT)
    tape, _, _, _ = _prepare_registered_tape(frame)
    endpoint = _endpoint(frame, 4, "python")

    def market(value):
        return {"X": value} if as_mapping else value

    result = endpoint.simulate(data=market(frame), symbols=("X",), order_commands=tape)
    assert _fills(result) == [(str(frame.index[2].value), 1., 90., "OPEN")]

    def unexpected(*args, **kwargs):
        pytest.fail("alternate market columns reached account construction")

    monkeypatch.setattr("quantbt.endpoint.BacktestEngineV2", unexpected)
    permuted = frame.index.take([0, 1, 3, 2])
    for extra in ({"timestamp": permuted}, {"Date": permuted}, {"Volume": frame.volume / 2}):
        with pytest.raises(ValueError, match="exact lowercase OHLC"):
            endpoint.simulate(data=market(frame.assign(**extra)), symbols=("X",), order_commands=tape)


def test_cau13_rejects_future_cutoff_tape_rewrite_and_wrong_profile_before_account(monkeypatch):
    frame = _market(FLAT, FLAT, (90., 95., 88., 94.), FLAT)
    tape, producer, schedule, source = _prepare_registered_tape(frame)
    endpoint = _endpoint(frame, 4, "python")
    chronology = endpoint.config.execution_contract
    prepared = dict(symbols=("X",), lookback_bars=2, producer=producer, producer_sha256=source)
    close, valid_cutoff = schedule[0]
    with pytest.raises(ValueError, match="effective V4 Open"):
        chronology.prepare_order_tape(frame, schedule=((close, valid_cutoff + pd.Timedelta(1, unit="ns")),),
                                      **prepared)
    later_close, later_cutoff = schedule[1]

    def no_side_effect(window):
        pytest.fail("invalid later schedule row invoked the producer")

    invalid_schedule = (schedule[0], (later_close, later_cutoff + pd.Timedelta(1, unit="ns")))
    with pytest.raises(ValueError, match="effective V4 Open"):
        chronology.prepare_order_tape(frame, schedule=invalid_schedule,
                                      **dict(prepared, producer=no_side_effect))

    def unexpected(*args, **kwargs):
        pytest.fail("mismatched causal tape reached account construction")

    monkeypatch.setattr("quantbt.endpoint.BacktestEngineV2", unexpected)
    decoded = json.loads(tape.payload)
    decoded["commands"][0]["timestamp"] = frame.index[3].value
    text = json.dumps(decoded, sort_keys=True, separators=(",", ":"))
    forged = type(tape).from_json(text, expected_sha256=sha256(text.encode()).hexdigest())
    with pytest.raises(ValueError, match="prefix, schedule or command membership"):
        endpoint.simulate(data=frame, symbols=("X",), order_commands=forged)
    with pytest.raises(ValueError, match="requires V4"):
        _endpoint(frame, 5, "python").simulate(data=frame, symbols=("X",), order_commands=tape)
    with pytest.raises(ValueError, match="market, symbol or V4 chronology"):
        endpoint.simulate(data=frame, symbols=("Y",), order_commands=tape)



@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("action", ("market", "amend", "cancel"))
@pytest.mark.parametrize("gap", (False, True), ids=("adjacent", "gap"))
def test_v4_refuses_off_calendar_execution_clocks_before_the_account(backend, action, gap, monkeypatch):
    from quantbt.backends.native_event import NativeEventBackend

    frame = _market(FLAT, FLAT, (90., 95., 88., 94.), (130., 130., 130., 130.))
    if gap:
        frame.index = frame.index + pd.to_timedelta([0, 0, 1, 1], unit="h")
    if action == "market":
        prefix = ()
        command = _command(frame, 2, "market")
        expected = [("market", 1., 90., "OPEN")]
    else:
        prefix = (_command(frame, 1, "resting", kind=OrderType.LIMIT,
                           price=85. if action == "amend" else 95.),)
        command = OrderCommand(timestamp=frame.index[3], target_order_id="resting", order_id=action,
            action=OrderAction.AMEND if action == "amend" else OrderAction.CANCEL,
            price=100. if action == "amend" else None)
        expected = [] if action == "amend" else [("resting", 1., 90., "OPEN")]
    result = _run(frame, (*prefix, command), 4, backend)
    assert _fills(result) == expected
    assert result.equity.iloc[-1] == (1040. if expected else 1000.)

    def unexpected(*args, **kwargs):
        pytest.fail("off-calendar V4 request reached account construction")

    monkeypatch.setattr(NativeEventBackend, "_create_reactive_session", unexpected)
    opening = frame.index[2] - pd.Timedelta(hours=4)
    for invalid in (opening + pd.Timedelta(1, unit="ns"), frame.index[2] - pd.Timedelta(1, unit="ns"),
                    frame.index[2] + pd.Timedelta(1, unit="ns")):
        with pytest.raises(ValueError, match="exact effective close label"):
            _run(frame, (*prefix, replace(command, timestamp=invalid)), 4, backend)


def test_v4_checks_clock_of_order_below_the_lot_floor():
    frame = _market(FLAT, FLAT, FLAT)
    invalid = replace(_command(frame, 2, "below-floor", qty=.25),
                      timestamp=frame.index[1] + pd.Timedelta(1, unit="ns"))
    with pytest.raises(ValueError, match="exact effective close label"):
        _run(frame, [invalid], 4, "python")


@pytest.mark.parametrize("backend", ("python", "rust"))
def test_v5_retains_close_execution_for_off_calendar_direct_input(backend):
    frame = _market(FLAT, FLAT, (90., 95., 88., 94.))
    command = replace(_command(frame, 2, "market"), timestamp=frame.index[1] + pd.Timedelta(1, unit="ns"))
    result = _run(frame, [command], 5, backend)
    assert _fills(result) == [("market", 1., 94., "CLOSE")]


@pytest.mark.parametrize("backend", ("python", "rust"))
def test_v2_retains_close_execution_for_off_calendar_direct_input(backend):
    frame = _market(FLAT, FLAT, (90., 95., 88., 94.))
    command = replace(_command(frame, 2, "market"), timestamp=frame.index[1] + pd.Timedelta(1, unit="ns"))
    endpoint = QuantBTEndpoint.event_driven(input_mode="orders", profile="audit", backend=backend,
        execution_contract="event_lifecycle_v2_next_bar_close", initial_capital=1000., leverage=10.,
        fee_rate=0., slippage_bps=0., use_funding=False, qty_step=1.)
    result = endpoint.simulate(data=frame, symbols=["X"], order_commands=(command,))
    fill, = result.fills
    assert (fill.order_id, fill.qty, fill.price, fill.timestamp) == ("market", 1., 94., frame.index[2])


@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("side,opening,limit,expected", (
    (OrderSide.BUY, 100., None, 101.),
    (OrderSide.BUY, 90., 100., 90.9),
    (OrderSide.SELL, 110., 100., 108.9),
    (OrderSide.BUY, 90., 90.5, 90.5),
    (OrderSide.SELL, 110., 109.5, 109.5),
))
def test_open_price_improvement_slippage_cap_and_actual_fee(backend, side, opening, limit, expected):
    frame = _market(FLAT, (opening, 110., 90., 100.))
    kind = OrderType.MARKET if limit is None else OrderType.LIMIT
    row = _command(frame, 1, "cost", kind=kind, side=side, qty=2., price=limit)
    result = _run(frame, [row], 4, backend, fee=.01, slippage_bps=100.)
    fill, = result.fills
    assert fill.metadata["phase"] == "OPEN" and fill.signed_qty == 2 * side.sign
    assert fill.price == pytest.approx(expected)
    assert result.fees.tolist() == pytest.approx([0., 2 * expected / 100])
    assert result.equity.iloc[-1] == pytest.approx(1000 + 2 * side.sign * (100 - expected) - 2 * expected / 100)


@pytest.mark.parametrize("version", (4, 5))
@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
@pytest.mark.parametrize("backend", ("python", "rust"))
def test_ex26_through_29_static_and_reactive_obey_the_same_modeled_points(version, path, backend):
    frame = _market(FLAT, (100, 110, 90, 100))
    commands = [
        _command(frame, 1, "entry", kind=OrderType.LIMIT, price=90),
        _command(frame, 1, "tp", kind=OrderType.LIMIT, price=110, side=OrderSide.SELL,
                 parent_order_id="entry", activation_policy="on_parent_first_fill", reduce_only=True),
    ]
    static = _run(frame, commands, version, backend, path)
    reactive = _run(frame, commands, version, backend, path, route="strategy")
    expected = [] if version == 5 else [("entry", 1, 90, "PATH")]
    if version == 4 and path == "OLHC":
        expected.append(("tp", -1, 110, "PATH"))
    for result in (static, reactive):
        assert _fills(result) == expected
        assert result.equity.tolist() == [1000.0, 1000.0 + 10 * len(expected)]
        assert result.positions["Position_X"].iloc[-1] == sum(row[1] for row in expected)
        assert result.fees.tolist() == [0., 0.]
        assert all(fill.timestamp == frame.index[1] for fill in result.fills)
        assert all(fill.metadata["close_timestamp_ns"] == frame.index[1].value for fill in result.fills)
        assert all(fill.metadata["opening_timestamp_ns"] == frame.index[0].value for fill in result.fills)
        statuses = _commands(result)["lifecycle_order_status"].to_dict()
        assert statuses == ({"entry": "ACTIVE", "tp": "WAITING_PARENT"} if version == 5 else
                            {"entry": "FILLED", "tp": "FILLED" if len(expected) == 2 else "ACTIVE"})
    pd.testing.assert_frame_equal(static.equity.to_frame(), reactive.equity.to_frame())
    pd.testing.assert_frame_equal(static.positions, reactive.positions)
    journal = ["event_name", "order_id", "phase", "segment", "segment_fraction", "lifecycle_order_status"]
    pd.testing.assert_frame_equal(static.metadata["chronology_lifecycle_v1"][journal],
                                  reactive.metadata["chronology_lifecycle_v1"][journal])


@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("version", (4, 5))
def test_close_funding_observes_carried_quantity_before_close_ingress(backend, version):
    frame = _market(FLAT, FLAT, FLAT)
    rates = FundingEventRates(pd.Series([.01], index=frame.index[2:]))
    commands = [_command(frame, 1, "entry", qty=2.), _command(
        frame, 2, "exit", qty=2., side=OrderSide.SELL, reduce_only=True)]
    phase = "OPEN" if version == 4 else "CLOSE"
    for route in ("orders", "strategy"):
        result = _run(frame, commands, version, backend, route=route, funding=rates)
        assert _fills(result) == [("entry", 2, 100, phase), ("exit", -2, 100, phase)]
        expected = 0.0 if version == 4 else 2.0
        assert result.funding.tolist() == [0.0, 0.0, expected]
        assert result.equity.tolist() == [1000.0, 1000.0, 1000.0 - expected]
        events = result.metadata["chronology_lifecycle_v1"]
        filled_exit = events.index[(events.order_id == "exit") & (events.event_name == "fill")][0]
        settlement = events.index[(events.bar == 2) & (events.event_name == "funding_settlement")][0]
        assert (settlement < filled_exit) == (version == 5)
        opened = _run(frame, [_command(frame, 2, "first")], version, backend, route=route, funding=rates)
        assert _fills(opened) == [("first", 1, 100, phase)]
        assert opened.funding.tolist() == [0.0, 0.0, 1.0 if version == 4 else 0.0]
        assert opened.equity.iloc[-1] == (999.0 if version == 4 else 1000.0)


@pytest.mark.parametrize("backend", ("python", "rust"))
def test_stop_limit_activation_is_not_a_fill_when_price_exceeds_the_limit(backend):
    frame = _market(FLAT, (100, 112, 95, 111), (111, 112, 107, 110))
    row = _command(frame, 1, "stop", kind=OrderType.STOP_LIMIT, price=108., trigger_price=110.)
    result = _run(frame, [row], 4, backend, "OLHC")
    assert _fills(result) == [("stop", 1., 108., "PATH")]
    assert result.fills[0].timestamp == frame.index[2]
    journal = result.metadata["chronology_lifecycle_v1"]
    assert journal.query("event_name == 'trigger'")["bar"].tolist() == [1]


@pytest.mark.parametrize("backend", ("python", "rust"))
def test_stop_limit_latches_without_capacity_and_shared_budget_preserves_leaves(backend):
    frame = _market(FLAT, (100, 110, 90, 100), FLAT, FLAT)
    row = _command(frame, 1, "latch", qty=3., kind=OrderType.STOP_LIMIT, price=110., trigger_price=105.)
    result = _run(frame, [row], 4, backend, capacity=(0, 0, 1, 2))
    fills = result.fills
    assert [(f.timestamp, f.qty, f.price) for f in fills] == [
        (frame.index[2], 1., 100.), (frame.index[3], 2., 100.),
    ]
    assert result.positions["Position_X"].tolist() == [0., 0., 1., 3.]
    trigger = result.metadata["chronology_lifecycle_v1"].query("event_name == 'trigger'")
    assert trigger[["bar", "order_id"]].to_records(index=False).tolist() == [(1, "latch")]


@pytest.mark.parametrize("backend", ("python", "rust"))
def test_child_full_activation_waits_for_actual_parent_quantity(backend):
    frame = _market(FLAT, (100, 110, 90, 100), (100, 110, 90, 100))
    commands = [
        _command(frame, 1, "parent", qty=2., kind=OrderType.LIMIT, price=90.),
        _command(frame, 1, "child", side=OrderSide.SELL, qty=2., kind=OrderType.LIMIT,
                 price=110., parent_order_id="parent", activation_policy="on_parent_full_fill",
                 reduce_only=True),
    ]
    prefix = _run(frame.iloc[:2], commands, 4, backend, "OLHC", capacity=(0, 1))
    assert _fills(prefix) == [("parent", 1., 90., "PATH")]
    assert _commands(prefix).loc["child", "lifecycle_order_status"] == "WAITING_PARENT"
    result = _run(frame, commands, 4, backend, "OLHC", capacity=(0, 1, 3))
    assert _fills(result) == [
        ("parent", 1., 90., "PATH"), ("parent", 1., 90., "PATH"), ("child", -2., 110., "PATH"),
    ]
    assert [fill.timestamp for fill in result.fills] == list(frame.index[[1, 2, 2]])
    assert result.positions["Position_X"].tolist() == [0., 1., 0.]
    assert result.equity.tolist() == [1000., 1010., 1040.]
    activated = result.metadata["chronology_lifecycle_v1"].query("event_name == 'activate' and order_id == 'child'")
    assert activated["bar"].tolist() == [2]


@pytest.mark.parametrize("backend", ("python", "rust"))
def test_reduce_only_never_closes_another_owners_lots_or_reverses(backend):
    frame = _market(FLAT, FLAT, FLAT, FLAT)
    commands = [
        _command(frame, 1, "enter", qty=2., strategy_id="alpha"),
        _command(frame, 2, "foreign", qty=5., side=OrderSide.SELL, strategy_id="beta", reduce_only=True),
        _command(frame, 2, "own", qty=5., side=OrderSide.SELL, strategy_id="alpha", reduce_only=True),
        _command(frame, 3, "flat", side=OrderSide.SELL, strategy_id="alpha", reduce_only=True),
    ]
    result = _run(frame, commands, 4, backend, capacity=(0, 10, 10, 10))
    assert _fills(result) == [("enter", 2., 100., "OPEN"), ("own", -2., 100., "OPEN")]
    assert result.positions["Position_X"].tolist() == [0., 2., 0., 0.]
    states = _commands(result)
    assert states.loc["own", ["fill_qty", "cancelled_qty"]].tolist() == [2., 3.]
    assert states.loc[["foreign", "flat"], "fill_qty"].tolist() == [0., 0.]


@pytest.mark.parametrize("backend", ("python", "rust"))
def test_fok_ioc_and_ordinary_oco_use_actual_shared_capacity(backend):
    frame = _market(FLAT, (95, 110, 90, 100))
    commands = [
        _command(frame, 1, "fok", qty=4., tif=TimeInForce.FOK),
        _command(frame, 1, "ioc", qty=2., tif=TimeInForce.IOC),
        _command(frame, 1, "first", qty=2., kind=OrderType.LIMIT, price=100., oco_group_id="ordinary"),
        _command(frame, 1, "sibling", qty=2., kind=OrderType.LIMIT, price=90., oco_group_id="ordinary"),
        _command(frame, 1, "no-touch", kind=OrderType.LIMIT, price=80.),
    ]
    result = _run(frame, commands, 4, backend, capacity=(0, 3))
    assert _fills(result) == [("ioc", 2., 95., "OPEN"), ("first", 1., 95., "OPEN")]
    states = _commands(result)
    assert states.loc["fok", ["fill_qty", "cancelled_qty"]].tolist() == [0., 4.]
    assert states.loc["first", ["fill_qty", "working_qty"]].tolist() == [1., 1.]
    assert states.loc["sibling", "lifecycle_order_status"] == "CANCELED"
    assert states.loc["no-touch", "lifecycle_order_status"] == "ACTIVE"
    assert result.equity.tolist() == [1000., 1015.]
    ioc = _run(frame, [_command(frame, 1, "clip", qty=4., tif=TimeInForce.IOC)], 4, backend,
               capacity=(0, 2))
    assert _fills(ioc) == [("clip", 2., 95., "OPEN")]
    assert _commands(ioc).loc["clip", "cancelled_qty"] == 2.


@pytest.mark.parametrize("backend", ("python", "rust"))
def test_gtd_boundary_and_amend_cancel_use_only_remaining_quantity(backend):
    frame = _market(FLAT, FLAT, FLAT, FLAT)
    entry = _command(frame, 1, "partial", kind=OrderType.LIMIT, price=100., qty=3.)
    amend = OrderCommand(timestamp=frame.index[2], action=OrderAction.AMEND,
                         target_order_id="partial", order_id="amend", qty=1.)
    cancel = OrderCommand(timestamp=frame.index[3], action=OrderAction.CANCEL,
                          target_order_id="partial", order_id="cancel")
    expiry = _command(frame, 1, "expire", kind=OrderType.LIMIT, price=90.,
                      tif=TimeInForce.GTD, expires_at=frame.index[2])
    result = _run(frame, [entry, expiry, amend, cancel], 4, backend, capacity=(0, 1, 0, 2))
    assert _fills(result) == [("partial", 1., 100., "OPEN")]
    states = _commands(result)
    assert states.loc["partial", ["fill_qty", "cancelled_qty"]].tolist() == [1., 1.]
    assert states.loc["expire", "lifecycle_order_status"] == "EXPIRED"
    events = result.metadata["chronology_lifecycle_v1"]
    assert events.query("event_name == 'expire'").iloc[0].bar == 2
    with pytest.raises(ValueError, match="explicit opening or closing boundary"):
        _run(frame, [replace(expiry, expires_at=frame.index[2] - pd.Timedelta(seconds=1))], 4, backend)


@pytest.mark.parametrize("backend", ("python", "rust"))
def test_replace_reports_old_retirement_and_keeps_the_new_partial_leaves(backend):
    frame = _market(FLAT, FLAT, FLAT)
    entry = _command(frame, 1, "old", kind=OrderType.LIMIT, qty=4., price=90.)
    replacement = _command(frame, 2, "new", kind=OrderType.LIMIT, qty=2., price=100.,
                           action=OrderAction.REPLACE, target_order_id="old")
    missing = replace(replacement, order_id="missing", target_order_id="absent")
    result = _run(frame, [entry, missing, replacement], 4, backend, capacity=(0, 1, 1))
    assert _fills(result) == [("new", 1., 100., "OPEN")]
    states = _commands(result)
    assert states.loc["old", ["lifecycle_order_status", "cancelled_qty"]].tolist() == ["CANCELED", 4.]
    assert states.loc["missing", "command_outcome"] == "REJECTED"
    assert states.loc["new", ["fill_qty", "working_qty"]].tolist() == [1., 1.]
    journal = result.metadata["chronology_lifecycle_v1"]
    old_retired = journal.index[(journal.order_id == "old") & (journal.lifecycle_order_status == "CANCELED")][0]
    new_filled = journal.index[(journal.order_id == "new") & (journal.event_name == "fill")][0]
    assert old_retired < new_filled


@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("scope", ("absent", "local", "same_name"))
def test_v4_replace_preserves_strategy_oco_ownership(backend, scope):
    frame = _market(FLAT, FLAT, (90., 95., 89., 94.), (80., 82., 75., 80.))
    alpha = _command(frame, 1, "alpha-old", strategy_id="alpha", kind=OrderType.LIMIT, price=95.)
    beta = _command(frame, 1, "beta-old", strategy_id="beta", kind=OrderType.LIMIT, price=80.,
                    oco_group_id="beta-group")
    commands = (alpha, beta)
    if scope != "absent":
        group = "alpha-group" if scope == "local" else "beta-group"
        commands += (
            _command(frame, 1, "alpha-sibling", strategy_id="alpha", kind=OrderType.LIMIT, price=80.,
                     oco_group_id=group),
            _command(frame, 2, "alpha-new", strategy_id="alpha", kind=OrderType.LIMIT,
                     price=95., qty=2., action=OrderAction.REPLACE, target_order_id="alpha-old",
                     oco_group_id=group),
        )
    result = _run(frame, commands, 4, backend)
    filled_alpha = "alpha-old" if scope == "absent" else "alpha-new"
    alpha_qty = 1. if scope == "absent" else 2.
    assert _fills(result) == [(filled_alpha, alpha_qty, 90., "OPEN"), ("beta-old", 1., 80., "OPEN")]
    assert result.positions["Position_X"].iloc[-1] == alpha_qty + 1.
    assert result.equity.iloc[-1] == 1000. - 10. * alpha_qty
    journal = result.metadata["chronology_lifecycle_v1"]
    assert journal.query("order_id == 'beta-old'").event_name.tolist() == ["place", "fill"]
    if scope != "absent":
        assert journal.query("order_id == 'alpha-sibling'").event_name.tolist() == ["place", "cancel"]


def test_v4_rejected_replace_preserves_working_alias_and_priority():
    frame = _market(FLAT, FLAT, FLAT, (90., 95., 89., 94.), FLAT)
    alpha = _command(frame, 1, "alpha-old", strategy_id="alpha", kind=OrderType.LIMIT, price=95., qty=2.)
    beta = _command(frame, 1, "beta-old", strategy_id="beta", kind=OrderType.LIMIT, price=80.,
                    oco_group_id="beta-group")
    first = _command(frame, 2, "alpha-working", strategy_id="alpha", kind=OrderType.LIMIT, price=95., qty=2.,
                     action=OrderAction.REPLACE, target_order_id="alpha-old")
    later = _command(frame, 2, "alpha-later", strategy_id="alpha", kind=OrderType.LIMIT, price=95.)
    denied = replace(first, timestamp=frame.index[3], order_id="alpha-denied", parent_order_id="beta-old",
                     activation_policy=OrderActivationPolicy.ON_PARENT_FULL_FILL)
    cancel = OrderCommand(timestamp=frame.index[4], target_order_id="alpha-old",
                          order_id="cancel-alias", strategy_id="alpha", action=OrderAction.CANCEL)
    result = _run(frame, (alpha, beta, first, later, denied, cancel), 4, "python", capacity=(0, 1, 1, 1, 1))
    assert _fills(result) == [("alpha-working", 1., 90., "OPEN")]
    states = _commands(result)
    assert states.loc["alpha-denied", "command_outcome"] == "REJECTED"
    assert states.loc["alpha-working", ["lifecycle_order_status", "fill_qty", "cancelled_qty"]].tolist() == [
        "CANCELED", 1., 1.]
    assert states.loc["alpha-later", ["lifecycle_order_status", "working_qty"]].tolist() == ["ACTIVE", 1.]
    assert states.loc["beta-old", ["lifecycle_order_status", "working_qty"]].tolist() == ["ACTIVE", 1.]
    journal = result.metadata["chronology_lifecycle_v1"]
    assert journal.query("order_id == 'alpha-working'").event_name.tolist() == ["replace", "fill", "cancel"]
    assert journal.query("order_id == 'alpha-denied'").reject_code.tolist() == [REJECT_PARENT_OUTCOME_NOT_ELIGIBLE]


@pytest.mark.parametrize("version", (4, 5))
@pytest.mark.parametrize("transition", ("before_money", "after_position", "after_lots", "after_money",
                                       "after_capacity", "after_receipt"))
def test_python_failed_bar_with_staged_fill_cannot_publish_or_retry(monkeypatch, version, transition):
    frame = _market(FLAT, FLAT, FLAT, FLAT)
    prefix = _command(frame, 1, "prefix")
    failing = _command(frame, 2, "failing")
    endpoint = _endpoint(frame, version, "python", route="strategy")
    strategy = _Schedule([prefix, failing], frame.index)
    original = native_event_commit.commit_execution
    error = RuntimeError("injected incomplete transition")
    if transition == "before_money":
        import quantbt.backends.chronological_capacity as capacity_module
        validate = capacity_module.validate_commit

        def fault(owner, state, qty):
            if state.command.order_id == "failing":
                raise error
            return validate(owner, state, qty)

        monkeypatch.setattr(capacity_module, "validate_commit", fault)
    elif transition in {"after_position", "after_lots"}:
        from quantbt.core.strategy_inventory import StrategyInventoryBook
        fill_lot = StrategyInventoryBook.fill

        def fault(book, **kwargs):
            failed_fill = kwargs["order_id"] == "failing"
            if failed_fill and transition == "after_position":
                raise error
            fill_lot(book, **kwargs)
            if failed_fill:
                raise error

        monkeypatch.setattr(StrategyInventoryBook, "fill", fault)
    elif transition in {"after_money", "after_capacity"}:
        import quantbt.backends.chronological_capacity as capacity_module
        method = "commit" if transition == "after_money" else "update_state"
        commit = getattr(capacity_module, method)

        def fault(owner, state, *values):
            if state.command.order_id == "failing":
                raise error
            return commit(owner, state, *values)

        monkeypatch.setattr(capacity_module, method, fault)
    else:
        def fault(owner, bar, state, **kwargs):
            fill = original(owner, bar, state, **kwargs)
            if state.command.order_id == "failing":
                raise error
            return fill

        monkeypatch.setattr(native_event_commit, "commit_execution", fault)

    with pytest.raises(RuntimeError, match="injected incomplete transition") as caught:
        endpoint.simulate(data=frame, symbols=["X"], strategy=strategy)
    assert caught.value is error
    owner = error.quantbt_partial_owner
    assert owner.poisoned and owner.processed_bar == 1
    assert endpoint.result is None
    assert strategy.completed == [0, 1]
    assert owner.pos_path[:2, 0].tolist() == [0., 1.]
    with pytest.raises(ExecutionInvariantError, match="poisoned"):
        owner.process_bar(2)
    with pytest.raises(ExecutionInvariantError, match="poisoned"):
        owner.schedule(2, (failing,))
    # A clean replay from the same caller input completes both fills once.
    monkeypatch.undo()
    fresh = _run(frame, [prefix, failing], version, "python", route="strategy")
    assert fresh.positions["Position_X"].tolist() == [0., 1., 2., 2.]
    assert [fill.order_id for fill in fresh.fills] == ["prefix", "failing"]


@pytest.mark.parametrize("version", (4, 5))
def test_rust_committed_step_with_failed_projection_is_not_published(monkeypatch, version):
    frame = _market(FLAT, FLAT, FLAT, FLAT)
    strategy = _Schedule([_command(frame, 1, "prefix"), _command(frame, 2, "native")], frame.index)
    endpoint = _endpoint(frame, version, "rust", route="strategy")
    consume = RustChronologyProjection.consume
    failure = RuntimeError("injected native projection failure")
    seen = []

    def fault(projection, bar, payload, views, journal):
        if bar == 2:
            seen.append(payload)
            raise failure
        return consume(projection, bar, payload, views, journal)

    monkeypatch.setattr(RustChronologyProjection, "consume", fault)
    with pytest.raises(RuntimeError, match="native projection failure") as caught:
        endpoint.simulate(data=frame, symbols=["X"], strategy=strategy)
    assert caught.value is failure
    owner = failure.quantbt_partial_owner
    assert owner.poisoned and owner.processed_bar == 1
    assert strategy.completed == [0, 1]
    assert endpoint.result is None
    assert len(seen) == 1 and seen[0] is owner._chronology_last_payload[0]
    with pytest.raises(NativeProtocolError, match="poisoned"):
        owner.process_bar(2)


@pytest.mark.parametrize("version", (4, 5))
@pytest.mark.parametrize("backend", ("python", "rust"))
def test_funding_overflow_explicitly_aborts_chronology_before_next_callback(version, backend):
    frame = _market(FLAT, FLAT, FLAT, FLAT)
    rates = FundingEventRates(pd.Series([1e307], index=frame.index[2:3]))
    command = _command(frame, 1, "prefix", qty=2.)
    endpoint = _endpoint(frame, version, backend, route="strategy", funding=rates)
    strategy = _Schedule([command], frame.index)
    with pytest.raises((ValueError, NativeProtocolError), match="funding.*overflow") as caught:
        endpoint.simulate(data=frame, symbols=["X"], strategy=strategy)
    owner = caught.value.quantbt_partial_owner
    assert owner.poisoned and owner.processed_bar == 1
    assert endpoint.result is None
    assert strategy.completed == [0, 1]
    assert owner.funding_path[:2].tolist() == [0., 0.]
    assert owner.pos_path[:2, 0].tolist() == [0., 2.]


@pytest.mark.parametrize("backend", ("python", "rust"))
def test_overflow_in_funding_allocation_does_not_publish_an_account_result(backend):
    frame = _market(FLAT, FLAT, FLAT)
    rates = FundingEventRates(pd.Series([-2.8e305], index=frame.index[2:]))
    strategy = _Schedule([
        _command(frame, 1, "one", qty=4., strategy_id="alpha"),
        _command(frame, 1, "two", qty=1., strategy_id="beta"),
    ], frame.index)
    endpoint = _endpoint(frame, 4, backend, route="strategy", funding=rates)
    with pytest.raises((ValueError, NativeProtocolError), match="owned funding arithmetic overflow") as caught:
        endpoint.simulate(data=frame, symbols=["X"], strategy=strategy)
    owner = caught.value.quantbt_partial_owner
    assert owner.poisoned and owner.processed_bar == 1
    assert owner.pos_path[:2, 0].tolist() == [0., 5.]
    assert owner.funding_path[:2].tolist() == [0., 0.]
    assert endpoint.result is None
    assert strategy.completed == [0, 1]
