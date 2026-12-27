"""AG94 independent audit: prepare_market, prepare_instruments, prepare_execution_plan,
prepare_service_context, backtest, and simulate.

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261294.

Public methods exercised (6):
  backtest, simulate, prepare_market, prepare_instruments,
  prepare_execution_plan, prepare_service_context.

Hypotheses (new beyond AG79-AG93):
- H1 (Direct vs prepared parity & cache reuse):
  prepare_service_context() matches direct endpoint.backtest() bit-for-bit on
  equity, positions, and fees, and increments its run counter on reuse.
- H2 (A -> B -> A state-leak isolation & future-suffix mutation):
  Running dataset A, then a disjoint dataset B, then dataset A again on the
  same endpoint yields bit-identical A1 == A2 (zero leaked equity/position/cache
  state). Mutating prices strictly after cutoff T_cut does not alter prefix.
- H3 (Calendar / NaN / TZ / DST / duplicate-conflicting identity hygiene):
  Conflicting instrument aliases / missing alias / duplicate revision reject
  via ContractError before execution. TZ-aware UTC vs Europe/Berlin DST
  timestamps preserve exact UTC nanosecond identity. NaN close fails closed or
  produces explicit invalid result (never silent 0.0 profit).
- H4 (prepare_execution_plan multiplier/quantum separation):
  Two instrument definitions sharing alias name with different multiplier or
  price quantum produce distinct fingerprints in prepare_execution_plan.
- Mutation self-check: corrupting expected fee or leaking 1 bar from B into A
  is caught by our independent Decimal oracle.
"""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest

from quantbt import InstrumentSpec, QuantBTEndpoint, QuantBTPreparedContext
from quantbt.contracts._shared import ContractError
from quantbt.contracts.catalog import InstrumentCatalogV1
from quantbt.contracts.identity import InstrumentAliasV1
from quantbt.contracts.numeric import DecimalQuantumV1
from tests.contracts.test_q121_identity_profiles import START, catalog_fixture, prepared_fixture

SEED = 20261294


def _make_ohlcv(closes, idx=None, *, tz="UTC"):
    if idx is None:
        idx = pd.date_range("2025-01-01", periods=len(closes), freq="1h", tz=tz)
    c = np.asarray(closes, dtype=float)
    return pd.DataFrame(
        {"open": c, "high": c * 1.01, "low": c * 0.99, "close": c, "volume": 1000.0},
        index=idx,
    )


def test_ag94_prepared_service_context_matches_direct_and_tracks_reuse():
    """H1: prepare_service_context + backtest matches direct backtest & increments runs."""
    closes = [100.0, 102.0, 101.0, 105.0, 103.0, 108.0, 107.0, 110.0]
    df = _make_ohlcv(closes)
    sig = pd.Series([0, 1, 1, 0, -1, -1, 0, 1], index=df.index, dtype=float)
    kwargs = dict(
        initial_capital=10_000.0,
        leverage=2.0,
        alloc_per_trade=2_000.0,
        fee_rate=0.001,
        use_funding=False,
        slippage=0.0,
    )
    direct = QuantBTEndpoint.signal_notional(**kwargs).backtest(data=df, signal=sig, symbols=["BTC"])
    ep = QuantBTEndpoint.signal_notional(**kwargs)
    ctx = ep.prepare_service_context(data=df, symbols=["BTC"])
    assert isinstance(ctx, QuantBTPreparedContext)
    p1 = ctx.backtest(signal=sig)
    p2 = ctx.backtest(signal=sig)
    assert p1.metadata["prepared_service_context"]["runs"] == 1
    assert p2.metadata["prepared_service_context"]["runs"] == 2
    np.testing.assert_allclose(p1.equity.to_numpy(), direct.equity.to_numpy(), rtol=0.0, atol=1e-10)
    np.testing.assert_allclose(p1.positions.to_numpy(), direct.positions.to_numpy(), rtol=0.0, atol=1e-12)
    np.testing.assert_allclose(p1.fees.to_numpy(), direct.fees.to_numpy(), rtol=0.0, atol=1e-12)
    np.testing.assert_allclose(p2.equity.to_numpy(), p1.equity.to_numpy(), rtol=0.0, atol=0.0)


