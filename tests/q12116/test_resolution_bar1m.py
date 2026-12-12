"""Minute boundaries are real execution opportunities, with their own cap and clock."""

from dataclasses import replace

import pytest

from quantbt.backends.bar1m_stream_adapter import (
    Bar1MCloseCheckpointV1,
    Bar1MCloseStreamV1,
)
from quantbt.core.carry import CarryBundle
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import (
    balances,
    commands,
    fills,
    observation,
)
from tests.contracts.test_oma_minute_resolution import bundle
from tests.q12116.test_modeled_immediate_match_frontier import _quote
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_oma_bar1m_active_maintenance import derivative_bundle
from tests.q12116.test_oma_bar1m_close_stream import CALLER, facts
from tests.q12116.test_oma_bar1m_cross_margin import case, execute
from tests.q12116.test_oma_bar1m_modeled_suffix import TimedActor, suffix_market
from tests.q12116.test_oma_bar1m_multi_close import C4, END
from tests.q12116.test_oma_bar1m_public_close import ASSETS, C3, endpoint
from tests.q12116.test_oma_bar1m_suffix_protection import protection_request
from tests.q12116.test_order_funding_collisions import trial
from tests.q12116.test_resolution_chronology import reduced, signal, tape

# Explicit unit walks. There is no trade between the end and the next Open.
WALKS = (
    (range(95, 106), range(108, 111), 105, 108),
    (range(95, 105), range(108, 111), 108, 109),
    (range(95, 93, -1), range(89, 93), 89, 91),
    (range(95, 91, -1), range(89, 93), 92, 91),
    (range(95, 91, -1), range(87, 91), 92, None),
    (range(95, 106), range(100, 106), 105, 105),
)


def from_walks(path, first, second):
    market = suffix_market(path)
    bars = [row.to_dict() for row in market.execution_minutes.rows]
    for row, walk in zip(bars, (first, second), strict=True):
        row["payload"].update(
            open=str(walk[0]),
            high=str(max(walk)),
            low=str(min(walk)),
            close=str(walk[-1]),
            volume="3",
        )
    return replace(
        market, execution_minutes=bundle("ordered-minute-gap", (bars,), assets=ASSETS)
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize(
    "first,second,trigger,price",
    WALKS,
    ids=("tp-ready", "tp-gap", "sl-gap", "sl-ready", "sl-rests", "tp-revisit"),
)
def test_trigger_before_or_at_open(feedback, first, second, trigger, price):
    # A rising walk needs low first to avoid revisiting the trigger.
    path = "OLHC" if first.step > 0 else "OHLC"
    # For declining first minutes the recovery on the second bar is
    # checked on its initial rising leg, before any modeled retrace.
    market = from_walks(path, first, second)
    request = protection_request()
    result = endpoint().simulate(
        financial_request=request,
        market_inputs=market,
        strategy=TimedActor(),
        feedback_policy=feedback,
    )
    expected = [(1, 95, C3, C3 + 20)]
    if price is not None:
        expected.append((-1, price, C4, C4 + 20))
    assert [
        (r["side"], r["fill_price_ticks"], r["economic_at"], r["received_at"])
        for r in fills(result)
    ] == expected
    assert all(
        r["fill_delta_lots"] == 1 and r["available_at"] == r["economic_at"]
        for r in fills(result)
    )
    (child,) = [row for row in commands(result) if row["reduce_only"]]
    audit = result.native.modeled_bar_path_fills_v1()
    if price is not None:
        entry, exit_fill = fills(result)
        assert child["order_id"] == exit_fill["order_id"]
        protection = audit["rows"][-1]["protection"]
        assert protection["trigger_price_ticks"] == trigger
        assert protection["authorization_report_id"] == entry["report_id"]
        assert result.nav == 20000 + price - 95
    assert sum(balances(result)[(0, 0)][:3]) == 20000 - 95 + (price or 0)
    assert sum(balances(result)[(0, 1)][:3]) == int(price is None)

    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    with Bar1MCloseStreamV1(prepared, horizon=C3 + 19) as stream:
        stream.drain(TimedActor())
        checkpoint = stream.checkpoint(caller_schema=CALLER, caller_state=b"passive")
    packet = Bar1MCloseCheckpointV1.from_manifest(
        checkpoint.manifest(), checkpoint.packet
    )
    cold, state = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=checkpoint.fingerprint, caller_schema=CALLER
    )
    with cold:
        assert state == b"passive"
        cold.append(END, expected_generation=0)
        cold.drain(TimedActor())
        resumed = cold.result(finalize=True)
        assert facts(resumed) == facts(result)
        assert resumed.native.modeled_bar_path_fills_v1() == audit


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize(
    "mark,depth,lots,cash", (("80", 4, 10, 200), ("79", 4, 6, 128), ("79", 0, 10, 200))
)
def test_relocating_trade_extremes_cannot_move_independent_liquidation(
    feedback, mark, depth, lots, cash
):
    request, market = case(mark, depth=depth)
    traces = []
    for lows in ((60, 95), (95, 60)):
        bars = [row.to_dict() for row in market.execution_minutes.rows]
        for row, low in zip(bars, lows, strict=True):
            row["payload"]["low"] = str(low)
        moved = replace(
            market, execution_minutes=derivative_bundle("trade-clock", (bars,))
        )
        result, views = execute(request, moved, feedback)
        trace = [
            (r["side"], r["fill_delta_lots"], r["fill_price_ticks"], r["economic_at"])
            for r in fills(result)
        ]
        assert trace == [(1, 10, 100, C3)] + ([(-1, 4, 82, C3)] if lots == 6 else [])
        assert views[-1] == [C3 + 20, lots, cash, 10]
        traces.append((result.nav, trace, views))
    assert traces[0] == traces[1]


