"""The stored TP is a limit, not a request to quantize that price again."""
import importlib.util

import numpy as np
import pandas as pd
import pytest

from quantbt import AccountConfig, ExecutionContract, IntrabarIntentTape, IntrabarSameBarPolicy, QuantBTEndpoint
from quantbt.contracts.contingent import LevelSpecV1, QuantitySpecV1
from quantbt.contracts.intrabar_multi_tp import IntrabarMultiTpPlanV1, MultiTpTargetV1
from quantbt.contracts.numeric import RoundingMode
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


@pytest.mark.parametrize("backend", ("reference", "numba", "rust"))
@pytest.mark.parametrize("ordered", (False, True))
@pytest.mark.parametrize("edge", (0., -1e-6), ids=("at-tick", "short-of-tick"))
@pytest.mark.parametrize("order", ("short_trailing", "long_trailing", "target_at_open"))
def test_protective_touch_uses_the_declared_decimal_tick_on_minute_candles(backend, ordered, edge, order):
    if backend == "rust" and importlib.util.find_spec("_quantbt_native") is None:
        pytest.skip("quantbt-native is required for Rust intrabar execution")
    if order == "short_trailing":
        bars = [(101.,)*4, (101., 101., 99.8, 100.), (100., 100.1+edge, 99.8, 99.8)]
        side, tick, trailing, stop, target = -1, .1, [1., .1, np.nan], None, None
        expected = ("stop_loss", 100.1, 1000.9) if edge == 0. else (None, None, 1001.2)
    elif order == "long_trailing":
        bars = [(100.2,)*4, (100.2, 100.8, 100.2, 100.5), (100.5, 100.8, 99.9-edge, 100.2)]
        side, tick, trailing, stop, target = 1, .3, [.9, .6, np.nan], None, None
        expected = ("stop_loss", 99.9, 999.7) if edge == 0. else (None, None, 1000.)
    else:
        bars = [(100.,)*4, (100., 100., 99.5, 100.), (100.1+edge, 100.1+edge, 98., 99.)]
        side, tick, trailing, stop, target = 1, .1, None, [99., np.nan, np.nan], [100.1, np.nan, np.nan]
        expected = ("take_profit", 100.1, 1000.1) if edge == 0. else ("stop_loss", 99., 999.)

    frame = pd.DataFrame(bars, columns=["open", "high", "low", "close"],
        index=pd.date_range("2024-01-01", periods=3, freq="min", tz="UTC")).assign(volume=10.)
    level_mode = IntrabarLevelMode.ABSOLUTE_PRICE if trailing is None else IntrabarLevelMode.PRICE_DISTANCE
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[side, 0, 0], entry_size=[1., 0., 0.], stop_value=stop,
        take_profit_value=target, trailing_value=trailing, level_mode=level_mode,
    )
    make_contract = (ExecutionContract.intrabar_bracket_chronological if ordered
                     else ExecutionContract.intrabar_bracket)
    contract = make_contract(same_bar_policy=IntrabarSameBarPolicy.OLHC_PATH, close_on_last_bar=False)
    factory = {"reference": QuantBTEndpoint.intrabar_bracket_reference,
               "numba": QuantBTEndpoint.intrabar_bracket, "rust": QuantBTEndpoint.intrabar_bracket_rust}[backend]
    output = {} if backend == "reference" else {"report_level": "audit"}
    endpoint = factory(execution_contract=contract, level_mode=level_mode, initial_capital=1000.,
                       leverage=1., maintenance_ratio=0., fee_rate=0., slippage_bps=0.,
                       tick_size=tick, use_funding=False, **output)
    result = endpoint.backtest(data=frame, symbols=["SYNTH"], intent=intent)
    reason, price, nav = expected
    detail = result.metadata["fills_report"]
    assert detail["reason"].tolist() == (["entry"] if reason is None else ["entry", reason])
    if price is not None:
        assert result.fills[-1].price == pytest.approx(price, rel=0.0, abs=1e-12)
    assert result.positions.iloc[-1, 0] == (side if reason is None else 0)
    assert result.fees.sum() == 0.
    assert result.equity.iloc[-1] == pytest.approx(nav, rel=0.0, abs=1e-9)


def test_rust_multi_tp_executes_the_exact_decimal_touch_with_residual_inventory():
    if importlib.util.find_spec("_quantbt_native") is None:
        pytest.skip("quantbt-native is required for Rust multi-TP execution")
    frame = pd.DataFrame([(100.,)*4, (100., 100.1, 100., 100.)],
        columns=["open", "high", "low", "close"],
        index=pd.date_range("2024-01-01", periods=2, freq="min", tz="UTC")).assign(volume=10.)
    target = MultiTpTargetV1(LevelSpecV1("distance_ticks", 1), QuantitySpecV1("share", 1, 2), RoundingMode.EXACT)
    intent = IntrabarIntentTape.from_arrays(entry_side=[1, 0], entry_size=[2., 0.],
        stop_value=[99., np.nan], level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
        multi_tp=IntrabarMultiTpPlanV1.for_bars((target,), 2))
    contract = ExecutionContract.intrabar_bracket_chronological(
        same_bar_policy=IntrabarSameBarPolicy.OLHC_PATH, close_on_last_bar=False)
    endpoint = QuantBTEndpoint.intrabar_bracket_rust(
        execution_contract=contract, level_mode=IntrabarLevelMode.ABSOLUTE_PRICE, report_level="audit",
        initial_capital=1000., leverage=1., fee_rate=0., slippage_bps=0., qty_step=1., tick_size=.1,
        use_funding=False,
    )
    result = endpoint.prepare_intrabar(data=frame, symbols=["SYNTH"]).run(intent)
    assert result.metadata["fills_report"]["target_index"].tolist() == [-1, 0]
    assert [fill.qty for fill in result.fills] == [2., 1.]
    assert result.fills[-1].price == pytest.approx(100.1, rel=0.0, abs=1e-12)
    assert result.metadata["multi_tp_terminal"]["remaining_lots"] == result.positions.iloc[-1, 0] == 1
    assert result.equity.iloc[-1] == pytest.approx(1000.1, rel=0.0, abs=1e-9)
