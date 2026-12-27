"""Walk every integer price after the entry, including a possible opening gap."""

from dataclasses import replace
from random import Random
import pandas as pd
import pytest
from quantbt import ChronologicalOHLCV1, CloseIngressOHLCV1, OrderSide, QuantBTEndpoint
from .test_intrabar_literal_dual_touch import bracket, COSTS, INDEX, OPENINGS


def visits(bar, path):
    open_px, high_px, low_px, close_px = bar
    yield open_px
    last = open_px
    for px in (
        (high_px, low_px, close_px) if path == "OHLC" else (low_px, high_px, close_px)
    ):
        step = 1 if px >= last else -1
        yield from range(last + step, px + step, step)
        last = px


def expected(rows, path, sign):
    trade = []
    for i, bar in enumerate(rows, 2):
        for px in visits(bar, path):
            relative = (px - 100) * sign
            if not trade and relative <= 0:
                trade.append((i, "entry", px))
            if trade and (relative <= -2 or relative >= 5):
                trade.append((i, "stop_loss" if relative <= -2 else "take_profit", px))
                return trade
    return trade


@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("side", [OrderSide.BUY, OrderSide.SELL])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
def test_two_bar_limit_activation_and_oco_with_gaps(clock, side, path):
    spec = replace(
        bracket(bar=1 if clock is CloseIngressOHLCV1 else 2, waiting_limit=True),
        side=side,
        stop_loss_price=100 - 2 * side.sign,
        take_profit_price=100 + 5 * side.sign,
    )
    for seed in range(12):
        rng = Random(seed + 711)
        low = rng.choice([99, 100, 101])
        high = rng.randint(103, 109)
        gap = (97, 106, 101, 99)[seed % 4]

        def candle(open_px, high_px, low_px, close_px):
            if side is OrderSide.BUY:
                return open_px, high_px, low_px, close_px
            return 200 - open_px, 200 - low_px, 200 - high_px, 200 - close_px

        rows = [
            candle(102, high, low, rng.randint(low, high)),
            candle(gap, 108, 96, rng.randint(97, 107)),
        ]
        frame = pd.DataFrame(
            [candle(102, 102, 102, 102)] * 2 + rows,
            index=INDEX,
            columns=["open", "high", "low", "close"],
            dtype=float,
        ).assign(volume=15.0)
        oracle = expected(rows, path, side.sign)
        for engine in ("python", "rust"):
            api = QuantBTEndpoint.native_event_bracket_orders(
                spec=spec,
                execution_contract=clock(OPENINGS, path),
                native_backend=engine,
                report_level="audit",
                **COSTS,
            )
            result = api.simulate(data=frame)
            assert [
                (INDEX.get_loc(f.timestamp), f.metadata["leg_role"], f.price)
                for f in result.fills
            ] == oracle, (seed, rows, engine)
            entry, exit_ = [x[2] for x in oracle]
            fees = (entry + exit_) * 0.001
            assert result.fees.sum() == pytest.approx(fees)
            assert result.equity.iloc[-1] == pytest.approx(
                1000 + side.sign * (exit_ - entry) - fees
            )
            assert result.positions.iloc[-1, 0] == 0
            actions = result.metadata["chronology_lifecycle_v1"]
            assert (actions.event_name == "cancel").sum() == 1
