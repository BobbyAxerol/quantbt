"""Literal account regressions for the opt-in compiled chronological contract."""
import numpy as np
import pandas as pd
import pytest

from quantbt.core.execution_contract import ExecutionContract, IntrabarSameBarPolicy
from quantbt.core.intrabar_kernel import run_intrabar_kernel
from quantbt.core.intrabar_reference import IntrabarIntentTape, IntrabarLevelMode, run_intrabar_reference
from quantbt.core.market_tape import prepare_market_tape
from quantbt.core.schema import AccountConfig


@pytest.mark.parametrize("sizing,expected_qty,expected_equity", [
    ("pct_equity", .5, 1050.),
    ("risk_per_trade", 1., 1100.),
    ("units", 3., 1046.89624),
])
def test_chronological_compiled_sizing_multiplier_and_actual_costs(sizing, expected_qty, expected_equity):
    frame = pd.DataFrame([[100.] * 4, [100., 101., 99., 100.], [110.] * 4],
        columns=["open", "high", "low", "close"],
        index=pd.date_range("2024-01-01", periods=3, freq="1h", tz="UTC"))
    kwargs = dict(tape=prepare_market_tape(data=frame, symbols=["SYNTH"], use_funding=False),
        intent=IntrabarIntentTape.from_arrays(entry_side=[1, 0, 0], entry_size=[3. if sizing == "units" else 1.] * 3,
            stop_value=[90.] * 3, technical_exit=[False, sizing == "units", False],
            level_mode=IntrabarLevelMode.ABSOLUTE_PRICE),
        account=AccountConfig(initial_capital=1000., leverage=2., maintenance_ratio=.01),
        contract=ExecutionContract.intrabar_bracket_chronological(
            same_bar_policy=IntrabarSameBarPolicy.OLHC_PATH, close_on_last_bar=False),
        contract_size=2. if sizing == "units" else 10., sizing_mode=sizing,
        equity_fraction=.5, risk_fraction=.1,
        fee_rate=.0004 if sizing == "units" else 0.,
        slippage_rate=.01 if sizing == "units" else 0., tick_size=.1)
    actual = run_intrabar_kernel(**kwargs, report_level="audit")
    reference = run_intrabar_reference(**kwargs)
    assert actual.fills[0].qty == pytest.approx(expected_qty)
    assert actual.equity.iloc[-1] == pytest.approx(expected_equity, abs=1e-9)
    for field in ("equity", "position", "average_entry", "active_stop", "active_take_profit",
                  "fees", "funding", "event_flags"):
        np.testing.assert_allclose(getattr(actual, field), getattr(reference, field), rtol=0., atol=1e-9)
    assert actual.fills == reference.fills
    assert not actual.liquidated
    assert actual.metadata["risk_order_policy"] == "chronological_path_v1"
