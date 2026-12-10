"""Observed input, funding authority and FOK replacement on public V4/V5 routes."""

from dataclasses import replace
from hashlib import sha256
import pickle

import numpy as np
import pandas as pd
import pytest

from quantbt import BacktestEngineV2, ChronologicalOHLCV1, CloseIngressOHLCV1, QuantBTEndpoint
from quantbt.backends._native_event_rust import RustReactiveSessionAdapter
from quantbt.core.bar_input_stream import BarInputPolicyV1
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.constraints import QuantityConstraints
from quantbt.core.event import (
    REJECT_FOK_INSUFFICIENT_QUANTITY, REJECT_INSUFFICIENT_MARGIN,
    REJECT_MIN_NOTIONAL_AT_FILL, REJECT_UNKNOWN_ORDER,
)
from quantbt.core.funding_clock import FundingEventRates
from quantbt.core.orders import OrderAction, OrderActivationPolicy, OrderCommand
from quantbt.core.preprocessor import PreparedMarketArrays
from quantbt.core.schema import OrderSide, OrderType, TimeInForce
from quantbt.metrics.reporting.completed_outcomes import completed_outcome_metrics
from quantbt.preparation.models import PreparedMarket


IDX = pd.date_range("2025-01-01T06:00:00Z", periods=5, freq="h").as_unit("ns")
OPENINGS = tuple(map(int, (IDX - pd.Timedelta(hours=1)).asi8))
SYMBOL = "E"


def frame(values):
    return pd.DataFrame({kind: values for kind in ("open", "high", "low", "close")}, index=IDX).assign(volume=100.)


def place(bar, name, side=OrderSide.BUY, qty=1., **kwargs):
    return OrderCommand(IDX[bar], symbol=kwargs.pop("symbol", SYMBOL), order_id=name, side=side, qty=qty,
                        order_type=kwargs.pop("order_type", OrderType.MARKET), **kwargs)


@pytest.fixture(params=["python", "rust"])
def runtime(request):
    return request.param


@pytest.fixture(params=[ChronologicalOHLCV1, CloseIngressOHLCV1], ids=["V4", "V5"])
def clock(request):
    return request.param


def endpoint(runtime, clock, *, mode="orders", capacity=None, multiplier=1., **kwargs):
    profile = clock(OPENINGS, "OLHC", fill_capacity=capacity)
    return QuantBTEndpoint.event_driven_chronological(
        chronology=profile, input_mode=mode, backend=runtime, profile="audit",
        initial_capital=10_000., leverage=5., qty_step=1., fee_rate=.001, contract_size=multiplier, **kwargs,
    )


def test_different_row_orders_keep_prices_bound_to_each_symbol(runtime, clock):
    data = {SYMBOL: frame([100., 90., 120., 115., 110.]),
            "F": frame([210., 230., 220., 225., 240.])}
    market = endpoint(runtime, clock, use_funding=False)
    tape = (place(1, "e"), place(1, "f", symbol="F"))
    expected = market.simulate(data=data, order_commands=tape)
    permuted = {SYMBOL: data[SYMBOL].iloc[[0, 2, 1, 3, 4]],
                "F": data["F"].iloc[[1, 0, 2, 4, 3]]}
    result = market.simulate(data=permuted, order_commands=tape)
    assert [(f.symbol, f.price) for f in result.fills] == [(SYMBOL, 90.), ("F", 230.)]
    pd.testing.assert_series_equal(result.equity, expected.equity, check_freq=False)
    pd.testing.assert_frame_equal(result.closes, expected.closes, check_freq=False)


