"""Public legacy-bar acceptance checks, not new-profile lifecycle parity.

Python is the default. After installing the candidate wheel, the build/test owner
can set Q12108_LEGACY_BACKENDS=python,rust to parameterize these same public routes.
Explicit Rust must resolve to Rust; unavailable/old wheels are not skipped here.

A Python IOC target of 10 may fill 3 and terminalize as FILLED. Its static working
quantity remains 10, not a live remainder of 7; reactive reports have no equivalent
remainder field. Preserve that frozen contract, not an invented partial-fill
engine. Rust may expose different IOC terminal details. These tests qualify
actual quantities, economics and child activation, not identical legacy/new
profile statuses, reservations, amendments or asynchronous feedback clocks.
"""

from __future__ import annotations

import os
from types import SimpleNamespace

import pandas as pd
import pytest

from quantbt import (
    OrderActivationPolicy,
    OrderCommand,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from quantbt.backends.native_event import NativeEventBackend
from quantbt.core.event import (
    ORDER_EVENT_ACTIVATE,
    ORDER_EVENT_CANCEL,
    ORDER_EVENT_FILL,
    ORDER_EVENT_PLACE,
    ORDER_STATUS_CANCELED,
    ORDER_STATUS_FILLED,
    ORDER_STATUS_PENDING,
)
from quantbt.core.event_contracts import EVENT_LIFECYCLE_V3_NEXT_OPEN
from quantbt.core.reactive import NativeOrderEvent


@pytest.fixture(params=os.environ.get("Q12108_LEGACY_BACKENDS", "python").split(","))
def backend(request):
    selected = request.param.strip()
    if selected not in {"python", "rust"}:
        raise ValueError("Q12108_LEGACY_BACKENDS must contain only python and/or rust")
    return selected


@pytest.fixture(params=["orders", "strategy"])
def input_mode(request):
    return request.param


def _entry(timestamp, side):
    return OrderCommand(
        timestamp=timestamp, symbol="BTC", side=side,
        order_type=OrderType.MARKET, qty=3.0, order_id="entry",
    )


def _parent_and_children(timestamp, side, demand, tif):
    parent = OrderCommand(
        timestamp=timestamp, symbol="BTC",
        side=OrderSide.SELL if side is OrderSide.BUY else OrderSide.BUY,
        order_type=OrderType.MARKET, qty=demand, tif=tif,
        reduce_only=True, order_id="parent",
    )
    # Passive children isolate activation from any subsequent execution.
    return (parent,) + tuple(
        OrderCommand(
            timestamp=timestamp, symbol="BTC", side=side,
            order_type=OrderType.LIMIT, qty=1.0,
            price=50.0 if side is OrderSide.BUY else 150.0,
            tif=TimeInForce.GTC, order_id=order_id,
            parent_order_id="parent", activation_policy=policy,
        )
        for order_id, policy in (
            ("first", OrderActivationPolicy.ON_PARENT_FIRST_FILL),
            ("full", OrderActivationPolicy.ON_PARENT_FULL_FILL),
        )
    )


class _AcceptanceStrategy:
    def __init__(self, side, demand, tif):
        self.side, self.demand, self.tif = side, demand, tif
        self.observed = {}

    def initialize(self, context):
        return (_entry(context.timestamp, self.side),)

    def on_bar_close(self, context):
        fills = tuple((fill.order_id, fill.qty) for fill in context.fills_this_bar)
        events = tuple((event.order_id, event.event_name) for event in context.order_events_this_bar)
        self.observed[context.bar_index] = (context.positions["BTC"], fills, events)
        if any(order_id == "entry" for order_id, _ in fills):
            return _parent_and_children(context.timestamp, self.side, self.demand, self.tif)
        return ()


def _order_events(result, input_mode, backend):
    if input_mode == "orders" and backend == "rust":
        # Static Rust retains numeric native events, not the Python event schema.
        events = result.metadata["order_report"]
        names = {
            ORDER_EVENT_PLACE: "place",
            ORDER_EVENT_CANCEL: "cancel",
            ORDER_EVENT_FILL: "fill",
            ORDER_EVENT_ACTIVATE: "activate",
        }
        assert events["event_kind"].isin(names).all()
        return events.rename(columns={"event_status": "status"}).assign(
            event_name=events["event_kind"].map(names)
        )
    return result.metadata["order_events"]


def _run(input_mode, backend, side, demand, tif):
    index = pd.date_range("2026-01-01", periods=5, freq="1h", tz="UTC")
    frame = pd.DataFrame(
        {"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0, "volume": 1000.0},
        index=index,
    )
    endpoint = QuantBTEndpoint.event_driven(
        input_mode=input_mode, profile="audit", backend=backend,
        execution_contract=EVENT_LIFECYCLE_V3_NEXT_OPEN,
        initial_capital=10_000.0, leverage=10.0,
        fee_rate=0.01, slippage_bps=0.0, use_funding=False,
        audit_mode="native_trace",
    )
    strategy = None
    if input_mode == "orders":
        # Explicit v3 timestamps name execution bars, not decision closes.
        tape = (_entry(index[1], side),) + _parent_and_children(index[2], side, demand, tif)
        result = endpoint.simulate(data=frame, order_commands=tape, symbols=["BTC"])
    else:
        strategy = _AcceptanceStrategy(side, demand, tif)
        result = endpoint.simulate(data=frame, strategy=strategy, symbols=["BTC"])
        tape = result.metadata["emitted_command_tape"]
        assert strategy.observed[0][:2] == (0.0, ())
        assert strategy.observed[1][:2] == (3.0 * side.sign, (("entry", 3.0),))

    assert result.metadata["native_event_backend_requested"] == backend
    assert result.metadata["native_event_backend_resolved"] == backend
    assert result.metadata["execution_contract_id"] == EVENT_LIFECYCLE_V3_NEXT_OPEN
    assert next(command for command in tape if command.order_id == "parent").qty == demand
    events = _order_events(result, input_mode, backend)
    accepted = events[(events["order_id"] == "parent") & (events["event_name"] == "place")]
    assert accepted["status"].tolist() == [ORDER_STATUS_PENDING]
    assert accepted["timestamp"].tolist() == [index[2]]
    assert not result.liquidated
    return result, strategy


def _assert_economics(result, side, *, filled):
    assert [fill.order_id for fill in result.fills] == (["entry", "parent"] if filled else ["entry"])
    assert [fill.qty for fill in result.fills] == ([3.0, 3.0] if filled else [3.0])
    assert [fill.price for fill in result.fills] == ([100.0, 100.0] if filled else [100.0])
    assert [fill.fee for fill in result.fills] == ([3.0, 3.0] if filled else [3.0])
    assert [fill.timestamp for fill in result.fills] == list(result.equity.index[1:3 if filled else 2])
    assert result.positions["Position_BTC"].tolist() == (
        [0.0, 3.0 * side.sign] + [0.0 if filled else 3.0 * side.sign] * 3
    )
    assert result.fees.tolist() == [0.0, 3.0, 3.0 if filled else 0.0, 0.0, 0.0]
    assert result.equity.tolist() == [10_000.0, 9997.0] + [9994.0 if filled else 9997.0] * 3
    assert result.margin["initial_margin"].tolist() == [0.0, 30.0] + [0.0 if filled else 30.0] * 3


@pytest.mark.parametrize("side", [OrderSide.BUY, OrderSide.SELL], ids=["long", "short"])
@pytest.mark.parametrize("demand", [10.0, 3.0], ids=["insufficient", "exact"])
def test_reduce_only_fok_preserves_original_demand(input_mode, backend, side, demand):
    result, strategy = _run(input_mode, backend, side, demand, TimeInForce.FOK)
    filled = demand == 3.0
    _assert_economics(result, side, filled=filled)
    report = result.metadata["command_report"].set_index("order_id")
    assert int(report.loc["parent", "status"]) == (ORDER_STATUS_FILLED if filled else ORDER_STATUS_CANCELED)
    assert report.loc["parent", "fill_qty"] == (3.0 if filled else 0.0)
    assert not bool(report.loc["parent", "active"])
    events = _order_events(result, input_mode, backend)
    parent_events = events.loc[events["order_id"] == "parent"]
    assert parent_events["event_name"].tolist() == (
        ["place", "fill"] if filled else ["place", "cancel"]
    )
    assert parent_events["status"].tolist() == [
        ORDER_STATUS_PENDING, ORDER_STATUS_FILLED if filled else ORDER_STATUS_CANCELED,
    ]
    assert parent_events["timestamp"].tolist() == [result.equity.index[2]] * 2
    assert set(events.loc[events["event_name"] == "activate", "order_id"]) == (
        {"first", "full"} if filled else set()
    )
    if strategy is not None:
        position, fills, feedback = strategy.observed[2]
        assert position == (0.0 if filled else 3.0 * side.sign)
        assert fills == ((("parent", 3.0),) if filled else ())
        assert ("parent", "fill" if filled else "cancel") in feedback


@pytest.mark.parametrize("side", [OrderSide.BUY, OrderSide.SELL], ids=["long", "short"])
@pytest.mark.parametrize("demand", [10.0, 3.0], ids=["clipped", "exact"])
def test_child_full_fill_requires_original_demand(input_mode, backend, side, demand):
    result, strategy = _run(input_mode, backend, side, demand, TimeInForce.IOC)
    _assert_economics(result, side, filled=True)
    events = _order_events(result, input_mode, backend)
    activations = events[events["event_name"] == "activate"]
    expected = {"first"} if demand == 10.0 else {"first", "full"}
    assert set(activations["order_id"]) == expected
    assert activations["timestamp"].tolist() == [result.equity.index[2]] * len(expected)
    report = result.metadata["command_report"].set_index("order_id")
    assert report.loc["parent", "fill_qty"] == 3.0
    if backend == "python":
        assert int(report.loc["parent", "status"]) == ORDER_STATUS_FILLED
        assert not bool(report.loc["parent", "active"])
        if input_mode == "orders":
            assert report.loc["parent", "working_qty"] == demand
            assert bool(report.loc["full", "waiting_parent"]) == (demand == 10.0)
    if strategy is not None:
        position, fills, feedback = strategy.observed[2]
        assert (position, fills) == (0.0, (("parent", 3.0),))
        assert {order_id for order_id, event in feedback if event == "activate"} == expected


@pytest.mark.parametrize(
    "event_name,status,order_id,target_order_id",
    [
        ("cancel", ORDER_STATUS_CANCELED, "parent", None),
        ("cancel", ORDER_STATUS_CANCELED, "parent", "parent"),
        ("cancel", ORDER_STATUS_CANCELED, "other", "parent"),
        ("cancel", ORDER_STATUS_FILLED, None, "parent"),
        ("expire", ORDER_STATUS_CANCELED, "parent", None),
        ("expire", ORDER_STATUS_CANCELED, "parent", "parent"),
    ],
    ids=["native-autonomous", "python-autonomous", "oco-target", "cancel-ack", "native-expiry", "python-expiry"],
)
def test_cold_report_cancellation_without_fill(event_name, status, order_id, target_order_id):
    timestamp = pd.Timestamp("2026-01-01", tz="UTC")
    commands = tuple(
        OrderCommand(
            timestamp=timestamp, symbol="BTC", side=OrderSide.BUY,
            order_type=OrderType.LIMIT, qty=10.0, price=50.0, order_id=value,
        )
        for value in ("parent", "other")
    )
    session = SimpleNamespace(
        idx=pd.DatetimeIndex([timestamp]), fills=(),
        events=(NativeOrderEvent(
            timestamp=timestamp, bar=0, event_name=event_name, status=status,
            order_id=order_id, target_order_id=target_order_id,
        ),),
        _active_snapshot_cache=(),
    )
    report, events, active = NativeEventBackend._native_reactive_reports(
        session=session, commands=commands, include_events=True,
    )
    report = report.set_index("order_id")
    assert report["status"].to_dict() == {"parent": ORDER_STATUS_CANCELED, "other": ORDER_STATUS_PENDING}
    assert report["fill_qty"].tolist() == [0.0, 0.0]
    assert report["fill_fee"].tolist() == [0.0, 0.0]
    assert not report["active"].any()
    assert active.empty
    assert events["event_name"].tolist() == [event_name]
    assert events["status"].tolist() == [status]
    assert events["order_id"].tolist() == [order_id]
    assert events["target_order_id"].tolist() == [target_order_id]
