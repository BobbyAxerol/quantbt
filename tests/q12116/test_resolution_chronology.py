"""Compare a one-tick tape to two exact reductions, keeping decision clocks explicit."""

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    IntrabarIntentTape,
    OrderSide,
    QuantBTEndpoint,
)
from quantbt.contracts.contingent import LevelSpecV1, QuantitySpecV1
from quantbt.contracts.intrabar_multi_tp import IntrabarMultiTpPlanV1, MultiTpTargetV1
from quantbt.contracts.numeric import RoundingMode
from quantbt.core.intrabar_reference import IntrabarLevelMode
from tests.q12116.test_intrabar_literal_dual_touch import COSTS, SYMBOL, bracket

ORIGIN = pd.Timestamp("2026-02-01 06:00Z")
RUNTIMES = ("reference", "rust", "numba")


def tape(minutes, side):
    """One unit per observation inside a minute. Never bridge the opening gap."""
    rows = []
    for vertices in minutes:
        prices = [vertices[0]]
        for start, end in zip(vertices, vertices[1:]):
            step = 1 if start < end else -1
            prices.extend(range(start + step, end + step, step))
        assert len(prices) <= 60
        rows.extend([*prices, *[prices[-1]] * (60 - len(prices))])
    return 100 + side * (np.array(rows, dtype=float) - 100)


def reduced(prices, width):
    blocks = prices.reshape(-1, width)
    idx = pd.date_range(
        ORIGIN, periods=len(blocks) + 1, freq=pd.Timedelta(seconds=width)
    ).as_unit("ns")
    return pd.DataFrame(
        [(100.0,) * 4, *[(b[0], max(b), min(b), b[-1]) for b in blocks]],
        index=idx,
        columns=["open", "high", "low", "close"],
    ).assign(volume=10.0 * width)


def signal(
    frame,
    side,
    path,
    runtime,
    *,
    stop=2.0,
    target=5.0,
    trail=None,
    quantity=1.0,
    mm=0.0,
    costs=COSTS,
    multi=False,
):
    mode = IntrabarLevelMode.PRICE_DISTANCE
    rest = [np.nan] * (len(frame) - 1)
    plan = None
    if multi:
        tp = MultiTpTargetV1(
            LevelSpecV1("distance_ticks", 20),
            QuantitySpecV1("fixed_lots", 1),
            RoundingMode.EXACT,
        )
        plan = IntrabarMultiTpPlanV1.for_bars((tp,), len(frame))
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[side] + [0] * len(rest),
        entry_size=[quantity] + [0.0] * len(rest),
        stop_value=[stop, *rest],
        take_profit_value=[target, *rest],
        trailing_value=trail,
        level_mode=mode,
        multi_tp=plan,
    )
    return QuantBTEndpoint.intrabar_bracket_chronological(
        path=path,
        backend=runtime,
        level_mode=mode,
        tick_size=1.0,
        qty_step=1.0,
        maintenance_ratio=mm,
        slippage_bps=0.0,
        **costs,
    ).simulate(data=frame, symbols=[SYMBOL], intent=intent)


def event(frame, width, side, path, clock, runtime, *, risk=False):
    if clock is CloseIngressOHLCV1:
        warm = frame.iloc[:1].copy()
        warm.index -= pd.Timedelta(seconds=width)
        frame = pd.concat([warm, frame])
    costs = (
        dict(
            COSTS,
            initial_capital=20.0 - side,
            fee_rate=0.0,
            leverage=8.0,
            maintenance_ratio=0.1,
        )
        if risk
        else COSTS
    )
    spec = replace(
        bracket(bar=1),
        entry_timestamp=frame.index[1],
        side=OrderSide.BUY if side == 1 else OrderSide.SELL,
        stop_loss_price=100 - side * (10 if risk else 2),
        take_profit_price=100 + side * (20 if risk else 5),
    )
    openings = tuple(map(int, frame.index.asi8 - width * 10**9))
    result = QuantBTEndpoint.native_event_bracket_orders(
        spec=spec,
        execution_contract=clock(openings, path),
        native_backend=runtime,
        report_level="audit",
        **costs,
    ).simulate(data=frame)
    if risk:
        return result
    loser = (
        "stop-loss"
        if result.fills[-1].metadata["leg_role"] == "take_profit"
        else "take-profit"
    )
    canceled = result.metadata["chronology_lifecycle_v1"].query(
        "event_name == 'cancel'"
    )
    assert canceled.order_id.tolist() == [f"{spec.package_id}:{loser}"]
    return result


# Same combined OHLC in the first three rows. The third loses an earlier TP.
CASES = (
    (((100, 106, 100), (100, 97, 101)), "OHLC", 105, 105),
    (((100, 97, 100), (100, 106, 101)), "OLHC", 98, 98),
    (((100, 105), (105, 97, 106, 101)), "OLHC", 105, 98),
    (((100, 101, 99, 100), (94, 97, 93, 96)), "OHLC", 94, 98),
)
ROUTES = [(None, r) for r in RUNTIMES] + [
    (clock, r)
    for clock in (ChronologicalOHLCV1, CloseIngressOHLCV1)
    for r in ("python", "rust")
]