@pytest.mark.parametrize("column", ["open", "high", "low"])
@pytest.mark.parametrize("route", ["orders", "strategy", "prepared-strategy", "engine"])
def test_chronology_refuses_missing_observed_prices_before_execution(runtime, clock, column, route):
    data = frame([100., 100., 110., 90., 90.]).drop(columns=column)
    tape = (place(1, "open"),)
    with pytest.raises(ValueError, match=r"missing required OHLC columns"):
        if route == "strategy":
            class NeverCalled:
                def on_bar_close(self, context):
                    pytest.fail("invalid observed prices reached the callback")
            endpoint(runtime, clock, mode=route, use_funding=False).simulate(data=data, strategy=NeverCalled())
        elif route == "prepared-strategy":
            endpoint(runtime, clock, mode="strategy", use_funding=True).prepare_native_event_strategy(
                data=data, symbols=[SYMBOL],
            )
        elif route == "engine":
            BacktestEngineV2(data=data, symbols=[SYMBOL], backend="native_event", native_backend=runtime,
                            execution_contract=clock(OPENINGS, "OLHC"), order_commands=tape,
                            event_engine_version="v2", use_funding=False)
        else:
            endpoint(runtime, clock, use_funding=False).simulate(data=data, symbols=[SYMBOL], order_commands=tape)


def test_prepared_strategy_keeps_observed_price_clock_and_default_funding(runtime, clock):
    data = frame([100., 90., 120., 115., 110.])

    class Strategy:
        def on_bar_close(self, context):
            return (place(1, "entry"),) if context.bar_index == 0 else ()

    market = endpoint(runtime, clock, mode="strategy", use_funding=True)
    raw = market.simulate(data=data, symbols=[SYMBOL], strategy=Strategy())
    prepared = market.prepare_native_event_strategy(
        data={SYMBOL: data.iloc[[0, 2, 1, 4, 3]]},
    ).run(Strategy())
    assert [(fill.timestamp, fill.price) for fill in raw.fills] == [(IDX[1], 90.)]
    assert [(fill.timestamp, fill.price) for fill in prepared.fills] == [(IDX[1], 90.)]
    pd.testing.assert_series_equal(raw.equity, prepared.equity, check_freq=False)
    assert prepared.funding.sum() == 0.


def test_conflicting_duplicates_and_conflicting_explicit_axis_are_rejected(runtime, clock):
    data = frame([100., 90., 120., 115., 110.])
    conflicting = data.iloc[[1]].assign(open=125., high=125., low=125., close=125.)
    duplicate = pd.concat([data, conflicting])
    market = endpoint(runtime, clock, use_funding=False)
    tape = (place(1, "open"),)
    with pytest.raises(ValueError, match="unique timestamps"):
        market.simulate(data=duplicate, symbols=[SYMBOL], order_commands=tape)
    with pytest.raises(ValueError, match="exact OHLCV calendar"):
        market.simulate(data=data, datetime_index=IDX + pd.Timedelta(hours=1), symbols=[SYMBOL], order_commands=tape)

    # A positional frame can be explicitly bound to the supplied clock.
    result = market.simulate(data=data.reset_index(drop=True), datetime_index=IDX, symbols=[SYMBOL], order_commands=tape)
    assert [(f.timestamp, f.price) for f in result.fills] == [(IDX[1], 90.)]


def reversal():
    return (
        place(1, "open", qty=2.),
        place(2, "reverse", OrderSide.SELL, qty=3.),
        place(3, "close"),
    )


def prepared_result(market, data, tape, *, symbols=(SYMBOL,), multiplier=1.):
    registry = QuantBTEndpoint.prepare_instruments(
        symbols=symbols, contract_size=multiplier, leverage=5., qty_step=1., fee_rate=.001,
    )
    with QuantBTEndpoint.prepare_market(data, symbols=symbols) as prepared:
        return market.simulate(prepared_market=prepared, prepared_instruments=registry, order_commands=tape)


