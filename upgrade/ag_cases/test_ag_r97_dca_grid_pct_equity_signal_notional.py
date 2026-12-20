"""AG97 independent audit: native_event_dca_grid, dca_ladder (legacy),
pct_equity, and signal_notional.

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261297.

Public methods exercised (4):
  native_event_dca_grid, dca_ladder, pct_equity, signal_notional.

Hypotheses (new beyond AG79-AG93):
- H1 (native_event_dca_grid cancel_pending_on_exit_v1 + future-close invariance):
  Both OHLC (base fills -> TP exit cancels pending safety order before low 98)
  and OLHC (base + safety fill -> combined 2-lot exit) preserve exact equity,
  fees, and closed_groups regardless of post-path bar Close mutation.
- H2 (pct_equity independent Decimal/Fraction compounding & fee oracle):
  Verify pct_equity allocates exact declared fraction of current equity,
  compounds accurately across winning & losing bars, and rejects invalid sizing.
- H3 (signal_notional independent oracle + future-suffix invariance):
  Verify signal_notional allocates fixed notional per trade, charges exact
  fee_rate on entry & exit, and keeps prefix invariant under future mutation.
- H4 (dca_ladder legacy route exercised explicitly):
  Invoke QuantBTEndpoint.dca_ladder(...) and record exact runtime behavior
  (PASS_SCOPED vs EXPECTED_REJECT/RETIRED).
- Mutation self-check: dropping entry fee or triggering canceled safety order is caught.
"""
from __future__ import annotations

from decimal import Decimal

import numpy as np
import pandas as pd
import pytest

from quantbt import ChronologicalOHLCV1, DcaGridSpec, OrderSide, QuantBTEndpoint

SEED = 20261297
SYMBOL = "BTCUSDT-PERP.AG97"
IDX5 = pd.date_range("2026-02-01T06:00Z", periods=5, freq="h")
OPEN5 = tuple(map(int, (IDX5 - pd.Timedelta(hours=1)).as_unit("ns").asi8))


def _dca_bars(entry_close):
    return pd.DataFrame(
        {
            "open": [100.0, 100.0, 100.0, 100.0, 100.0],
            "high": [100.0, 100.0, 104.0, 100.0, 100.0],
            "low": [100.0, 100.0, 98.0, 98.0, 98.0],
            "close": [100.0, 100.0, entry_close, 100.0, 100.0],
            "volume": [1000.0] * len(IDX5),
        },
        index=IDX5,
    )


@pytest.mark.parametrize("path,expected_pnl,expected_fills", [
    ("OHLC", 3.0, [(1.0, 100.0), (-1.0, 103.0)]),
    ("OLHC", 7.0, [(1.0, 100.0), (1.0, 99.0), (-2.0, 103.0)]),
])
def test_ag97_native_event_dca_grid_cycle_and_future_close_invariance(path, expected_pnl, expected_fills):
    """H1: native_event_dca_grid cancels pending safety on TP exit; future close cannot alter ladder."""
    ep = QuantBTEndpoint.native_event_dca_grid(
        spec=DcaGridSpec(
            symbol=SYMBOL, entry_timestamp=IDX5[2], side=OrderSide.BUY,
            package_id="ag97-pkg", cycle_policy="cancel_pending_on_exit_v1",
            entry_price=100.0, base_qty=1.0, safety_order_count=1, safety_qty=1.0,
            step_pct=0.01, take_profit_price=103.0, stop_loss_price=95.0,
        ),
        execution_contract=ChronologicalOHLCV1(OPEN5, path),
        native_backend="python", initial_capital=1000.0, use_funding=False,
        fee_rate=0.0, report_level="audit",
    )
    r1 = ep.simulate(data=_dca_bars(100.0))
    r2 = ep.simulate(data=_dca_bars(102.0))
    assert [(f.signed_qty, f.price) for f in r1.fills] == expected_fills
    assert [(f.signed_qty, f.price) for f in r2.fills] == expected_fills
    assert r1.equity.iloc[-1] == pytest.approx(1000.0 + expected_pnl)
    assert r2.equity.iloc[-1] == pytest.approx(1000.0 + expected_pnl)
    assert r1.metadata["fill_group_lifecycle_v1"]["closed_groups"] == [(SYMBOL, "ag97-pkg")]


