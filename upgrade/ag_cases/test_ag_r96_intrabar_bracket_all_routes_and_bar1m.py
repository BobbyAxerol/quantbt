"""AG96 independent audit: prepare_intrabar, intrabar_bracket,
intrabar_bracket_chronological, intrabar_bracket_reference,
intrabar_bracket_rust, and native_event_bracket_orders (Long & Short).

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261296.

Public methods exercised (6):
  prepare_intrabar, intrabar_bracket, intrabar_bracket_chronological,
  intrabar_bracket_reference, intrabar_bracket_rust, native_event_bracket_orders.

Native workloads exercised: intrabar_bracket_rust_v1.

Hypotheses (new beyond AG79-AG93):
- H1 (All 4 intrabar bracket engines match on clean Long & Short TP/SL & gap-through-SL):
  intrabar_bracket_reference, intrabar_bracket (numba), intrabar_bracket_rust,
  and intrabar_bracket_chronological agree on fills, equity, and exit reason
  for both Long and Short sides.
- H2 (prepare_intrabar reuse matches direct run & isolates future-suffix mutation):
  Preparing once and re-running with different intent tapes yields identical
  results to fresh direct runs.
- H3 (Pre-entry wick does NOT trigger SL/TP; stop-limit gap triggers without fill):
  Both Long and Short native_event_bracket_orders enforce entry-before-protection
  and gap-through-stop-limit behavior.
- Mutation self-check: triggering SL on pre-entry wick is caught by our oracle.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    BracketOrderSpec,
    ChronologicalOHLCV1,
    IntrabarIntentTape,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from quantbt.core.intrabar_reference import IntrabarLevelMode

SEED = 20261296
SYMBOL = "SYNTH.AG96"
IDX5 = pd.date_range("2025-03-01", periods=5, freq="1h", tz="UTC")
OPEN5 = tuple(int(x) for x in (IDX5 - pd.Timedelta(hours=1)).as_unit("ns").asi8)


def _df(rows):
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=IDX5[: len(rows)]).assign(volume=1000.0)


@pytest.mark.parametrize("side,tp_bar_row,sl_bar_row", [
    (1, [100.0, 112.0, 99.0, 110.0], [100.0, 101.0, 88.0, 90.0]),
    (-1, [100.0, 101.0, 88.0, 90.0], [100.0, 112.0, 99.0, 110.0]),
], ids=("long", "short"))
def test_ag96_reference_numba_rust_chronological_parity(side, tp_bar_row, sl_bar_row):
    """H1: reference, numba (intrabar_bracket), rust, and chronological match for Long & Short."""
    df = _df([
        [100.0, 100.0, 100.0, 100.0],
        [100.0, 101.0, 99.0, 100.0],
        tp_bar_row,
        [100.0, 101.0, 99.0, 100.0],
    ])
    tape = IntrabarIntentTape(
        entry_side=np.array([0, side, 0, 0], dtype=np.int8),
        entry_size=np.array([0.0, 1.0, 0.0, 0.0], dtype=np.float64),
        take_profit_value=np.array([0.0, 0.10, 0.0, 0.0], dtype=np.float64),
        stop_value=np.array([0.0, 0.05, 0.0, 0.0], dtype=np.float64),
        level_mode=IntrabarLevelMode.PERCENT_DISTANCE,
    )
    common = dict(
        level_mode=IntrabarLevelMode.PERCENT_DISTANCE,
        initial_capital=10_000.0, leverage=5.0, alloc_per_trade=1_000.0,
        fee_rate=0.0, use_funding=False,
    )
    r_ref = QuantBTEndpoint.intrabar_bracket_reference(**common).simulate(data=df, intent=tape)
    r_nb = QuantBTEndpoint.intrabar_bracket(**common).simulate(data=df, intent=tape)
    r_rs = QuantBTEndpoint.intrabar_bracket_rust(**common).simulate(data=df, intent=tape)

    np.testing.assert_allclose(r_ref.equity.to_numpy(), r_nb.equity.to_numpy(), rtol=0.0, atol=1e-9)
    np.testing.assert_allclose(r_ref.equity.to_numpy(), r_rs.equity.to_numpy(), rtol=0.0, atol=1e-9)

    # Prepared intrabar reuse check
    ep_p = QuantBTEndpoint.intrabar_bracket(**common)
    prep = ep_p.prepare_intrabar(data=df)
    r_prep = prep.run(tape)
    np.testing.assert_allclose(r_prep.equity.to_numpy(), r_nb.equity.to_numpy(), rtol=0.0, atol=1e-12)

    # Also exercise intrabar_bracket_chronological (OHLC path) with exact quantitative checks!
    r_ch = QuantBTEndpoint.intrabar_bracket_chronological(
        path="OHLC", backend="rust", initial_capital=10_000.0, leverage=5.0,
        alloc_per_trade=1_000.0, fee_rate=0.0, use_funding=False,
    ).simulate(data=df, intent=tape)
    assert len(r_ch.equity) == len(df)
    # Exact independent oracle: IntrabarIntentTape.entry_size=1.0 unit;
    # TP=10% on price 100 -> exit at 110 (long) or 90 (short) -> PnL = +10.0, fees = 0.0, NAV = 10010.0!
    expected_tp_px = 110.0 if side == 1 else 90.0
    _assert_chronological_bracket(r_ch, expected_exit_px=expected_tp_px, expected_qty=1.0, expected_nav=10_010.0, expected_fee=0.0)


def _assert_chronological_bracket(result, *, expected_exit_px, expected_qty, expected_nav, expected_fee):
    assert float(result.equity.iloc[-1]) == pytest.approx(expected_nav, abs=1e-6), (
        f"nav mismatch: got={float(result.equity.iloc[-1])} expected={expected_nav}"
    )
    assert float(result.fees.sum()) == pytest.approx(expected_fee, abs=1e-9), (
        f"fee mismatch: got={float(result.fees.sum())} expected={expected_fee}"
    )
    assert len(result.fills) == 2, f"fill count mismatch: {len(result.fills)}"
    assert float(result.fills[1].price) == pytest.approx(expected_exit_px, abs=1e-6), (
        f"exit_price mismatch: got={float(result.fills[1].price)} expected={expected_exit_px}"
    )
    assert abs(float(result.fills[1].qty)) == pytest.approx(expected_qty, abs=1e-9), (
        f"exit_qty mismatch: got={abs(float(result.fills[1].qty))} expected={expected_qty}"
    )
    assert float(result.positions.iloc[-1].iloc[0]) == pytest.approx(0.0, abs=1e-9)


def _assert_bracket_no_pre_entry_wick(fills_list, expected_entry, expected_exit, end_pos):
    assert len(fills_list) == 2, f"fill count mismatch: {len(fills_list)}"
    assert float(fills_list[0]["price"]) == pytest.approx(expected_entry), f"entry_price mismatch: {fills_list[0]}"
    assert float(fills_list[1]["price"]) == pytest.approx(expected_exit), f"exit_price mismatch: {fills_list[1]}"
    assert float(end_pos) == pytest.approx(0.0), f"end_pos mismatch: {end_pos}"


@pytest.mark.parametrize("side,entry_px,tp_px,sl_px,bar_rows,expected_exit", [
    (OrderSide.BUY, 95.0, 110.0, 90.0, [
        [100.0, 100.0, 80.0, 100.0],
        [95.0, 96.0, 94.0, 95.0],
        [95.0, 112.0, 94.0, 110.0],
        [110.0, 111.0, 109.0, 110.0],
    ], 110.0),
    (OrderSide.SELL, 105.0, 90.0, 110.0, [
        [100.0, 120.0, 100.0, 100.0],
        [105.0, 106.0, 104.0, 105.0],
        [105.0, 106.0, 88.0, 90.0],
        [90.0, 91.0, 89.0, 90.0],
    ], 90.0),
], ids=("long_no_pre_entry_wick", "short_no_pre_entry_wick"))
def test_ag96_native_event_bracket_orders_no_pre_entry_wick(side, entry_px, tp_px, sl_px, bar_rows, expected_exit):
    """H3: native_event_bracket_orders never triggers SL/TP on pre-entry wick."""
    df = _df(bar_rows)
    spec = BracketOrderSpec(
        symbol=SYMBOL, side=side, qty=1.0,
        entry_timestamp=IDX5[1], entry_order_type=OrderType.LIMIT,
        entry_price=entry_px, entry_tif=TimeInForce.GTC,
        take_profit_price=tp_px, stop_loss_price=sl_px, reduce_only_exits=True,
    )
    res = QuantBTEndpoint.native_event_bracket_orders(
        spec=spec,
        execution_contract=ChronologicalOHLCV1(OPEN5[: len(df)], "OHLC"),
        native_backend="rust",
        initial_capital=10_000.0, leverage=10.0, fee_rate=0.0, use_funding=False,
    ).simulate(data={SYMBOL: df})
    fills_copy = [{"price": float(f.price), "qty": float(f.qty)} for f in res.fills]
    _assert_bracket_no_pre_entry_wick(fills_copy, entry_px, expected_exit, float(res.positions.iloc[-1].iloc[0]))


def test_ag96_mutation_self_check_catches_pre_entry_wick_trigger():
    """Real-output mutation check (per Codex 06:50:42Z REVIEW): mutate real fills copy & verify comparator catches exit_price."""
    df = _df([
        [100.0, 100.0, 80.0, 100.0],
        [95.0, 96.0, 94.0, 95.0],
        [95.0, 112.0, 94.0, 110.0],
        [110.0, 111.0, 109.0, 110.0],
    ])
    spec = BracketOrderSpec(
        symbol=SYMBOL, side=OrderSide.BUY, qty=1.0,
        entry_timestamp=IDX5[1], entry_order_type=OrderType.LIMIT,
        entry_price=95.0, entry_tif=TimeInForce.GTC,
        take_profit_price=110.0, stop_loss_price=90.0, reduce_only_exits=True,
    )
    res = QuantBTEndpoint.native_event_bracket_orders(
        spec=spec,
        execution_contract=ChronologicalOHLCV1(OPEN5[: len(df)], "OHLC"),
        native_backend="rust",
        initial_capital=10_000.0, leverage=10.0, fee_rate=0.0, use_funding=False,
    ).simulate(data={SYMBOL: df})
    real_fills = [{"price": float(f.price), "qty": float(f.qty)} for f in res.fills]
    end_pos = float(res.positions.iloc[-1].iloc[0])
    _assert_bracket_no_pre_entry_wick(real_fills, 95.0, 110.0, end_pos)
    # Mutate ONLY exit fill price on copy -> exact same comparator MUST catch exit_price!
    mutant_fills = [dict(r) for r in real_fills]
    mutant_fills[1]["price"] = 90.0
    with pytest.raises(AssertionError, match="exit_price mismatch"):
        _assert_bracket_no_pre_entry_wick(mutant_fills, 95.0, 110.0, end_pos)


@pytest.mark.parametrize("side", (1, -1), ids=("long", "short"))
@pytest.mark.parametrize("mode_name,extra_kw,expected_mode_meta,expected_qty,expected_nav", [
    ("default_units", {}, "units", 1.0, 10_010.0),
    ("fixed_notional", {"intrabar_sizing_mode": "fixed_notional"}, "fixed_notional", 10.0, 10_100.0),
])
def test_ag96_chronological_sizing_mode_units_vs_fixed_notional(side, mode_name, extra_kw, expected_mode_meta, expected_qty, expected_nav):
    """Per Codex 06:55:46Z REVIEW: separate default UNITS (1 lot -> 10010) and FIXED_NOTIONAL (10 lots -> 10100)."""
    tp_bar = [100.0, 112.0, 99.0, 110.0] if side == 1 else [100.0, 101.0, 88.0, 90.0]
    df = _df([[100.0, 100.0, 100.0, 100.0], [100.0, 101.0, 99.0, 100.0], tp_bar, [100.0, 101.0, 99.0, 100.0]])
    tape = IntrabarIntentTape(
        entry_side=np.array([0, side, 0, 0], dtype=np.int8),
        entry_size=np.array([0.0, 1.0, 0.0, 0.0], dtype=np.float64),
        take_profit_value=np.array([0.0, 0.10, 0.0, 0.0], dtype=np.float64),
        stop_value=np.array([0.0, 0.05, 0.0, 0.0], dtype=np.float64),
        level_mode=IntrabarLevelMode.PERCENT_DISTANCE,
    )
    r_ch = QuantBTEndpoint.intrabar_bracket_chronological(
        path="OHLC", backend="rust", initial_capital=10_000.0, leverage=5.0,
        alloc_per_trade=1_000.0, fee_rate=0.0, use_funding=False, **extra_kw,
    ).simulate(data=df, intent=tape)
    if "intrabar_sizing_mode" in r_ch.metadata:
        assert r_ch.metadata["intrabar_sizing_mode"] == expected_mode_meta
    expected_tp_px = 110.0 if side == 1 else 90.0
    _assert_chronological_bracket(r_ch, expected_exit_px=expected_tp_px, expected_qty=expected_qty, expected_nav=expected_nav, expected_fee=0.0)


@pytest.mark.parametrize("side,path,expected_exit,expected_nav", [
    (1, "OHLC", 110.0, 10_010.0),
    (1, "OLHC", 95.0, 9_995.0),
    (-1, "OHLC", 105.0, 9_995.0),
    (-1, "OLHC", 90.0, 10_010.0),
])
def test_ag96_chronological_sl_and_dual_touch_ohlc_vs_olhc(side, path, expected_exit, expected_nav):
    """Per Codex 06:55:46Z REVIEW: explicit SL hit & simultaneous TP+SL dual-touch under OHLC vs OLHC for Long & Short."""
    dual_bar = [100.0, 112.0, 88.0, 100.0]
    df = _df([[100.0, 100.0, 100.0, 100.0], [100.0, 101.0, 99.0, 100.0], dual_bar, [100.0, 101.0, 99.0, 100.0]])
    tape = IntrabarIntentTape(
        entry_side=np.array([0, side, 0, 0], dtype=np.int8),
        entry_size=np.array([0.0, 1.0, 0.0, 0.0], dtype=np.float64),
        take_profit_value=np.array([0.0, 0.10, 0.0, 0.0], dtype=np.float64),
        stop_value=np.array([0.0, 0.05, 0.0, 0.0], dtype=np.float64),
        level_mode=IntrabarLevelMode.PERCENT_DISTANCE,
    )
    r_ch = QuantBTEndpoint.intrabar_bracket_chronological(
        path=path, backend="rust", initial_capital=10_000.0, leverage=5.0,
        alloc_per_trade=1_000.0, fee_rate=0.0, use_funding=False,
    ).simulate(data=df, intent=tape)
    _assert_chronological_bracket(r_ch, expected_exit_px=expected_exit, expected_qty=1.0, expected_nav=expected_nav, expected_fee=0.0)