@pytest.mark.parametrize("embedded", [None, .01])
def test_prepared_funding_uses_request_at_the_same_clock(runtime, clock, embedded):
    market = endpoint(runtime, clock, multiplier=10., use_funding=True,
                      funding_rate=FundingEventRates(pd.Series(.01, index=IDX[2:3])))
    data = frame([100., 100., 110., 90., 90.])
    raw = market.simulate(data=data, order_commands=reversal(), symbols=[SYMBOL])
    if embedded is not None:
        data["funding_rate"] = embedded
        data["funding_event_mask"] = data.index == IDX[2]
    prepared = prepared_result(market, data, reversal(), multiplier=10.)
    expected = -11. if clock is ChronologicalOHLCV1 else 22.
    assert float(prepared.funding.sum()) == expected
    pd.testing.assert_series_equal(raw.funding, prepared.funding, check_freq=False)
    pd.testing.assert_series_equal(raw.equity, prepared.equity, check_freq=False)
    assert float(prepared.fees.sum()) == pytest.approx(6.2)
    for result in (raw, prepared, pickle.loads(pickle.dumps(prepared))):
        group = completed_outcome_metrics(result)
        assert group["status"] == "available"
        policy = group["provenance"]["executed_account_reconciliation"]["clock_policy"]
        if runtime == "rust":
            assert policy == ("chronological_v4_modeled_bar_label" if clock is ChronologicalOHLCV1
                              else "chronological_v5_modeled_bar_label")


@pytest.mark.parametrize("conflict", [0., .01])
def test_prepared_funding_rejects_two_disagreeing_sources(runtime, clock, conflict):
    data = frame([100., 100., 110., 90., 90.]).assign(funding_rate=.015, funding_event_mask=IDX == IDX[2])
    market = endpoint(runtime, clock, use_funding=True, funding_rate=conflict)
    with pytest.raises(ValueError, match="conflicts with prepared funding"):
        prepared_result(market, data, reversal())
    with pytest.raises(ValueError, match="conflicts with frame funding"):
        market.simulate(data=data, order_commands=reversal(), symbols=[SYMBOL])

    # The data owns the rates when the endpoint omits funding_rate.
    embedded = prepared_result(endpoint(runtime, clock, use_funding=True), data, reversal())
    assert float(embedded.funding.sum()) == pytest.approx(-1.65 if clock is ChronologicalOHLCV1 else 3.3)
    raw = endpoint(runtime, clock, use_funding=True).simulate(data=data, order_commands=reversal(), symbols=[SYMBOL])
    pd.testing.assert_series_equal(raw.funding, embedded.funding, check_freq=False)
    pd.testing.assert_series_equal(raw.equity, embedded.equity, check_freq=False)
    assert completed_outcome_metrics(raw)["status"] == "available"
    disabled = prepared_result(endpoint(runtime, clock, use_funding=False, funding_rate=conflict), data, reversal())
    assert float(disabled.funding.sum()) == 0.
    raw_disabled = endpoint(runtime, clock, use_funding=False, funding_rate=conflict).simulate(
        data=data, order_commands=reversal(), symbols=[SYMBOL],
    )
    pd.testing.assert_series_equal(raw_disabled.funding, disabled.funding, check_freq=False)


def test_funding_frame_clock_is_preserved_on_strategy_routes(runtime, clock):
    data = frame([100., 100., 110., 90., 90.]).assign(funding_rate=.01, funding_event_mask=IDX == IDX[2])

    class Strategy:
        def on_bar_close(self, context):
            return (place(1, "entry"),) if context.bar_index == 0 else ()

    market = endpoint(runtime, clock, mode="strategy", use_funding=True)
    raw = market.simulate(data=data, symbols=[SYMBOL], strategy=Strategy())
    prepared = market.prepare_native_event_strategy(data={SYMBOL: data}).run(Strategy())
    assert float(raw.funding.sum()) == pytest.approx(1.1)
    pd.testing.assert_series_equal(raw.funding, prepared.funding, check_freq=False)
    pd.testing.assert_series_equal(raw.equity, prepared.equity, check_freq=False)


@pytest.mark.parametrize("flags", [
    ["False", "False", "True", "False", "False"],
    [0., 0., 1., float("nan"), 0.],
    [0, 0, 2, 0, 0],
])
def test_prepared_funding_rejects_malformed_masks(flags):
    data = frame([100.] * len(IDX)).assign(funding_rate=.01, funding_event_mask=flags)
    with pytest.raises(ValueError, match="funding event mask requires booleans"):
        QuantBTEndpoint.prepare_market(data, symbols=[SYMBOL])