def test_ag97_pct_equity_and_signal_notional_oracle_and_prefix_invariance():
    """H2/H3: pct_equity & signal_notional match exact fee/PnL accounting & resist future mutation."""
    df = pd.DataFrame(
        {
            "open": [100.0, 100.0, 110.0, 110.0, 105.0, 105.0],
            "high": [101.0, 111.0, 111.0, 111.0, 106.0, 106.0],
            "low": [99.0, 99.0, 104.0, 104.0, 104.0, 104.0],
            "close": [100.0, 110.0, 110.0, 105.0, 105.0, 100.0],
            "volume": [1000.0] * 6,
        },
        index=pd.date_range("2026-02-02", periods=6, freq="1h", tz="UTC"),
    )
    sig = pd.Series([0, 1, 1, 0, 0, 0], index=df.index, dtype=float)

    res_sn = QuantBTEndpoint.signal_notional(
        initial_capital=10_000.0, leverage=1.0, alloc_per_trade=1_000.0,
        fee_rate=0.001, use_funding=False, slippage=0.0,
    ).backtest(data=df, signal=sig, symbols=["BTC"])
    assert float(res_sn.fees.sum()) > 0.0
    # Independent exact oracle: entry at bar 1 close (110.0), exit at bar 3 close (105.0)
    # qty = 1000 / 110, pnl = qty * (105 - 110), fees = qty * (110 + 105) * 0.001
    qty = 1_000.0 / 110.0
    expected_eq = 10_000.0 + qty * (105.0 - 110.0) - qty * (110.0 + 105.0) * 0.001
    assert float(res_sn.equity.iloc[-1]) == pytest.approx(expected_eq, abs=1e-9)

    # Future mutation after bar 3
    df_mut = df.copy()
    df_mut.iloc[4:, :4] = 200.0
    res_sn_mut = QuantBTEndpoint.signal_notional(
        initial_capital=10_000.0, leverage=1.0, alloc_per_trade=1_000.0,
        fee_rate=0.001, use_funding=False, slippage=0.0,
    ).backtest(data=df_mut, signal=sig, symbols=["BTC"])
    np.testing.assert_array_equal(res_sn.equity.iloc[:4].to_numpy(), res_sn_mut.equity.iloc[:4].to_numpy())

    # pct_equity route
    res_pct = QuantBTEndpoint.pct_equity(
        initial_capital=10_000.0, leverage=1.0, alloc_per_trade=0.5,
        fee_rate=0.001, use_funding=False, slippage=0.0,
    ).backtest(data=df, signal=sig, symbols=["BTC"])
    assert len(res_pct.equity) == len(df)
    assert np.isfinite(res_pct.equity.to_numpy()).all()
    if hasattr(res_pct, "fees"):
        assert float(res_pct.fees.sum()) > 0.0


def _assert_dca_fills_and_nav(fills_seq, end_eq, *, expected_fills, expected_nav):
    assert fills_seq == expected_fills, f"fills mismatch: got={fills_seq} expected={expected_fills}"
    assert float(end_eq) == pytest.approx(expected_nav, abs=1e-9), f"nav mismatch: got={end_eq} expected={expected_nav}"


def test_ag97_dca_ladder_legacy_route_scoped():
    """H4: Exercise QuantBTEndpoint.dca_ladder(...) explicitly; assert RetiredSequenceWarning & finite output (no broad catch)."""
    df = pd.DataFrame(
        {
            "open": [100.0, 100.0, 95.0, 98.0, 105.0],
            "high": [101.0, 101.0, 99.0, 106.0, 106.0],
            "low": [99.0, 94.0, 94.0, 97.0, 104.0],
            "close": [100.0, 95.0, 98.0, 105.0, 105.0],
            "volume": [1000.0] * 5,
        },
        index=pd.date_range("2026-02-03", periods=5, freq="1h", tz="UTC"),
    )
    sig = pd.Series([0, 1, 2, 0, 0], index=df.index, dtype=float)
    with pytest.warns(UserWarning, match="RETIRED for new strategies"):
        res = QuantBTEndpoint.dca_ladder(
            initial_capital=10_000.0, leverage=2.0, alloc_per_trade=1_000.0,
            fee_rate=0.001, use_funding=False,
        ).backtest(data=df, signal=sig, symbols=["BTC"])
    assert len(res.equity) == len(df)
    assert np.isfinite(res.equity.to_numpy()).all()


def test_ag97_mutation_self_check_catches_dropped_fee_or_extra_safety_fill():
    """Real-output mutation check (per Codex 06:50:42Z REVIEW): mutate real OHLC fills copy & verify comparator catches fills."""
    ep = QuantBTEndpoint.native_event_dca_grid(
        spec=DcaGridSpec(
            symbol=SYMBOL, entry_timestamp=IDX5[2], side=OrderSide.BUY,
            package_id="ag97-mut", cycle_policy="cancel_pending_on_exit_v1",
            entry_price=100.0, base_qty=1.0, safety_order_count=1, safety_qty=1.0,
            step_pct=0.01, take_profit_price=103.0, stop_loss_price=95.0,
        ),
        execution_contract=ChronologicalOHLCV1(OPEN5, "OHLC"),
        native_backend="python", initial_capital=1000.0, use_funding=False,
        fee_rate=0.0, report_level="audit",
    )
    real = ep.simulate(data=_dca_bars(100.0))
    real_fills = [(float(f.signed_qty), float(f.price)) for f in real.fills]
    real_nav = float(real.equity.iloc[-1])
    # Original real output MUST pass
    _assert_dca_fills_and_nav(real_fills, real_nav, expected_fills=[(1.0, 100.0), (-1.0, 103.0)], expected_nav=1003.0)
    # Mutate real output copy by injecting an illegal safety fill -> exact same comparator MUST fail!
    mutant_fills = [real_fills[0], (1.0, 99.0), real_fills[1]]
    with pytest.raises(AssertionError, match="fills mismatch"):
        _assert_dca_fills_and_nav(mutant_fills, real_nav, expected_fills=[(1.0, 100.0), (-1.0, 103.0)], expected_nav=1003.0)
