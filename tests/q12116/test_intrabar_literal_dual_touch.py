"""The same one-minute bracket under two explicit price paths."""

from dataclasses import replace
import importlib.util

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    BracketOrderSpec,
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    IntrabarIntentTape,
    NautilusCandleExecutionV1,
    NautilusCandleExecutionV2,
    NautilusVertexLiquidityV1,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.contracts.contingent import LevelSpecV1
from quantbt.core.intrabar_reference import IntrabarLevelMode
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.core.structured_orders import build_bracket_order_plan
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import balances, commands, fills, template
from tests.contracts.test_oma_minute_resolution import bundle
from tests.q12116.test_oma_bar1m_close_stream import CALLER, facts
from tests.q12116.test_oma_bar1m_modeled_suffix import ZERO, TimedActor, suffix_market
from tests.q12116.test_oma_bar1m_multi_close import C4, END
from tests.q12116.test_oma_bar1m_public_close import ASSETS, C2, C3, endpoint as bar1m_endpoint
from tests.q12116.test_oma_bar1m_suffix_protection import protection_request


SYMBOL = "BTCUSDT-PERP.BINANCE"
INDEX = pd.date_range("2026-02-01T06:00Z", freq="min", periods=4).as_unit("ns")
OPENINGS = tuple(map(int, (INDEX - pd.Timedelta(minutes=1)).asi8))
DUAL_TOUCH = (100., 106., 97., 101.)
PATHS = (("OHLC", "take_profit", 105.), ("OLHC", "stop_loss", 98.))
COSTS = dict(initial_capital=1000., leverage=1., fee_rate=.001, use_funding=False)


def market_frame(*, previous_close=100.):
    return pd.DataFrame(
        [(100.,) * 4, (previous_close,) * 4, DUAL_TOUCH, (101.,) * 4],
        index=INDEX, columns=["open", "high", "low", "close"],
    ).assign(volume=10.)


def bracket(*, bar, waiting_limit=False):
    return BracketOrderSpec(
        symbol=SYMBOL, side=OrderSide.BUY, qty=1., entry_timestamp=INDEX[bar],
        entry_order_type=OrderType.LIMIT if waiting_limit else OrderType.MARKET,
        entry_tif=TimeInForce.GTC if waiting_limit else TimeInForce.IOC,
        entry_price=100. if waiting_limit else None, stop_loss_price=98., take_profit_price=105.,
    )


def assert_round_trip(result, *, entry_bar, exit_price, fees):
    assert [(fill.timestamp, fill.side.sign if isinstance(fill.side, OrderSide) else fill.side, fill.qty, fill.price)
            for fill in result.fills] == [
        (INDEX[entry_bar], 1, 1., 100.),
        (INDEX[2], -1, 1., exit_price),
    ]
    assert result.positions.iloc[:, 0].tolist() == ([0., 1., 0., 0.] if entry_bar == 1 else [0.] * 4)
    assert result.fees.sum() == pytest.approx(fees)
    assert result.equity.iloc[-1] == pytest.approx(1000. + exit_price - 100. - fees)
    assumption = result.metadata["ohlcv_execution_assumptions_v1"]
    assert assumption["observed_intrabar_order"] is False
    assert assumption["certification_scope"] == "DECLARED_MODEL_ONLY"


@pytest.mark.parametrize("path,winner,exit_price", PATHS)
@pytest.mark.parametrize("entry_bar", (1, 2), ids=("carried", "same-open"))
@pytest.mark.parametrize("runtime,prepared", (
    ("reference", False), ("numba", False), ("rust", False), ("numba", True), ("rust", True),
), ids=("reference", "numba", "rust", "prepared-numba", "prepared-rust"))
def test_public_intrabar_bracket_one_exit_per_declared_path(path, winner, exit_price, entry_bar, runtime, prepared):
    if runtime == "rust" and importlib.util.find_spec("_quantbt_native") is None:
        pytest.skip("quantbt-native is required for Rust intrabar execution")
    signal_bar = entry_bar - 1
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[int(bar == signal_bar) for bar in range(len(INDEX))],
        entry_size=[float(bar == signal_bar) for bar in range(len(INDEX))],
        stop_value=[98. if bar == signal_bar else np.nan for bar in range(len(INDEX))],
        take_profit_value=[105. if bar == signal_bar else np.nan for bar in range(len(INDEX))],
        level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
    )
    endpoint = QuantBTEndpoint.intrabar_bracket_chronological(
        path=path, backend=runtime, level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
        tick_size=1., qty_step=1., maintenance_ratio=0., slippage_bps=0., **COSTS,
    )
    inputs = dict(data=market_frame(), symbols=[SYMBOL])
    result = (endpoint.prepare_intrabar(**inputs).run(intent) if prepared
              else endpoint.simulate(**inputs, intent=intent))
    assert result.metadata["fills_report"]["reason"].tolist() == ["entry", winner]
    assert_round_trip(result, entry_bar=entry_bar, exit_price=exit_price, fees=.001 * (100. + exit_price))


