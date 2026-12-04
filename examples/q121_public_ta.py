"""Public lagged-channel/ATR recipe for Q121-16.3, not an edge claim.

No downloader or automatic study runner. The caller owns admitted market data,
availability clocks and, when enabled, an explicit MetaHistoryContext.
"""

from __future__ import annotations

from numbers import Integral, Real

import numpy as np
import pandas as pd

from quantbt import ExecutionContract, QuantBTEndpoint
from quantbt.core.execution_contract import (
    IntrabarSameBarPolicy,
    TakeProfitGapPolicy,
    TrailingUpdatePhase,
)
from quantbt.wfo_execution import WfoExecutionWindow


RECIPE_ID = "q121-public-ta-lagged-channel-atr-v1"
PARAM_RANGES = {
    "channel_bars": (24, 240, 12),
    "stop_atr_mult": (1.0, 4.0, 0.25),
}
ATR_BARS = 14
NOTIONAL_USD = 2_000.0


def _parameters(params):
    if set(params) != set(PARAM_RANGES):
        raise ValueError("P-TA requires channel_bars and stop_atr_mult only")
    channel, stop = params["channel_bars"], params["stop_atr_mult"]
    if (isinstance(channel, bool) or not isinstance(channel, Integral)
            or not 24 <= channel <= 240 or (channel - 24) % 12):
        raise ValueError("channel_bars must be on the 24..240 step-12 grid")
    if (isinstance(stop, bool) or not isinstance(stop, Real)
            or not np.isfinite(stop) or not 1.0 <= stop <= 4.0
            or not np.isclose((stop - 1.0) / 0.25, round((stop - 1.0) / 0.25),
                              rtol=0.0, atol=1e-12)):
        raise ValueError("stop_atr_mult must be on the 1..4 step-0.25 grid")
    return int(channel), float(stop)


def generate(data: pd.DataFrame, params, index=None) -> pd.DataFrame:
    """Generate signal-close intents from the authorized historical prefix.

    This function does not execute orders, inspect positions or fit a model.
    ``index`` is the exact requested window on the caller's UTC bar calendar.
    Market rows after its last bar are never used in an indicator or signal.
    """
    channel, stop_mult = _parameters(params)
    if not isinstance(data, pd.DataFrame):
        raise TypeError("P-TA requires a single-symbol OHLC DataFrame")
    calendar = data.index
    if (not isinstance(calendar, pd.DatetimeIndex) or calendar.tz is None
            or str(calendar.tz) != "UTC" or calendar.hasnans
            or not calendar.is_unique or not calendar.is_monotonic_increasing):
        raise ValueError("P-TA requires an exact, aware, chronological UTC calendar")
    index = calendar if index is None else index
    if (not isinstance(index, pd.DatetimeIndex) or not len(index)
            or index.tz is None or str(index.tz) != "UTC" or index.hasnans
            or not index.is_unique or not index.is_monotonic_increasing
            or len(index.difference(calendar))):
        raise ValueError("P-TA output index must be an exact nonempty market subset")
    columns = ["open", "high", "low", "close"]
    if not set(columns).issubset(data.columns):
        raise ValueError("P-TA requires open, high, low and close")
    prefix = data.loc[:index[-1], columns]
    if (len(prefix) > 1
            and np.any(prefix.index[1:] - prefix.index[:-1] != pd.Timedelta(hours=1))):
        raise ValueError("P-TA requires an admitted contiguous hourly prefix; gaps are not filled")
    prices = prefix.to_numpy(dtype=np.float64)
    if not np.isfinite(prices).all() or np.any(prices <= 0.0):
        raise ValueError("P-TA prefix OHLC must be finite and positive")
    if (np.any(prefix.high < prefix[["open", "close"]].max(axis=1))
            or np.any(prefix.low > prefix[["open", "close"]].min(axis=1))
            or np.any(prefix.high < prefix.low)):
        raise ValueError("P-TA prefix OHLC bounds are inconsistent")

    previous_close = prefix.close.shift(1)
    true_range = pd.concat((prefix.high - prefix.low,
        (prefix.high - previous_close).abs(),
        (prefix.low - previous_close).abs()), axis=1).max(axis=1)
    atr = true_range.rolling(ATR_BARS, min_periods=ATR_BARS).mean()
    if not np.isfinite(atr.iloc[ATR_BARS - 1:]).all():
        raise ValueError("P-TA ATR must be finite once its window is ready")
    upper = prefix.high.rolling(channel, min_periods=channel).max().shift(1)
    lower = prefix.low.rolling(channel, min_periods=channel).min().shift(1)
    # Preload supplies features, not entry instructions outside the requested window.
    prefix = prefix.loc[index]
    atr, upper, lower = atr.loc[index], upper.loc[index], lower.loc[index]
    ready = upper.notna() & lower.notna() & atr.notna() & atr.gt(0.0)
    side = np.select((ready & prefix.close.gt(upper), ready & prefix.close.lt(lower)),
                     (1, -1), default=0).astype(np.int8)
    with np.errstate(over="ignore", invalid="ignore"):
        distance = (stop_mult * atr / prefix.close).where(ready, 0.0).to_numpy()
        take_profit = 2.0 * distance
    if not np.isfinite(distance).all() or not np.isfinite(take_profit).all():
        raise ValueError("P-TA protection distances must be finite")
    invalid = ((side > 0) & (distance >= 1.0)) | ((side < 0) & (take_profit >= 1.0))
    if np.any(invalid):
        from quantbt.core.wfo_failures import NonPositiveExecutionPrice
        row = int(np.flatnonzero(invalid)[0])
        short = side[row] < 0
        value = float(prefix.close.iloc[row])*(1.0-(take_profit[row] if short else distance[row]))
        raise NonPositiveExecutionPrice(value,field="price" if short else "trigger_price",
            order_type="limit" if short else "stop_market",timestamp=prefix.index[row])
    intent = pd.DataFrame({
        "entry_signal": side.astype(np.float64),
        "entry_size": np.abs(side).astype(np.float64),
        "stop_value": distance,
        "take_profit_value": take_profit,
        "exit_long": False,
        "exit_short": False,
    }, index=prefix.index)
    return intent.loc[index].copy()