def test_funding_requires_rate_and_clock_together(runtime, clock):
    data = frame([100.] * len(IDX))
    with pytest.raises(ValueError, match="events.*require explicit funding rates"):
        QuantBTEndpoint.prepare_market(data.assign(funding_event_mask=IDX == IDX[2]), symbols=[SYMBOL])
    with pytest.raises(ValueError, match="rates require an explicit event mask"):
        prepared_result(endpoint(runtime, clock, use_funding=True), data.assign(funding_rate=.01), reversal())


@pytest.mark.parametrize("cause", ["position", "capacity", "valid", "ioc"])
def test_replace_checks_immediate_fok_before_retiring_protection(runtime, clock, cause):
    data = frame([100., 100., 100., 100., 90.])
    data.loc[IDX[3], "high"] = 130.
    held = 2. if cause == "capacity" else 1.
    qty = 1. if cause == "valid" else 2.
    at_replace = 1. if cause == "capacity" else 2.
    capacity = CandleFillCapacityV1(((0.,), (2.,), (at_replace,), (2.,), (2.,)))
    working = place(1, "tp", OrderSide.SELL, held, order_type=OrderType.LIMIT, price=130., reduce_only=True)
    replacement = replace(working, timestamp=IDX[2], action=OrderAction.REPLACE,
                          order_id="new", target_order_id="tp", order_type=OrderType.MARKET, price=None,
                          qty=qty, tif=TimeInForce.IOC if cause == "ioc" else TimeInForce.FOK)
    market = endpoint(runtime, clock, capacity=capacity, use_funding=False)
    result = market.simulate(data=data, symbols=[SYMBOL], order_commands=(place(1, "entry", qty=held), working, replacement))
    events = result.metadata["chronology_lifecycle_v1"]
    if cause in {"position", "capacity"}:
        assert [(f.order_id, f.qty, f.price) for f in result.fills] == [("entry", held, 100.), ("tp", held, 130.)]
        refusals = events.loc[(events["event_name"] == "reject") & (events["order_id"] == "new")]
        assert refusals["reject_code"].tolist() == [REJECT_FOK_INSUFFICIENT_QUANTITY]
        assert refusals["target_order_id"].tolist() == ["tp"]
        assert refusals["lifecycle_order_status"].tolist() == ["REJECTED"]
        assert refusals["reject_reason"].tolist() == ["FOK_INSUFFICIENT_ELIGIBLE_QUANTITY"]
        command = result.metadata["command_report"].set_index("order_id").loc["new"]
        assert (command["command_outcome"], command["reject_code"]) == ("REJECTED", REJECT_FOK_INSUFFICIENT_QUANTITY)
        assert not ((events["event_name"] == "replace") & (events["order_id"] == "tp")).any()
        assert float(result.equity.iloc[-1]) == pytest.approx(10_000. + held * 29.77)
    else:
        assert [(f.order_id, f.qty) for f in result.fills] == [("entry", 1.), ("new", 1.)]
    assert result.positions.iloc[-1, 0] == 0.


@pytest.mark.parametrize("remaining", [0., 1.])
def test_fok_replace_has_its_own_priority_and_leaves_the_working_alias_on_failure(runtime, clock, remaining):
    data = frame([100., 100., 100., 100., 90.])
    data.loc[IDX[3], "high"] = 130.
    working = place(1, "tp", OrderSide.SELL, 2., order_type=OrderType.LIMIT, price=130., reduce_only=True)
    earlier = place(2, "priority", OrderSide.SELL, tif=TimeInForce.IOC, reduce_only=True)
    request = place(2, "replace", OrderSide.SELL, tif=TimeInForce.FOK, reduce_only=True,
                    action=OrderAction.REPLACE, target_order_id="tp")
    later = place(2, "later", tif=TimeInForce.IOC)
    capacity = CandleFillCapacityV1(((0.,), (2.,), (1. + remaining,), (2.,), (2.,)))
    result = endpoint(runtime, clock, capacity=capacity, use_funding=False).simulate(
        data=data, symbols=[SYMBOL], order_commands=(place(1, "entry", qty=2.), working, earlier, request, later),
    )
    assert [(f.order_id, f.qty) for f in result.fills] == [
        ("entry", 2.), ("priority", 1.), ("replace" if remaining else "tp", 1.),
    ]
    assert result.equity.iloc[-1] == pytest.approx(9_999.6 if remaining else 10_029.57)
    outcome = result.metadata["command_report"].set_index("order_id").loc["replace"]
    assert outcome["reject_code"] == (0 if remaining else REJECT_FOK_INSUFFICIENT_QUANTITY)
    assert result.positions.iloc[-1, 0] == 0.


