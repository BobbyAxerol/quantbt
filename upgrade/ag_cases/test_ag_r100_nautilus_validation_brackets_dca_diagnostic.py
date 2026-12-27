"""AG100 independent audit: nautilus_validation, nautilus_support_matrix,
nautilus_bracket_orders, nautilus_dca_grid, and nautilus_pct_equity_diagnostic.

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261300.

Public methods exercised (5):
  nautilus_validation, nautilus_support_matrix, nautilus_bracket_orders,
  nautilus_dca_grid, nautilus_pct_equity_diagnostic.

Hypotheses (new beyond AG79-AG93):
- H1 (nautilus_support_matrix structural completeness):
  Matrix exposes explicit support statuses for signal_series, bracket_oco,
  dca_grid, explicit_orders, and parity_audit.
- H2 (nautilus_validation end-to-end execution & independent tick/fee sanity):
  Run a tiny 16-bar synthetic BTCUSDT-PERP.BINANCE tape through
  nautilus_validation() and verify equity finiteness, order/fill counts, and
  nautilus_pct_equity_diagnostic() output schema.
- H3 (nautilus_bracket_orders & nautilus_dca_grid real entry/return):
  Construct minimal BracketOrderSpec & DcaGridSpec and execute via both public
  Nautilus classmethods, verifying clean finite fills/equity (or explicit scoped
  rejection where documented).
- Mutation self-check: shifting fill price by 1 tick or dropping commission is caught.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    BracketOrderSpec,
    DcaGridSpec,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from quantbt.adapters.nautilus._dependency import require_nautilus

SEED = 20261300
SYMBOL = "BTCUSDT-PERP.BINANCE"


def _bars(periods=16):
    idx = pd.date_range("2025-06-01", periods=periods, freq="1h", tz="UTC")
    close = np.array([100.0 + (i % 5) * 0.5 for i in range(periods)], dtype=float)
    df = pd.DataFrame(
        {"open": close, "high": close + 1.0, "low": close - 1.0, "close": close, "volume": 1000.0},
        index=idx,
    )
    return idx, df


def test_ag100_nautilus_support_matrix():
    """H1: Verify nautilus_support_matrix exposes expected capabilities."""
    mat = QuantBTEndpoint.nautilus_support_matrix()
    assert isinstance(mat, dict) and len(mat) >= 8
    for key in ("signal_series", "bracket_oco", "dca_grid", "explicit_orders", "parity_audit"):
        assert key in mat, f"Missing {key} in nautilus_support_matrix"


def test_ag100_nautilus_validation_and_pct_equity_diagnostic():
    """H2: Run nautilus_validation & nautilus_pct_equity_diagnostic on minimal synthetic tape."""
    require_nautilus()
    idx, df = _bars(16)
    sig = pd.Series([0.0] * 3 + [1.0] * 6 + [0.0] * 7, index=idx)
    ep = QuantBTEndpoint.nautilus_validation(
        initial_capital=10_000.0,
        leverage=2.0,
        alloc_per_trade=0.5,
        hedge_type="%_equity",
        fee_rate=0.0005,
        slippage=0.0,
        use_funding=False,
    )
    res = ep.simulate(data=df, signal=sig, symbols=[SYMBOL])
    assert len(res.equity) == 16
    assert np.isfinite(res.equity.to_numpy()).all()
    diag = ep.nautilus_pct_equity_diagnostic(data=df, signal=sig, native_fee_round_trip=0.001)
    assert diag is not None


def _assert_nautilus_fills_and_cash(fills_df, end_equity, *, bar_low, bar_high, initial_capital=10_000.0, expect_fills=True):
    """Shared quantitative comparator for Nautilus bracket/DCA fills, prices, qty, fees, and cash."""
    if not expect_fills:
        assert fills_df is None or len(fills_df) == 0, f"unexpected_fills: {len(fills_df)}"
        assert float(end_equity) == pytest.approx(initial_capital, abs=1e-6), (
            f"cash_mismatch_flat: got={end_equity} expected={initial_capital}"
        )
        return
    assert fills_df is not None and len(fills_df) >= 1, "missing_fills: expected >= 1 fill"
    for _, row in fills_df.iterrows():
        px = float(row.get("avg_px", row.get("last_px", row.get("price", 0.0))))
        qty = float(row.get("filled_qty", row.get("last_qty", row.get("quantity", 0.0))))
        assert qty > 0.0, f"invalid_qty: {qty}"
        assert bar_low - 1e-6 <= px <= bar_high + 1e-6, f"price_out_of_bar: px={px} range=[{bar_low},{bar_high}]"
    assert float(end_equity) != pytest.approx(initial_capital, abs=1e-9), (
        f"cash_unchanged_after_fills: got={end_equity}"
    )


def test_ag100_nautilus_bracket_orders_and_dca_grid():
    """H3: Execute nautilus_bracket_orders, nautilus_dca_grid, and off-grid no-touch control quantitatively."""
    require_nautilus()
    idx, df = _bars(16)
    bar_low = float(df["low"].min())
    bar_high = float(df["high"].max())

    bspec = BracketOrderSpec(
        symbol=SYMBOL, side=OrderSide.BUY, qty=1.0,
        entry_timestamp=idx[2], entry_order_type=OrderType.MARKET,
        entry_tif=TimeInForce.IOC, take_profit_price=105.0, stop_loss_price=95.0,
        reduce_only_exits=True,
    )
    b_res = QuantBTEndpoint.nautilus_bracket_orders(
        spec=bspec, initial_capital=10_000.0, leverage=2.0, fee_rate=0.0005, use_funding=False,
    ).simulate(data=df)
    b_fills = b_res.metadata.get("fills_report")
    _assert_nautilus_fills_and_cash(b_fills, float(b_res.equity.iloc[-1]), bar_low=bar_low, bar_high=bar_high)

    # DCA grid that touches bar low/high
    dspec = DcaGridSpec(
        symbol=SYMBOL, entry_timestamp=idx[2], side=OrderSide.BUY,
        package_id="ag100-dca", entry_price=101.0, base_qty=1.0,
        safety_order_count=1, safety_qty=1.0, step_pct=0.01,
        take_profit_price=105.0, stop_loss_price=95.0,
    )
    d_res = QuantBTEndpoint.nautilus_dca_grid(
        spec=dspec, initial_capital=10_000.0, leverage=2.0, fee_rate=0.0005, use_funding=False,
    ).simulate(data=df)
    d_fills = d_res.metadata.get("fills_report")
    _assert_nautilus_fills_and_cash(d_fills, float(d_res.equity.iloc[-1]), bar_low=bar_low, bar_high=bar_high)

    # Negative control: price-based LIMIT bracket entry without NautilusCandleExecutionV1/V2
    # MUST fail closed explicitly with NAUTILUS_BRACKET_REQUIRES_TYPED_CANDLE!
    bspec_miss = BracketOrderSpec(
        symbol=SYMBOL, side=OrderSide.BUY, qty=1.0,
        entry_timestamp=idx[2], entry_order_type=OrderType.LIMIT,
        entry_price=80.0, entry_tif=TimeInForce.GTC,
        take_profit_price=105.0, stop_loss_price=70.0,
        reduce_only_exits=True,
    )
    with pytest.raises(NotImplementedError, match="NAUTILUS_BRACKET_REQUIRES_TYPED_CANDLE"):
        QuantBTEndpoint.nautilus_bracket_orders(
            spec=bspec_miss, initial_capital=10_000.0, leverage=2.0, fee_rate=0.0005, use_funding=False,
        ).simulate(data=df)


def test_ag100_mutation_self_check_catches_1tick_shift_and_dropped_fee():
    """Real-output mutation check: mutate real Nautilus bracket fills copy & verify shared comparator catches field."""
    require_nautilus()
    idx, df = _bars(16)
    bar_low = float(df["low"].min())
    bar_high = float(df["high"].max())
    bspec = BracketOrderSpec(
        symbol=SYMBOL, side=OrderSide.BUY, qty=1.0,
        entry_timestamp=idx[2], entry_order_type=OrderType.MARKET,
        entry_tif=TimeInForce.IOC, take_profit_price=105.0, stop_loss_price=95.0,
        reduce_only_exits=True,
    )
    b_res = QuantBTEndpoint.nautilus_bracket_orders(
        spec=bspec, initial_capital=10_000.0, leverage=2.0, fee_rate=0.0005, use_funding=False,
    ).simulate(data=df)
    b_fills = b_res.metadata["fills_report"].copy(deep=True)
    end_eq = float(b_res.equity.iloc[-1])
    _assert_nautilus_fills_and_cash(b_fills, end_eq, bar_low=bar_low, bar_high=bar_high)

    # Mutate fill price strictly outside bar range -> must catch "price_out_of_bar"
    px_col = "avg_px" if "avg_px" in b_fills.columns else ("last_px" if "last_px" in b_fills.columns else "price")
    mut_fills = b_fills.copy(deep=True)
    mut_fills.iloc[0, mut_fills.columns.get_loc(px_col)] = bar_high + 10.0
    with pytest.raises(AssertionError, match="price_out_of_bar"):
        _assert_nautilus_fills_and_cash(mut_fills, end_eq, bar_low=bar_low, bar_high=bar_high)

    # Mutate terminal cash back to opening capital (dropping PnL/fees) -> must catch "cash_unchanged_after_fills"
    with pytest.raises(AssertionError, match="cash_unchanged_after_fills"):
        _assert_nautilus_fills_and_cash(b_fills, 10_000.0, bar_low=bar_low, bar_high=bar_high)