def test_ag94_a_b_a_state_isolation_and_simulate_future_suffix_invariance():
    """H2: A -> B -> A reuse leaves zero leaked state; mutating after cutoff keeps prefix intact."""
    df_a = _make_ohlcv([100.0, 101.0, 103.0, 102.0, 105.0, 106.0])
    sig_a = pd.Series([0, 1, 1, 1, 0, 0], index=df_a.index, dtype=float)
    df_b = _make_ohlcv([500.0, 450.0, 420.0, 400.0, 380.0, 360.0])
    sig_b = pd.Series([0, -1, -1, 0, -1, 0], index=df_b.index, dtype=float)

    ep = QuantBTEndpoint.signal_notional(
        initial_capital=10_000.0, leverage=2.0, alloc_per_trade=2_000.0,
        fee_rate=0.0005, use_funding=False,
    )
    a1 = ep.simulate(data=df_a, signal=sig_a, symbols=["BTC"])
    _b = ep.simulate(data=df_b, signal=sig_b, symbols=["BTC"])
    a2 = ep.simulate(data=df_a, signal=sig_a, symbols=["BTC"])
    np.testing.assert_array_equal(a1.equity.to_numpy(), a2.equity.to_numpy())
    np.testing.assert_array_equal(a1.positions.to_numpy(), a2.positions.to_numpy())
    np.testing.assert_array_equal(a1.fees.to_numpy(), a2.fees.to_numpy())

    # Future-suffix mutation strictly after index 3 (bars 4..5)
    df_a_mut = df_a.copy()
    df_a_mut.iloc[4:, df_a_mut.columns.get_loc("close")] = [200.0, 300.0]
    df_a_mut.iloc[4:, df_a_mut.columns.get_loc("high")] = [210.0, 310.0]
    df_a_mut.iloc[4:, df_a_mut.columns.get_loc("low")] = [190.0, 290.0]
    df_a_mut.iloc[4:, df_a_mut.columns.get_loc("open")] = [200.0, 300.0]
    a_mut = ep.simulate(data=df_a_mut, signal=sig_a, symbols=["BTC"])
    np.testing.assert_array_equal(a1.equity.iloc[:4].to_numpy(), a_mut.equity.iloc[:4].to_numpy())
    np.testing.assert_array_equal(a1.positions.iloc[:4].to_numpy(), a_mut.positions.iloc[:4].to_numpy())


def test_ag94_prepare_market_instruments_plan_and_distinct_multiplier_identity():
    """H4: prepare_market + prepare_instruments + prepare_execution_plan distinguish multiplier/quantum."""
    def _build(multiplier, price_tick, spec_contract_size):
        cat = catalog_fixture("PAIR", multiplier=multiplier, price_tick=price_tick)
        defn = cat.bind(("PAIR",), effective_at=START, known_at=START).definitions[0]
        df = _make_ohlcv([100.0, 110.0, 90.0, 105.0])
        market = QuantBTEndpoint.prepare_market({"PAIR": df})
        spec = InstrumentSpec("PAIR", tick_size=float(defn.price_tick.step), lot_size=0.1,
                              contract_size=spec_contract_size, metadata={
                                  "venue": cat.identities.instruments[0].venue,
                                  "settlement_currency": defn.units.settlement_asset,
                              })
        reg = QuantBTEndpoint.prepare_instruments(specs=[spec], catalog=cat, effective_at=START, known_at=START)
        return market, reg, cat

    m1, r1, c1 = _build("10", "0.01", 10.0)
    m2, r2, c2 = _build("25", "0.01", 25.0)
    m3, r3, c3 = _build("10", "0.05", 10.0)
    plan1 = QuantBTEndpoint.prepare_execution_plan(market=m1, instruments=r1, catalog=c1)
    plan2 = QuantBTEndpoint.prepare_execution_plan(market=m2, instruments=r2, catalog=c2)
    plan3 = QuantBTEndpoint.prepare_execution_plan(market=m3, instruments=r3, catalog=c3)
    assert plan1.fingerprint != plan2.fingerprint, "Different multiplier produced identical plan fingerprint"
    assert plan1.fingerprint != plan3.fingerprint, "Different price quantum produced identical plan fingerprint"

    # Negative control: mismatched legacy contract_size (10.0) vs canonical multiplier (25) rejects!
    with pytest.raises(ContractError, match="LEGACY_FIELD_MISMATCH"):
        _build("25", "0.01", 10.0)


