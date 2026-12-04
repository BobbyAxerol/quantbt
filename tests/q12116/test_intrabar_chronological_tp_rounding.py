"""The stored TP is a limit, not a request to quantize that price again."""
import numpy as np
import pandas as pd
import pytest

from quantbt import AccountConfig, ExecutionContract, IntrabarIntentTape, IntrabarSameBarPolicy
from quantbt.core.execution_contract import TakeProfitGapPolicy
from quantbt.core.intrabar_kernel import run_intrabar_kernel, run_intrabar_session_kernel
from quantbt.core.intrabar_reference import IntrabarLevelMode, run_intrabar_reference
from quantbt.core.intrabar_session import IntrabarSessionTape, SessionExecutionPolicy
from quantbt.core.market_tape import prepare_market_tape


@pytest.mark.parametrize("case,expected_price,expected_equity", [
    ("long", 2201.6, 10001.6),
    ("session", 2201.6, 10001.6),
    ("short", 2201.7, 10003.3),
    ("gap", 2201.6, 10001.6),
])
def test_chronological_tp_keeps_stored_limit_on_decimal_grid(case, expected_price, expected_equity):
    side = -1 if case == "short" else 1
    if case == "short":
        prices = [[2205.] * 4, [2205., 2206., 2201., 2205.]]
    elif case == "gap":
        prices = [[2200.] * 4, [2200., 2201., 2199., 2200.], [2201.65, 2202., 2201., 2201.65]]
    else:
        prices = [[2200.] * 4, [2200., 2202., 2199., 2200.]]
    n = len(prices)
    frame = pd.DataFrame(prices, columns=["open", "high", "low", "close"],
        index=pd.date_range("2024-01-01", periods=n, freq="1h", tz="UTC"))
    contract = ExecutionContract.intrabar_bracket_chronological(
        same_bar_policy=IntrabarSameBarPolicy.OHLC_PATH, close_on_last_bar=False)
    if case == "gap":
        from dataclasses import replace
        contract = replace(contract, take_profit_gap_policy=TakeProfitGapPolicy.OPEN_PRICE_IMPROVEMENT)
    kwargs = dict(tape=prepare_market_tape(data=frame, symbols=["SYNTH"], use_funding=False),
        intent=IntrabarIntentTape.from_arrays(entry_side=[side] + [0] * (n - 1), entry_size=[1.] * n,
            take_profit_value=[2201.65] * n, level_mode=IntrabarLevelMode.ABSOLUTE_PRICE),
        account=AccountConfig(initial_capital=10000., leverage=1., maintenance_ratio=.01),
        contract=contract, tick_size=.1)
    if case == "session":
        kwargs.update(session_policy=SessionExecutionPolicy(), session_tape=IntrabarSessionTape(
            session_id=np.zeros(n, dtype=np.int64), entry_allowed_at_open=np.ones(n, dtype=bool),
            force_flat_at_open=np.zeros(n, dtype=bool)))
    result = (run_intrabar_session_kernel if case == "session" else run_intrabar_kernel)(**kwargs, report_level="audit")
    reference = run_intrabar_reference(**kwargs)
    assert result.fills[-1].price == pytest.approx(expected_price, abs=1e-9)
    assert result.equity.iloc[-1] == pytest.approx(expected_equity, abs=1e-9)
    assert result.fills == reference.fills
    for field in ("equity", "position", "fees", "funding", "event_flags"):
        np.testing.assert_allclose(getattr(result, field), getattr(reference, field), rtol=0., atol=1e-9)


def test_legacy_decimal_target_behavior_is_not_silently_redefined():
    frame = pd.DataFrame([[2200.] * 4, [2200., 2202., 2199., 2200.]],
        columns=["open", "high", "low", "close"],
        index=pd.date_range("2024-01-01", periods=2, freq="1h", tz="UTC"))
    kwargs = dict(tape=prepare_market_tape(data=frame, symbols=["SYNTH"], use_funding=False),
        intent=IntrabarIntentTape.from_arrays(entry_side=[1, 0], entry_size=[1., 1.],
            take_profit_value=[2201.65, 2201.65], level_mode=IntrabarLevelMode.ABSOLUTE_PRICE),
        account=AccountConfig(initial_capital=10000., leverage=1., maintenance_ratio=.01),
        contract=ExecutionContract.intrabar_bracket(same_bar_policy=IntrabarSameBarPolicy.OHLC_PATH,
            close_on_last_bar=False), tick_size=.1)
    actual = run_intrabar_kernel(**kwargs, report_level="audit")
    reference = run_intrabar_reference(**kwargs)
    assert actual.fills[-1].price == reference.fills[-1].price == 2201.5
    assert actual.equity.iloc[-1] == reference.equity.iloc[-1] == 10001.5
