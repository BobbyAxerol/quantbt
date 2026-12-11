"""Public entry/TP/SL clock, OCO ownership and ledger oracles."""

from dataclasses import replace

import pandas as pd
import pytest

from quantbt import (
    AccountConfig, BracketOrderSpec, ChronologicalOHLCV1, CloseIngressOHLCV1,
    NativeEventBackend, NativeEventConfig, NautilusCandleExecutionV1, NautilusCandleExecutionV2,
    NautilusVertexLiquidityV1, OrderIntent, OrderSide, OrderType, QuantBTEndpoint, TimeInForce,
    UnorderedOHLCVWarning,
)
from quantbt.adapters.nautilus import NautilusBacktestEngine, NautilusBackendConfig
from quantbt.core.execution_depth import NautilusExecutionDepthConfig
from quantbt.core.structured_orders import build_bracket_order_plan


SYMBOL = "BTCUSDT-PERP.BINANCE"
FEE = .001
INDEX = pd.date_range("2026-02-01T06:00Z", freq="h", periods=4)
OPENING = tuple((INDEX - pd.Timedelta(hours=1)).as_unit("ns").asi8)
V2 = "event_lifecycle_v2_next_bar_close"
SIDES = (OrderSide.BUY, OrderSide.SELL)


def _frame(side, entry_type):
    opening = 100. if entry_type is OrderType.MARKET else 100. + 2 * side.sign
    close = 100. + side.sign
    return pd.DataFrame(
        [(opening,) * 4, (opening,) * 4, (opening, 110., 90., close), (close,) * 4],
        columns=["open", "high", "low", "close"], index=INDEX,
    ).assign(volume=100.)


def _spec(side, entry_type, *, timestamp=INDEX[2], reduce_only=True):
    return BracketOrderSpec(
        symbol=SYMBOL, side=side, qty=1., entry_timestamp=timestamp,
        entry_order_type=entry_type, entry_price=100. if entry_type is OrderType.LIMIT else None,
        entry_tif=TimeInForce.GTC if entry_type is OrderType.LIMIT else TimeInForce.IOC,
        take_profit_price=100. + 5 * side.sign, stop_loss_price=100. - 5 * side.sign,
        reduce_only_exits=reduce_only,
    )