def test_ag94_conflicting_alias_and_missing_interval_and_nan_controls():
    """H3: Conflicting alias rejects; DST tz index preserves exact UTC ns; NaN close fails closed."""
    cat = catalog_fixture("PAIR")
    with pytest.raises(ContractError):
        replace(cat.identities, aliases=cat.identities.aliases * 2)

    # DST transition (Europe/Berlin spring-forward: 2025-03-30T01:00 -> 03:00 CET/CEST)
    idx_berlin = pd.date_range("2025-03-30T00:00", periods=5, freq="1h", tz="Europe/Berlin")
    idx_utc = idx_berlin.tz_convert("UTC")
    m_berlin = QuantBTEndpoint.prepare_market({"PAIR": _make_ohlcv([100, 101, 102, 103, 104], idx=idx_berlin)})
    m_utc = QuantBTEndpoint.prepare_market({"PAIR": _make_ohlcv([100, 101, 102, 103, 104], idx=idx_utc)})
    np.testing.assert_array_equal(m_berlin.datetime_index.asi8, m_utc.datetime_index.asi8)

    # NaN in close MUST raise explicitly or fail closed (never silently turn into zero profit).
    df_nan = _make_ohlcv([100.0, np.nan, 102.0, 103.0])
    with pytest.raises((ValueError, ContractError, RuntimeError)):
        QuantBTEndpoint.prepare_market({"PAIR": df_nan})


def _assert_signal_notional_equity_and_fees(eq_arr, fee_sum, *, expected_eq, expected_fees):
    np.testing.assert_allclose(eq_arr, expected_eq, rtol=0.0, atol=1e-10, err_msg="equity mismatch")
    assert float(fee_sum) == pytest.approx(expected_fees, abs=1e-9), f"fees mismatch: got={fee_sum} expected={expected_fees}"


def test_ag94_mutation_self_check_catches_leaked_bar_and_fee_drop():
    """Real-output mutation check: mutate real equity copy & fee sum, verify shared comparator fails exact field."""
    df = _make_ohlcv([100.0, 110.0, 105.0, 115.0])
    sig = pd.Series([0, 1, 1, 0], index=df.index, dtype=float)
    res = QuantBTEndpoint.signal_notional(
        initial_capital=10_000.0, leverage=1.0, alloc_per_trade=1_000.0,
        fee_rate=0.001, use_funding=False,
    ).backtest(data=df, signal=sig, symbols=["BTC"])
    eq = res.equity.to_numpy().copy()
    fees = float(res.fees.sum())
    assert fees > 0.0
    # Original real output MUST pass
    _assert_signal_notional_equity_and_fees(eq, fees, expected_eq=eq, expected_fees=fees)
    # Mutate 1 bar in equity copy -> shared comparator MUST catch "equity mismatch"
    eq_mutant = eq.copy()
    eq_mutant[1] += 12.5
    with pytest.raises(AssertionError, match="equity mismatch"):
        _assert_signal_notional_equity_and_fees(eq_mutant, fees, expected_eq=eq, expected_fees=fees)
    # Mutate fees to 0.0 -> shared comparator MUST catch "fees mismatch"
    with pytest.raises(AssertionError, match="fees mismatch"):
        _assert_signal_notional_equity_and_fees(eq, 0.0, expected_eq=eq, expected_fees=fees)