@pytest.mark.parametrize("path,winner,exit_price", PATHS)
@pytest.mark.parametrize("runtime", ("python", "rust"))
@pytest.mark.parametrize("clock", (ChronologicalOHLCV1, CloseIngressOHLCV1), ids=("V4", "V5"))
@pytest.mark.parametrize("entry_bar", (1, 2), ids=("carried", "same-open"))
def test_public_event_bracket_cancels_the_other_exit(path, winner, exit_price, runtime, clock, entry_bar):
    waiting_limit = clock is CloseIngressOHLCV1 and entry_bar == 2
    spec = bracket(bar=1 if waiting_limit else entry_bar, waiting_limit=waiting_limit)
    data = market_frame(previous_close=101. if waiting_limit else 100.)
    endpoint = QuantBTEndpoint.native_event_bracket_orders(
        spec=spec, execution_contract=clock(OPENINGS, path), native_backend=runtime,
        report_level="audit", **COSTS,
    )
    result = endpoint.simulate(data=data)
    loser = "stop_loss" if winner == "take_profit" else "take_profit"
    assert result.fills[1].metadata["leg_role"] == winner
    assert result.fills[1].metadata["phase"] == "PATH"
    assert result.fills[0].metadata["phase"] == ("CLOSE" if clock is CloseIngressOHLCV1 and not waiting_limit else "OPEN")
    canceled = result.metadata["chronology_lifecycle_v1"].query("event_name == 'cancel'")
    assert canceled["order_id"].tolist() == [f"{spec.package_id}:{loser.replace('_', '-')}"]
    assert_round_trip(result, entry_bar=entry_bar, exit_price=exit_price, fees=.001 * (100. + exit_price))


@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
@pytest.mark.parametrize("runtime", ("python", "rust"))
def test_v5_market_bracket_arriving_at_close_cannot_use_that_minutes_wick(path, runtime):
    spec = bracket(bar=2)
    endpoint = QuantBTEndpoint.event_driven_chronological(
        chronology=CloseIngressOHLCV1(OPENINGS, path), backend=runtime, input_mode="orders", **COSTS,
    )
    result = endpoint.simulate(data={SYMBOL: market_frame()}, orders=build_bracket_order_plan(spec).orders)
    entry, = result.fills
    assert (entry.timestamp, entry.price, entry.metadata["phase"]) == (INDEX[2], 101., "CLOSE")
    assert result.positions.iloc[:, 0].tolist() == [0., 0., 1., 1.]
    assert result.fees.sum() == pytest.approx(.101)
    assert result.equity.iloc[-1] == pytest.approx(999.899)


@pytest.mark.parametrize("path,winner,exit_price", (("OHLC", "take-profit", 105.), ("OLHC", "stop-loss", 97.)))
@pytest.mark.parametrize("entry_bar", (1, 2), ids=("carried", "same-open"))
@pytest.mark.parametrize("with_liquidity", (False, True), ids=("candle-v1", "candle-v2"))
def test_nautilus_vertex_bracket_uses_first_eligible_quote(path, winner, exit_price, entry_bar, with_liquidity):
    pytest.importorskip("nautilus_trader")
    chronology = ChronologicalOHLCV1(OPENINGS, path)
    if with_liquidity:
        liquidity = NautilusVertexLiquidityV1(sizes=((2., 2.),) * (1 + 4 * (len(INDEX) - 1)))
        profile = NautilusCandleExecutionV2(chronology, price_ceiling=130., liquidity=liquidity)
    else:
        profile = NautilusCandleExecutionV1(chronology, price_ceiling=130., quote_size=10.)
    spec = bracket(bar=entry_bar)
    result = QuantBTEndpoint.nautilus_bracket_orders(
        spec=spec, execution_contract=profile, initial_capital=1000., use_funding=False, fee=.02,
    ).simulate(data=market_frame())
    assert result.fills[-1].order_id == f"{spec.package_id}:{winner}"
    assert result.metadata["orders_report"]["status"].tolist().count("CANCELED") == 1
    exit_fee_rate = .0002 if path == "OHLC" else .00018
    assert_round_trip(result, entry_bar=entry_bar, exit_price=exit_price, fees=.018 + exit_price * exit_fee_rate)
    config = result.metadata["run_config"]
    assert config["requested_generic_fees"]["one_way_fee_rate"] == .01
    assert config["fees"]["applied_fee_source"] == "native_instrument_maker_taker"
    assert config["fees"]["native_instruments"][SYMBOL] == {"maker": .0002, "taker": .00018}


