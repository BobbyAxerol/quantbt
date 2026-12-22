"""Carry both actual fees through the first TP into the remaining lot's maintenance test."""

from fractions import Fraction as F

import pandas as pd
import pytest

from quantbt import (
    ExecutionContract,
    IntrabarIntentTape,
    IntrabarSameBarPolicy,
    QuantBTEndpoint,
)
from quantbt.contracts.contingent import LevelSpecV1, QuantitySpecV1
from quantbt.contracts.intrabar_multi_tp import IntrabarMultiTpPlanV1, MultiTpTargetV1
from quantbt.contracts.numeric import RoundingMode
from quantbt.core.intrabar_reference import IntrabarLevelMode


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("same_bar", [False, True])
@pytest.mark.parametrize("offset", [-1, 0, 1])
@pytest.mark.parametrize("prepared", [False, True])
def test_partial_take_profit_fee_precedes_residual_maintenance(
    side, same_bar, offset, prepared
):
    tp = 128 + 4 * side
    adverse = 128 - 64 * side
    # Both fee and cash values are exact binary fractions. One ULP below
    # means the smallest representable decrement of the opening capital.
    maintenance = F(adverse, 8)
    paid = F(256 + tp, 1024)
    capital = 64 + maintenance - 4 + paid + F(offset, 2**46)
    assert F(float(capital)) == capital
    survives = capital + 4 - paid - 64 > maintenance
    prices = pd.DataFrame(
        128.0,
        index=pd.date_range("2026-01-01", periods=5, freq="min", tz="UTC"),
        columns=["open", "high", "low", "close"],
    )
    prices["volume"] = 10.0
    prices.iloc[2, 1 if side == 1 else 2] = tp
    prices.iloc[2 if same_bar else 3, 2 if side == 1 else 1] = adverse
    target = MultiTpTargetV1(
        LevelSpecV1("distance_ticks", 4),
        QuantitySpecV1("share", 1, 2),
        RoundingMode.EXACT,
    )
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[side, 0, 0, 0, 0],
        entry_size=[2, 0, 0, 0, 0],
        # The protective stop is one tick beyond the wick. Only maintenance can close the runner.
        stop_value=[adverse - side] + [float("nan")] * 4,
        level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
        multi_tp=IntrabarMultiTpPlanV1.for_bars((target,), 5),
    )
    contract = ExecutionContract.intrabar_bracket_chronological(
        same_bar_policy=IntrabarSameBarPolicy.OHLC_PATH
        if side == 1
        else IntrabarSameBarPolicy.OLHC_PATH,
        close_on_last_bar=False,
    )
    engine = QuantBTEndpoint.intrabar_bracket_rust(
        execution_contract=contract,
        level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
        report_level="audit",
        initial_capital=float(capital),
        leverage=4.0,
        maintenance_ratio=0.125,
        fee_rate=1 / 1024,
        slippage_bps=0.0,
        qty_step=1.0,
        tick_size=1.0,
        use_funding=False,
    )
    args = dict(data=prices, symbols=["A"])
    result = (
        engine.prepare_intrabar(**args).run(intent)
        if prepared
        else engine.simulate(**args, intent=intent)
    )
    assert [(f.qty, f.price) for f in result.fills[:2]] == [(2, 128), (1, tp)]
    assert sum(F(f.fee) for f in result.fills[:2]) == paid
    assert result.positions.iloc[-1, 0] == (side if survives else 0)
    assert result.equity.iloc[-1] == (float(capital + 4 - paid) if survives else 0.0)
    assert len(result.fills) == (2 if survives else 3)
    if not survives:
        assert result.fills[-1].qty == 1
        assert result.fills[-1].price == adverse