def _commands(spec):
    from quantbt.core.orders import order_intents_to_lifecycle_commands

    return order_intents_to_lifecycle_commands(build_bracket_order_plan(spec).orders)


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize("contract", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("reversed_tape", [False, True])
def test_shared_default_bracket_ids_bind_parent_and_oco_by_instrument(runtime, contract, reversed_tape):
    from quantbt.core.orders import order_intents_to_lifecycle_commands

    other = "ETHUSDT-PERP.BINANCE"
    data = {}
    legs = []
    for symbol, price, target_bar in ((SYMBOL, 100., 2), (other, 200., 3)):
        frame = pd.DataFrame(price, index=INDEX, columns=["open", "high", "low", "close"]).assign(volume=100.)
        frame.loc[INDEX[target_bar], "high"] = price + 10.
        data[symbol] = frame
        plan = build_bracket_order_plan(BracketOrderSpec(
            symbol=symbol, entry_timestamp=INDEX[1], qty=1., side=OrderSide.BUY,
            take_profit_price=price + 5., stop_loss_price=price - 5.,
        ))
        legs.append(plan.orders)
    raw = tuple(order for package in (reversed(legs) if reversed_tape else legs) for order in package)
    commands = order_intents_to_lifecycle_commands(raw)
    assert len({row.order_id for row in commands}) == len(commands)
    assert len({row.oco_group_id for row in commands if row.oco_group_id}) == 2
    entries = {row.symbol: row.order_id for row in commands if row.metadata["leg_role"] == "entry"}
    assert all(row.parent_order_id == entries[row.symbol] for row in commands if row.reduce_only)

    endpoint = QuantBTEndpoint.event_driven_chronological(
        chronology=contract(OPENING, "OHLC"), input_mode="orders", backend=runtime,
        initial_capital=1000., leverage=10., fee_rate=FEE, use_funding=False,
    )
    result = endpoint.simulate(data=data, orders=raw)
    assert [(row.symbol, row.qty, row.price) for row in result.fills if row.side is OrderSide.SELL] == [
        (SYMBOL, 1., 105.), (other, 1., 205.),
    ]
    assert list(result.positions.iloc[-1]) == [0., 0.]
    assert result.equity.iloc[-1] == pytest.approx(1010. - .61)
    canceled = result.metadata["chronology_lifecycle_v1"].query("event_name == 'cancel'")
    assert set(canceled["order_id"]) == {row.order_id for row in commands if row.metadata["leg_role"] == "stop_loss"}


def test_scoped_tag_resolution_prefers_explicit_id_and_refuses_ambiguity():
    from quantbt.core.orders import order_intents_to_lifecycle_commands

    parent, tp, _ = build_bracket_order_plan(_spec(OrderSide.BUY, OrderType.MARKET)).orders
    parent = replace(parent, order_id="owned-entry")
    unrelated = replace(parent, order_id="unrelated", tag="owned-entry")
    child = replace(tp, metadata={**tp.metadata, "parent_order_id": parent.order_id})
    assert order_intents_to_lifecycle_commands((parent, unrelated, child))[-1].parent_order_id == "owned-entry"
    ambiguous = replace(unrelated, tag=parent.tag)
    with pytest.raises(ValueError, match="requires one parent in the order scope"):
        order_intents_to_lifecycle_commands((parent, ambiguous, tp))


@pytest.mark.parametrize("parent_kind", ["missing", "explicit", "existing_generated"])
@pytest.mark.parametrize("runtime", ["python", "rust"])
def test_disambiguating_intent_ids_preserves_declared_parent_identity(parent_kind, runtime):
    from quantbt.core.orders import order_intents_to_lifecycle_commands

    parent = OrderIntent(INDEX[1], SYMBOL, OrderSide.BUY, OrderType.MARKET, 1.,
                         tif=TimeInForce.IOC, tag="shared")
    other = replace(parent, order_type=OrderType.LIMIT, price=80., tif=TimeInForce.GTC)
    child = OrderIntent(INDEX[2], SYMBOL, OrderSide.SELL, OrderType.MARKET, 1.,
                        tif=TimeInForce.IOC, reduce_only=True, order_id="child",
                        metadata={"parent_order_id": "order-0"})
    if parent_kind == "explicit":
        parent = replace(parent, order_id="order-0")
    elif parent_kind == "existing_generated":
        parent = replace(parent, tag=None)
    intents = (parent, other, child)
    tape = order_intents_to_lifecycle_commands(intents)
    matched = parent_kind != "missing"
    assert tape[-1].parent_order_id == "order-0"
    assert ("order-0" in {row.order_id for row in tape[:2]}) == matched
    assert tape[0].order_id != tape[1].order_id

    frame = pd.DataFrame(100., index=INDEX, columns=["open", "high", "low", "close"]).assign(volume=100.)
    result = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(OPENING, "OHLC"), input_mode="orders", backend=runtime,
        initial_capital=1000., leverage=10., fee_rate=FEE, use_funding=False,
    ).simulate(data={SYMBOL: frame}, orders=intents)
    assert [(row.order_id, row.price, row.qty) for row in result.fills] == (
        [(tape[0].order_id, 100., 1.), ("child", 100., 1.)] if matched
        else [(tape[0].order_id, 100., 1.)]
    )
    assert result.positions.iloc[-1, 0] == (0. if matched else 1.)
    assert result.equity.iloc[-1] == pytest.approx(999.8 if matched else 999.9)


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize("entry_type", [OrderType.LIMIT, OrderType.MARKET])
@pytest.mark.parametrize("close_ingress", [False, True])
def test_public_chronology_only_uses_protection_after_the_entry(runtime, path, side, entry_type, close_ingress):
    frame = _frame(side, entry_type)
    contract = CloseIngressOHLCV1 if close_ingress else ChronologicalOHLCV1
    at_close = close_ingress and entry_type is OrderType.MARKET
    placed = INDEX[1] if close_ingress and entry_type is OrderType.LIMIT else INDEX[2]
    spec = _spec(side, entry_type, timestamp=placed)
    entry, take_profit, stop_loss = _commands(spec)
    endpoint = QuantBTEndpoint.event_driven_chronological(
        chronology=contract(OPENING, path), input_mode="orders", backend=runtime,
        initial_capital=1000., leverage=10., fee_rate=FEE, use_funding=False,
    )
    # The dict supplies the symbol. Reverse the order of the exit rows in OLHC.
    commands = (entry, take_profit, stop_loss) if path == "OHLC" else (entry, stop_loss, take_profit)
    result = endpoint.simulate(data={SYMBOL: frame}, order_commands=commands)
    assert result.symbols == [SYMBOL]
    assert result.fills[0].timestamp == INDEX[2]
    if at_close:
        entry_price = 100. + side.sign
        assert [(fill.order_id, fill.price) for fill in result.fills] == [(entry.order_id, entry_price)]
        assert result.fills[0].metadata["phase"] == "CLOSE"
        assert result.positions.iloc[-1, 0] == side.sign
        assert result.fees.sum() == pytest.approx(entry_price * FEE)
        assert result.equity.iloc[-1] == pytest.approx(1000. - entry_price * FEE)
        return

    tp_first = entry_type is OrderType.MARKET and ((path == "OHLC") == (side is OrderSide.BUY))
    winner, loser = (take_profit, stop_loss) if tp_first else (stop_loss, take_profit)
    exit_price = winner.price if tp_first else winner.trigger_price
    assert [(fill.order_id, fill.qty, fill.price) for fill in result.fills] == [
        (entry.order_id, 1., 100.), (winner.order_id, 1., exit_price),
    ]
    assert result.fills[1].timestamp == INDEX[2]
    assert result.fills[0].metadata["phase"] == ("OPEN" if entry_type is OrderType.MARKET else "PATH")
    assert result.fills[1].metadata["phase"] == "PATH"
    if entry_type is OrderType.LIMIT:
        start, finish = [tuple(f.metadata[name] for name in ("segment", "segment_fraction")) for f in result.fills]
        assert start < finish
    canceled = result.metadata["chronology_lifecycle_v1"].query("event_name == 'cancel'")
    assert canceled["order_id"].tolist() == [loser.order_id]
    fees = FEE * (100. + exit_price)
    assert result.positions.iloc[-1, 0] == 0.
    assert result.fees.sum() == pytest.approx(fees)
    assert result.equity.iloc[-1] == pytest.approx(1000. + side.sign * (exit_price - 100.) - fees)


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize("route", ["explicit_orders", "structured_bracket", "object_callback"])
def test_implicit_v2_cannot_choose_a_linked_price_oco_fill(runtime, route):
    frame = _frame(OrderSide.BUY, OrderType.LIMIT)
    spec = _spec(OrderSide.BUY, OrderType.LIMIT)
    config = dict(initial_capital=1000., fee_rate=FEE, use_funding=False)
    if route == "structured_bracket":
        endpoint = QuantBTEndpoint.native_event_bracket_orders(spec=spec, native_backend=runtime, **config)
        args = dict(data=frame)
    elif route == "explicit_orders":
        endpoint = QuantBTEndpoint.event_driven(input_mode="orders", backend=runtime, **config)
        args = dict(data={SYMBOL: frame}, order_commands=_commands(spec))
    else:
        class Strategy:
            def on_bar_close(self, context):
                if context.bar_index == 1:
                    return tuple(replace(command, timestamp=context.timestamp) for command in _commands(spec))
                return ()

        endpoint = QuantBTEndpoint.event_driven(input_mode="strategy", backend=runtime, profile="audit", **config)
        args = dict(data=frame, symbols=[SYMBOL], strategy=Strategy())

    with pytest.raises(NotImplementedError, match="EVENT_LINKED_OCO_REQUIRES_EXECUTION_MODEL"):
        endpoint.simulate(**args)