@pytest.mark.parametrize("path,trigger_tick,exit_tick", (("OHLC", 105, 106), ("OLHC", 98, 97)))
@pytest.mark.parametrize("carried", (False, True), ids=("same-open", "carried"))
@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_bar1m_actual_fill_bracket_arms_at_first_touch_and_posts_once(path, trigger_tick, exit_tick, carried, feedback):
    request = protection_request()
    orders = request.financial.order_bundle
    algorithms = orders.algorithm_bundle
    task, = algorithms.tasks
    tp, = task.policy.take_profits
    policy = replace(
        task.policy, stop=LevelSpecV1("distance_ticks", 2), stop_limit=LevelSpecV1("distance_ticks", 3),
        take_profits=(replace(tp, trigger=LevelSpecV1("distance_ticks", 5),
                              limit=LevelSpecV1("distance_ticks", 5)),),
    )
    task = replace(task, policy=policy, template=template(order_id=100, price_ticks=100, demand_count=1))
    orders = replace(orders, algorithm_bundle=replace(algorithms, tasks=(task,)))
    request = replace(request, financial=replace(request.financial, order_bundle=orders))

    market = suffix_market(path, volume="2")
    bars = [source.to_dict() for source in market.execution_minutes.rows]
    touch = bars[1 if carried else 0]["payload"]
    touch.update(open="100", high="106", low="97", close="101", volume="2")
    flat = bars[0 if carried else 1]["payload"]
    flat.update(open="100", high="100", low="100", close="100", volume="1" if carried else "0")
    market = replace(market, execution_minutes=bundle("dual-touch-minute", (bars,), assets=ASSETS))
    result = bar1m_endpoint().simulate(
        financial_request=request, market_inputs=market, strategy=TimedActor(), feedback_policy=feedback,
    )
    entry, exit_fill = fills(result)
    exit_close = C4 if carried else C3
    assert [(row["side"], row["fill_delta_lots"], row["fill_price_ticks"], row["economic_at"],
             row["available_at"], row["received_at"]) for row in (entry, exit_fill)] == [
        (1, 1, 100, C3, C3, C3 + 20), (-1, 1, exit_tick, exit_close, exit_close, exit_close + 20),
    ]
    audit = result.native.modeled_bar_path_fills_v1()
    assert audit["evidence_class"] == "modeled_path"
    entry_touch, exit_touch = audit["rows"]
    assert (entry_touch["bar_open_at"], entry_touch["segment"], entry_touch["distance_ticks"]) == (C2, 0, 0)
    assert (exit_touch["path"], exit_touch["bar_close_at"], exit_touch["segment"], exit_touch["distance_ticks"]) == (
        path, exit_close, 0, abs(exit_tick - 100),
    )
    trigger = exit_touch["protection"]
    assert (trigger["trigger_price_ticks"], trigger["trigger_segment"], trigger["trigger_distance_ticks"]) == (
        trigger_tick, 0, abs(trigger_tick - 100),
    )
    assert trigger["authorization_report_id"] == entry["report_id"]
    assert [(row["order_id"], row["side"]) for row in commands(result) if row["reduce_only"]] == [
        (exit_fill["order_id"], -1),
    ]
    assert balances(result) == {(0, 0): (20_000 + exit_tick - 100, *ZERO[1:]), (0, 1): ZERO}
    assert result.nav == 20_000 + exit_tick - 100

    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    state = b"observer with no order decisions"
    with Bar1MCloseStreamV1(prepared, horizon=C3 + 19) as warm:
        warm.drain(TimedActor())
        assert len(fills(warm.result())) == (1 if carried else 2)
        checkpoint = warm.checkpoint(caller_schema=CALLER, caller_state=state)
        warm.append(END, expected_generation=0)
        warm.drain(TimedActor())
        assert facts(warm.result(finalize=True)) == facts(result)
    packet = Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
    cold, restored = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=checkpoint.fingerprint, caller_schema=CALLER,
    )
    with cold:
        assert restored == state
        cold.append(END, expected_generation=0)
        cold.drain(TimedActor())
        resumed = cold.result(finalize=True)
        assert facts(resumed) == facts(result)
        assert resumed.native.modeled_bar_path_fills_v1() == audit