def strategy(data, params, train_index, test_index, fold):
    """Original shared WFO signature; only the requested intent window is returned."""
    return WfoExecutionWindow("intrabar", test_index,
                              intent=generate(data, params, test_index))


def make_endpoint(mode="off", *, symbol="ETHUSDT", split_mode="2022-01-01T01:00:00Z",
                  trials=128, report_level="minimal"):
    """Build existing Mode-4/causal WFO, with optional off/shadow/active Ridge V1.

    Creating this endpoint neither fetches data nor launches a study. A caller
    enabling meta supplies its own compatible history and explicit replay clock.
    """
    if mode not in {"off", "shadow", "active"}:
        raise ValueError("meta mode must be off, shadow or active")
    if isinstance(trials, bool) or not isinstance(trials, Integral) or trials < 1:
        raise ValueError("trials must be a positive integer")
    contract = ExecutionContract.intrabar_bracket(
        same_bar_policy=IntrabarSameBarPolicy.CONSERVATIVE,
        trailing_update_phase=TrailingUpdatePhase.NEXT_BAR,
        take_profit_gap_policy=TakeProfitGapPolicy.LIMIT_PRICE_CONSERVATIVE,
        close_on_last_bar=False,
    )
    financial = QuantBTEndpoint.intrabar_bracket_rust(
        symbols=[symbol], initial_capital=20_000.0, leverage=1.0,
        maintenance_ratio=0.005, contract_size=1.0, fee_rate=0.0004,
        slippage_bps=0.0, use_funding=False, funding_rate=0.0,
        level_mode="percent_distance", intrabar_sizing_mode="fixed_notional",
        alloc_per_trade=NOTIONAL_USD, qty_step=0.0, min_qty=0.0,
        min_notional=0.0, tick_size=0.0, close_on_last_bar=False,
        execution_contract=contract, report_level=report_level,
    )
    return QuantBTEndpoint.walk_forward(
        strategy_class=strategy, execution_endpoint=financial, target_mode="intrabar",
        split_mode=pd.Timestamp(split_mode), split_frequency="monthly",
        window_mode="rolling", train_window="730D", calendar_contract="exact_v2",
        optimization_mode="mode_4_is_only_robust",
        optimization_schedule="per_fold_causal", fold_boundary_position_policy="carry",
        optuna_trials=int(trials), optuna_early_stopping=None, random_seed=731,
        optimization_config={
            "sampler_config": None,
            "candidate_selection_metric": "is_only_robust",
            "scoring_backend": "endpoint", "scoring_trading_days": 365,
            "use_scalar_trial_scoring": False, "native_prepared_wfo": "off",
            "is_subperiods": 1, "top_is_fraction": 0.10,
            "flat_eps": 0.15, "flat_min_samples": 3, "flat_selector": "medoid",
            "metadata": {"invalid_execution_intent_policy":"prune_nonpositive_price_v1",
                "deterministic_is_shard_reuse":"no_rng_v1"},
            "meta_selection": {
                "mode": mode, "learner": "ridge_origin_sum_v1", "lambda_reg": 10.0,
                "min_matured_origins": 12, "q_hat_floor": -0.10,
                "native_batch_policy": "auto", "label_observer": mode != "off", "full_ranking": True,
            },
        },
    )