@pytest.mark.parametrize("runtime", ["python", "rust"])
def test_explicitly_named_v2_remains_an_unordered_reproduction(runtime):
    spec = _spec(OrderSide.BUY, OrderType.LIMIT)
    endpoint = QuantBTEndpoint.event_driven(
        input_mode="orders", backend=runtime, execution_contract=V2, profile="audit",
        initial_capital=1000., fee_rate=FEE, use_funding=False,
    )
    with pytest.warns(UnorderedOHLCVWarning):
        result = endpoint.simulate(data={SYMBOL: _frame(spec.side, spec.entry_order_type)}, order_commands=_commands(spec))
    assert [fill.price for fill in result.fills] == [100., 105.]
    assert not result.metadata["ohlcv_execution_assumptions_v1"]["joint_sequence_certified"]


def test_v1_rejects_the_contingent_stop_and_v3_still_refuses_execution():
    spec = _spec(OrderSide.BUY, OrderType.LIMIT)
    tape = build_bracket_order_plan(spec).orders
    with pytest.warns(UnorderedOHLCVWarning):
        backend = NativeEventBackend(NativeEventConfig(account=AccountConfig(initial_capital=1000.)))
    with pytest.raises(NotImplementedError, match="unsupported order_type=.*STOP_MARKET"):
        backend.run_orders(INDEX, tape, {SYMBOL: _frame(spec.side, spec.entry_order_type)["close"]})
    with pytest.raises(ValueError, match="EVENT_V3_RETIRED"):
        QuantBTEndpoint.event_driven(input_mode="orders", execution_contract="v3")


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize("close_ingress", [False, True])
def test_public_prepared_bracket_infers_instrument_axis_and_preserves_the_path(runtime, close_ingress):
    frame = _frame(OrderSide.BUY, OrderType.LIMIT)
    contract = CloseIngressOHLCV1 if close_ingress else ChronologicalOHLCV1
    spec = _spec(OrderSide.BUY, OrderType.LIMIT, timestamp=INDEX[1 if close_ingress else 2])
    commands = _commands(spec)
    endpoint = QuantBTEndpoint.event_driven_chronological(
        chronology=contract(OPENING, "OHLC"), input_mode="orders", backend=runtime,
        initial_capital=1000., leverage=10., fee_rate=FEE, use_funding=False,
    )
    data = {SYMBOL: frame}
    market = QuantBTEndpoint.prepare_market(data)
    instruments = QuantBTEndpoint.prepare_instruments(symbols=[SYMBOL], leverage=10., fee_rate=FEE)
    raw = endpoint.simulate(data=data, order_commands=commands)
    args = dict(order_commands=commands, prepared_market=market, prepared_instruments=instruments)
    for symbols in ({}, {"symbols": [SYMBOL]}):
        prepared = endpoint.simulate(**args, **symbols)
        assert prepared.symbols == raw.symbols == [SYMBOL]
        assert [fill.price for fill in prepared.fills] == [100., 95.]
        pd.testing.assert_series_equal(prepared.equity, raw.equity, check_freq=False)
        pd.testing.assert_series_equal(prepared.fees, raw.fees, check_freq=False)
    with pytest.raises(ValueError, match="prepared market symbols"):
        endpoint.simulate(**args, symbols=["other"])