@pytest.mark.parametrize("side", (-1, 1))
@pytest.mark.parametrize("sampling", ("dense", "extrema-and-trigger", "missed-trigger"))
def test_native_trail_reduction_keeps_quotes_separate(side, sampling):
    # The first fall through 105 is absent if only the recovery at
    # 108 survives. Quotes are executable, never trigger observations.
    prices = (*range(100, 111), *range(109, 104, -1), 108, 104)
    request = trial()
    component = request.financial
    orders = component.order_bundle
    algorithms = orders.algorithm_bundle
    (spec,) = algorithms.tasks
    spec = replace(spec, template=replace(spec.template, side=side))
    kept = {
        "dense": range(len(prices)),
        "extrema-and-trigger": (0, 10, 15, 16, 17),
        "missed-trigger": (0, 10, 16, 17),
    }[sampling]
    seen = tuple(
        observation(i + 1, 5 + 2 * i, 100 + side * (prices[i] - 100)) for i in kept
    )
    quotes = (
        _quote(19, 4, side, 5, 100),
        *(
            _quote(20 + i, 6 + 2 * i, -side, 5, 100 + side * (v - 100))
            for i, v in enumerate(prices)
        ),
    )
    orders = replace(
        orders,
        algorithm_bundle=replace(algorithms, tasks=(spec,), observations=seen),
        opportunities=quotes,
    )
    result = _simulate(
        replace(
            request,
            financial=replace(
                component, order_bundle=orders, carry_bundle=CarryBundle(())
            ),
        )
    )
    i = 17 if sampling == "missed-trigger" else 15
    assert [
        (f["economic_at"], f["fill_price_ticks"], f["fill_delta_lots"])
        for f in fills(result)
    ] == [(4, 100, 5), (6 + 2 * i, 100 + side * (prices[i] - 100), 5)]
    assert result.nav == 20000 + 5 * (prices[i] - 100)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize(
    "path,minutes,coarse",
    (
        ("OHLC", ((100, 111, 100), (100, 95, 100)), 110),
        ("OLHC", ((100, 95, 100), (100, 111, 100)), 97),
        ("OLHC", ((100, 111), (111, 95, 112, 100)), 97),
    ),
    ids=("peak-first", "trough-first", "lost-reversal"),
)
def test_bar1m_and_signal_agree_on_trigger_under_same_walk(
    feedback, path, minutes, coarse
):
    prices = tape(minutes, 1)
    first = next(i for i, v in enumerate(prices) if v <= 97 or v >= 110)
    assert first < 59
    for width in (1, 60, 120):
        result = signal(reduced(prices, width), 1, path, "rust", stop=3, target=10)
        assert result.fills[-1].price == (coarse if width == 120 else prices[first])
    # Shift all levels by five to reuse the 95/92/105 actual-fill policy.
    market = from_walks(
        path, (prices[:60] - 5).astype(int), (prices[60:] - 5).astype(int)
    )
    actual = endpoint().simulate(
        financial_request=protection_request(),
        market_inputs=market,
        strategy=TimedActor(),
        feedback_policy=feedback,
    )
    entry, exit_fill = fills(actual)
    trace = actual.native.modeled_bar_path_fills_v1()["rows"][-1]["protection"]
    assert trace["trigger_price_ticks"] == prices[first] - 5
    assert trace["authorization_report_id"] == entry["report_id"]
    assert exit_fill["fill_price_ticks"] == prices[first + 1] - 5
    assert actual.nav == 20000 + prices[first + 1] - 100