@pytest.mark.parametrize(("cause", "code"), [
    ("notional", REJECT_MIN_NOTIONAL_AT_FILL), ("margin", REJECT_INSUFFICIENT_MARGIN),
    ("price", REJECT_FOK_INSUFFICIENT_QUANTITY), ("target_filled", REJECT_UNKNOWN_ORDER),
])
def test_fok_replace_keeps_old_protection_through_fill_admission(runtime, clock, cause, code):
    data = frame([100., 120., 100., 100., 90.])
    data.loc[IDX[3], "high"] = 130.
    if cause == "target_filled":
        data.loc[IDX[2], ["open", "high", "close"]] = 130.
    working = place(1, "tp", OrderSide.SELL, order_type=OrderType.LIMIT, price=130., reduce_only=True)
    replacement = place(
        2, "replace", OrderSide.SELL, qty=1000. if cause == "margin" else 1.,
        order_type=OrderType.LIMIT if cause == "price" else OrderType.MARKET,
        price=140. if cause == "price" else None,
        action=OrderAction.REPLACE, target_order_id="tp", tif=TimeInForce.FOK,
    )
    market = endpoint(runtime, clock, use_funding=False, min_notional=110. if cause == "notional" else 0.)
    result = market.simulate(data=data, symbols=[SYMBOL], order_commands=(place(1, "entry"), working, replacement))
    assert [(f.order_id, f.price) for f in result.fills] == [("entry", 120.), ("tp", 130.)]
    assert result.equity.iloc[-1] == pytest.approx(10_009.75)
    journal = result.metadata["chronology_lifecycle_v1"]
    reject, = journal.query("event_name == 'reject' and order_id == 'replace'")["reject_code"]
    assert reject == code
    assert not (journal.event_name == "replace").any()


def test_waiting_replacement_checks_position_after_real_parent_fill(runtime, clock):
    data = frame([100.] * len(IDX))
    data.loc[IDX[3], "low"] = 89.
    working = place(1, "old", order_type=OrderType.LIMIT, price=80.)
    parent = place(1, "parent", order_type=OrderType.LIMIT, price=90.)
    replacement = place(
        2, "new", OrderSide.SELL, action=OrderAction.REPLACE, target_order_id="old",
        tif=TimeInForce.FOK, reduce_only=True, parent_order_id="parent",
        activation_policy=OrderActivationPolicy.ON_PARENT_FIRST_FILL,
    )
    result = endpoint(runtime, clock, use_funding=False).simulate(
        data=data, symbols=[SYMBOL], order_commands=(working, parent, replacement),
    )
    assert [(f.order_id, f.qty, f.price) for f in result.fills] == [("parent", 1., 90.), ("new", 1., 90.)]
    assert all(f.timestamp == IDX[3] for f in result.fills)
    assert result.positions.iloc[-1, 0] == 0.