@pytest.mark.parametrize("route", ["adapter", "endpoint", "legacy_depth"])
@pytest.mark.parametrize("reduce_only", [False, True])
def test_legacy_nautilus_requires_a_vertex_owner_for_priced_entry_protection(route, reduce_only, monkeypatch):
    from quantbt.adapters.nautilus import backend as adapter

    def fail_if_owner_starts():
        pytest.fail("legacy price-based bracket reached the native owner")

    monkeypatch.setattr(adapter, "require_nautilus", fail_if_owner_starts)
    frame = _frame(OrderSide.BUY, OrderType.LIMIT)
    spec = _spec(OrderSide.BUY, OrderType.LIMIT, timestamp=INDEX[1], reduce_only=reduce_only)
    with pytest.raises(NotImplementedError, match="NAUTILUS_BRACKET_REQUIRES_TYPED_CANDLE") as caught:
        if route == "adapter":
            owner = NautilusBacktestEngine(NautilusBackendConfig(instrument_id=SYMBOL, starting_balance=1000.))
            owner.run_order_packages({SYMBOL: frame}, build_bracket_order_plan(spec).orders)
        else:
            depth = NautilusExecutionDepthConfig(max_participation_rate=1.) if route == "legacy_depth" else None
            endpoint = QuantBTEndpoint.nautilus_bracket_orders(
                spec=spec, initial_capital=1000., use_funding=False, nautilus_depth_config=depth,
            )
            endpoint.simulate(data=frame)
    assert caught.value.quantbt_preflight_refusal_v1["native_owner_started"] is False


@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize("entry_type", [OrderType.LIMIT, OrderType.MARKET])
@pytest.mark.parametrize("partial", [False, True])
def test_nautilus_vertex_bracket_activates_at_the_entry_with_numpy_open_clocks(path, side, entry_type, partial):
    pytest.importorskip("nautilus_trader")
    chronology = ChronologicalOHLCV1(OPENING, path)
    assert all(type(value) is int for value in chronology.opening_ns)
    if partial:
        liquidity = NautilusVertexLiquidityV1(sizes=((2., 2.),) * (1 + 4 * (len(INDEX) - 1)))
        profile = NautilusCandleExecutionV2(chronology, price_ceiling=130., liquidity=liquidity)
    else:
        profile = NautilusCandleExecutionV1(chronology, price_ceiling=130., quote_size=10.)
    spec = _spec(side, entry_type)
    endpoint = QuantBTEndpoint.nautilus_bracket_orders(
        spec=spec, execution_contract=profile, initial_capital=1000., use_funding=False,
    )
    result = endpoint.simulate(data=_frame(side, entry_type))
    tp_first = entry_type is OrderType.MARKET and ((path == "OHLC") == (side is OrderSide.BUY))
    exit_price = spec.take_profit_price if tp_first else 100. - 10 * side.sign
    winner = "take-profit" if tp_first else "stop-loss"
    assert [(fill.timestamp, fill.order_id, fill.qty, fill.price) for fill in result.fills] == [
        (INDEX[2], f"{spec.package_id}:entry", 1., 100.),
        (INDEX[2], f"{spec.package_id}:{winner}", 1., exit_price),
    ]
    assert result.metadata["orders_report"]["status"].tolist().count("CANCELED") == 1
    first_fee = .02 if entry_type is OrderType.LIMIT else .018
    fees = first_fee + exit_price * (.0002 if tp_first else .00018)
    assert result.positions.iloc[-1, 0] == 0.
    assert result.fees.sum() == pytest.approx(fees)
    assert result.equity.iloc[-1] == pytest.approx(1000. + side.sign * (exit_price - 100.) - fees)