@pytest.mark.parametrize("clock,runtime", ROUTES)
@pytest.mark.parametrize("side", (1, -1))
@pytest.mark.parametrize(
    "minutes,path,fine,coarse", CASES, ids=("target", "stop", "lost-turn", "gap")
)
def test_bracket_reduction(clock, runtime, side, minutes, path, fine, coarse):
    if side == -1:
        path = "OHLC" if path == "OLHC" else "OLHC"
    prices = tape(minutes, side)
    first = next(i for i, p in enumerate(prices) if not -2 < side * (p - 100) < 5)
    assert prices[first] == 100 + side * (fine - 100)
    for width in (1, 60, 120):
        frame = reduced(prices, width)
        price = 100 + side * ((coarse if width == 120 else fine) - 100)
        reason = "take_profit" if side * (price - 100) > 0 else "stop_loss"
        if clock is None:
            result = signal(frame, side, path, runtime)
            assert result.metadata["fills_report"]["reason"].tolist() == [
                "entry",
                reason,
            ]
        else:
            result = event(frame, width, side, path, clock, runtime)
            assert result.fills[-1].metadata["leg_role"] == reason
        assert [(f.price, f.qty) for f in result.fills] == [(100.0, 1.0), (price, 1.0)]
        assert result.fills[-1].timestamp == frame.index[1 + first // width]
        assert result.positions.iloc[-1, 0] == 0
        fees = (100 + price) * 0.001
        assert result.fees.sum() == pytest.approx(fees)
        assert result.equity.iloc[-1] == pytest.approx(
            1000 + side * (price - 100) - fees
        )


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("side", (1, -1))
@pytest.mark.parametrize("distance", (4, 5, 6))
def test_maintenance_and_stop_race(runtime, side, distance):
    prices = tape(((100, 102, 98, 99), (99, 90, 100)), side)
    costs = dict(COSTS, initial_capital=150.0 - 5 * side, fee_rate=0.0, leverage=8.0)
    for width in (1, 60, 120):
        frame = reduced(prices, width)
        result = signal(
            frame,
            side,
            "OHLC" if side == 1 else "OLHC",
            runtime,
            stop=distance,
            target=np.nan,
            quantity=10.0,
            mm=0.1,
            costs=costs,
        )
        assert result.metadata["fills_report"]["reason"].tolist() == [
            "entry",
            "stop_loss" if distance < 5 else "liquidation",
        ]
        assert result.fills[-1].price == 100 - side * min(distance, 5)
        assert result.positions.iloc[-1, 0] == 0


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("side", (1, -1))
def test_trail_uses_declared_update_clock(runtime, side):
    prices = tape(((100, 110), (110, 111, 103, 108), (108, 101), (101, 104)), side)
    for width, update, exit_distance in (
        (1, 120, 3),
        (60, 120, 3),
        (120, 120, 3),
        (60, 60, 5),
        (1, 60, 5),
    ):
        frame = reduced(prices, width)
        trail = np.where(np.arange(len(frame)) * width % update == 0, 5.0, np.nan)
        result = signal(
            frame,
            side,
            "OHLC" if side == 1 else "OLHC",
            runtime,
            stop=np.nan,
            target=np.nan,
            trail=trail,
        )
        assert [f.price for f in result.fills] == [100, 100 + side * exit_distance]
        assert result.metadata["fills_report"]["reason"].tolist() == [
            "entry",
            "stop_loss",
        ]


@pytest.mark.parametrize(
    "runtime,multi", [(r, False) for r in RUNTIMES] + [("rust", True)]
)
@pytest.mark.parametrize("side,low", [(1, 79), (-1, 81)])
@pytest.mark.parametrize("surplus", (False, True))
def test_exact_maintenance_tie_is_independent_of_later_extreme(
    runtime, multi, side, low, surplus
):
    # At 90 or 110 the open loss is 10, MM is 9 or 11. Extending
    # the wick beyond that point must not move the losing boundary.
    required = 20.0 - side
    cash = np.nextafter(required, np.inf) if surplus else required
    costs = dict(COSTS, initial_capital=float(cash), fee_rate=0.0, leverage=8.0)
    prices = tape(((100, low), (low, 100)), side)
    for width in (1, 60, 120):
        result = signal(
            reduced(prices, width),
            side,
            "OLHC" if side == 1 else "OHLC",
            runtime,
            stop=10,
            target=np.nan,
            mm=0.1,
            costs=costs,
            multi=multi,
        )
        assert result.metadata["fills_report"]["reason"].tolist() == [
            "entry",
            "stop_loss" if surplus else "liquidation",
        ]
        assert result.fills[-1].price == 100 - side * 10
        assert result.positions.iloc[-1, 0] == 0
        assert result.equity.iloc[-1] == (cash - 10 if surplus else 0.0)


@pytest.mark.parametrize("clock", (ChronologicalOHLCV1, CloseIngressOHLCV1))
@pytest.mark.parametrize("runtime", ("python", "rust"))
@pytest.mark.parametrize("side,low", [(1, 79), (-1, 81)])
def test_event_oco_checks_maintenance_at_stop(clock, runtime, side, low):
    prices = tape(((100, low), (low, 100)), side)
    for width in (1, 60, 120):
        frame = reduced(prices, width)
        result = event(
            frame,
            width,
            side,
            "OLHC" if side == 1 else "OHLC",
            clock,
            runtime,
            risk=True,
        )
        assert result.liquidated
        assert result.equity.iloc[-1] == 0
        assert result.positions.iloc[-1, 0] == 0