@pytest.mark.parametrize("cause", ["position", "margin"])
def test_native_checkpoint_retains_protection_after_failed_fok_replacement(clock, cause):
    data = frame([100., 100., 100., 100., 90.])
    data.loc[IDX[3], "high"] = 130.

    def source(stop):
        prices = [data[[name]].to_numpy()[:stop] for name in ("open", "high", "low", "close", "volume")]
        market = PreparedMarket(IDX.asi8[:stop], (SYMBOL,), *prices, np.zeros((stop, 1)),
                                np.zeros(stop, dtype=bool), "fok-replacement-checkpoint")
        return market, clock(OPENINGS[:stop], "OHLC")

    market, profile = source(3)
    arrays = PreparedMarketArrays(IDX[:3], market.symbols, market.closes, market.highs, market.lows,
                                  market.funding_rates, market.funding_event_mask, market.fingerprint)
    args = dict(idx=IDX[:3], symbols=market.symbols, market_arrays=arrays, opens_arr=market.opens,
                volumes_arr=market.volumes, constraints=QuantityConstraints(market.symbols, np.ones(1),
                                                                           np.zeros(1), np.zeros(1)),
                contract_sizes=np.ones(1), leverages=np.ones(1), fee_rates=np.array([.001]),
                initial_capital=1000., maintenance_ratio=0., slippage=0., use_funding=False,
                chronology=profile, retain_terminal_orders=True, bar_input_policy=BarInputPolicyV1(16, 32))
    entry, tp = place(1, "entry"), place(1, "tp", OrderSide.SELL, order_type=OrderType.LIMIT,
                                         price=130., reduce_only=True)
    replacement = place(2, "new", OrderSide.SELL, qty=2. if cause == "position" else 1000.,
                        action=OrderAction.REPLACE, target_order_id="tp",
                        tif=TimeInForce.FOK, reduce_only=cause == "position")
    root = RustReactiveSessionAdapter(**args)
    try:
        root.process_bar(0)
        root.schedule(1, (entry, tp))
        root.process_bar(1)
        root.schedule(2, (replacement,))
        root.process_bar(2)
        caller_schema = "test.fok-replacement.v1"
        packet = root.checkpoint_bar_inputs(caller_schema=caller_schema, caller_state=b"rejected")
        cold, state = RustReactiveSessionAdapter.restore_bar_inputs_checkpoint(
            packet, expected_sha256=sha256(packet).digest(), caller_schema=caller_schema, **args,
        )
        try:
            assert state == b"rejected"
            full, extended = source(len(IDX))
            for owner in (root, cold):
                owner.append_bar_inputs(full, extended, expected_generation=0)
                owner.process_bar(len(IDX) - 1)
                owner.finalize_bar_inputs()
                reject, = [row for row in owner.events if row.event_name == "reject"]
                assert (reject.order_id, reject.target_order_id, reject.metadata["reject_code"]) == (
                    "new", "tp", REJECT_FOK_INSUFFICIENT_QUANTITY if cause == "position" else REJECT_INSUFFICIENT_MARGIN,
                )
                assert [(row.order_id, row.price) for row in owner.fills] == [("entry", 100.), ("tp", 130.)]
                assert owner.pos_path[:, 0].tolist() == [0., 1., 1., 0., 0.]
                assert owner.equity_path[-1] == pytest.approx(1029.77)
        finally:
            cold.close()
    finally:
        root.close()


def test_prepared_orders_reject_conflicting_caller_calendar(runtime, clock):
    market = endpoint(runtime, clock, use_funding=False)
    data = frame([100., 90., 120., 115., 110.])
    registry = market.prepare_instruments(symbols=[SYMBOL], contract_size=1., leverage=5., qty_step=1., fee_rate=.001)
    with market.prepare_market(data, symbols=[SYMBOL]) as prepared:
        args = dict(prepared_market=prepared, prepared_instruments=registry, order_commands=(place(1, "entry"),))
        changed = pd.DatetimeIndex([IDX[0], IDX[1] + pd.Timedelta("1ns"), *IDX[2:]])
        with pytest.raises(ValueError, match="datetime_index must match the prepared market calendar"):
            market.simulate(datetime_index=changed, **args)
        assert market.engine is None and market.result is None
        result = market.simulate(datetime_index=IDX.as_unit("ms").tz_convert("Asia/Ho_Chi_Minh"), **args)
        assert [(fill.symbol, fill.price) for fill in result.fills] == [(SYMBOL, 90.)]
        assert result.equity.index.equals(IDX)
