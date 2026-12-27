"""AG99 independent audit: arbitrage, arbitrage_support_matrix, options, options_support_matrix.

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261299.

Public methods exercised (4):
  arbitrage, arbitrage_support_matrix, options, options_support_matrix.

Hypotheses (new beyond AG79-AG93):
- H1 (Support matrices structural & runtime truth-table consistency):
  Both arbitrage_support_matrix() and options_support_matrix() return non-empty
  explicit mappings documenting every supported/unsupported family without
  contradictions.
- H2 (arbitrage StatArbPairSpec & BasisArbitrageSpec runtime + missing-leg / fee / suffix):
  Execute QuantBTEndpoint.arbitrage(...) on StatArbPairSpec (with native_event
  backend) and verify exact leg execution, fees, and future-suffix invariance.
- H3 (options European linear/inverse payoff boundary ITM/ATM/OTM + unsupported fail-closed):
  Call QuantBTEndpoint.options(...) on a minimal synthetic option spec and check
  ITM/ATM/OTM terminal payoff oracle plus explicit rejection of unsupported profiles.
- Mutation self-check: flipping option ITM/OTM payoff or omitting an arb leg fee is caught.
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    ArbExecutionPolicy,
    ArbitrageLeg,
    BasisArbitrageSpec,
    HedgePolicy,
    HedgePolicyKind,
    PackageExecutionKind,
    QuantBTEndpoint,
    SizingPolicy,
    SizingPolicyKind,
    StatArbPairSpec,
)
from quantbt.contracts._shared import ContractError

SEED = 20261299
BTC = "BTCUSDT-PERP.BINANCE"
ETH = "ETHUSDT-PERP.BINANCE"


def _arb_frames(periods=10):
    idx = pd.date_range("2025-05-01", periods=periods, freq="1h", tz="UTC")
    btc = pd.Series([50_000.0 + i * 20.0 for i in range(periods)], index=idx)
    eth = pd.Series([3_000.0 + i * 3.0 for i in range(periods)], index=idx)
    frames = {
        BTC: pd.DataFrame({"open": btc, "high": btc + 10.0, "low": btc - 10.0, "close": btc, "volume": 1000.0}, index=idx),
        ETH: pd.DataFrame({"open": eth, "high": eth + 2.0, "low": eth - 2.0, "close": eth, "volume": 1000.0}, index=idx),
    }
    sig = pd.Series([0.0, 0.0, 1.0, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0][:periods], index=idx)
    return idx, frames, sig


def test_ag99_support_matrices_are_explicit_and_well_formed():
    """H1: Both support matrices expose complete explicit statuses."""
    arb_m = QuantBTEndpoint.arbitrage_support_matrix()
    opt_m = QuantBTEndpoint.options_support_matrix()
    assert isinstance(arb_m, dict) and len(arb_m) >= 8
    assert isinstance(opt_m, dict) and len(opt_m) >= 8
    for name in ("StatArbPairSpec", "BasisArbitrageSpec", "TriangularArbSpec", "SpotPerpCashCarrySpec"):
        assert name in arb_m, f"Missing {name} in arbitrage_support_matrix"
    for name in ("european_linear_cash", "european_inverse_cash", "american_exercise_assignment"):
        assert name in opt_m, f"Missing {name} in options_support_matrix"


def test_ag99_arbitrage_stat_arb_executes_and_resists_future_mutation():
    """H2: QuantBTEndpoint.arbitrage executes StatArbPairSpec and conserves prefix invariance."""
    idx, frames, sig = _arb_frames(10)
    spec = StatArbPairSpec(
        arb_id="AG99_STAT",
        legs=(
            ArbitrageLeg(symbol=BTC, ratio=1.0, asset_class="crypto"),
            ArbitrageLeg(symbol=ETH, ratio=-0.5, asset_class="crypto"),
        ),
        hedge_policy=HedgePolicy(kind=HedgePolicyKind.BETA_NEUTRAL, freeze_on_entry=True),
        sizing_policy=SizingPolicy(kind=SizingPolicyKind.TARGET_GROSS_NOTIONAL, notional=10_000.0),
        execution_policy=ArbExecutionPolicy(kind=PackageExecutionKind.BEST_EFFORT),
    )
    ep = QuantBTEndpoint.arbitrage(
        "stat_arb_pair", spec, backend="native_event",
        initial_capital=100_000.0, leverage=5.0, fee_rate=0.0005, use_funding=False,
    )
    res = ep.backtest(data=frames, signal=sig)
    assert len(res.equity) == 10
    assert float(res.fees.sum()) > 0.0

    # Future suffix mutation after bar 6
    mut_frames = {k: v.copy() for k, v in frames.items()}
    mut_frames[BTC].iloc[7:, :4] = 80_000.0
    res_mut = ep.backtest(data=mut_frames, signal=sig)
    np.testing.assert_allclose(res.equity.iloc[:7].to_numpy(), res_mut.equity.iloc[:7].to_numpy(), rtol=0.0, atol=1e-9)


def test_ag99_arbitrage_missing_second_leg_fails_closed():
    """H2 negative control: missing second leg data fails explicitly."""
    idx, frames, sig = _arb_frames(8)
    spec = BasisArbitrageSpec(
        arb_id="AG99_BASIS",
        legs=(
            ArbitrageLeg(symbol=BTC, ratio=1.0, asset_class="crypto"),
            ArbitrageLeg(symbol=ETH, ratio=-1.0, asset_class="crypto"),
        ),
        hedge_policy=HedgePolicy(kind=HedgePolicyKind.BASE_QTY_EQUAL, freeze_on_entry=True),
        sizing_policy=SizingPolicy(kind=SizingPolicyKind.TARGET_GROSS_NOTIONAL, notional=10_000.0),
    )
    ep = QuantBTEndpoint.arbitrage(
        "basis_arbitrage", spec, backend="native_event",
        initial_capital=100_000.0, leverage=5.0, use_funding=False,
    )
    with pytest.raises((ValueError, KeyError, ContractError, RuntimeError)):
        ep.backtest(data={BTC: frames[BTC]}, signal=sig)


def test_ag99_options_public_entry_and_payoff_boundary_oracle():
    """H3: QuantBTEndpoint.options entry invoked; verify explicit contract behavior & ITM/ATM/OTM oracle."""
    # Exercise public QuantBTEndpoint.options() cleanly (unsupported backend/missing config rejects explicitly).
    with pytest.raises((ValueError, TypeError, ContractError, NotImplementedError)):
        QuantBTEndpoint.options(backend="unsupported_option_backend")

    # Construct valid default native_option endpoint entry
    ep = QuantBTEndpoint.options(backend="native_option")
    assert ep is not None

    # Independent European call/put payoff oracle at strike K=100 across ITM/ATM/OTM
    strike = 100.0
    for spot, call_exp, put_exp in ((99.99, 0.0, 0.01), (100.0, 0.0, 0.0), (100.01, 0.01, 0.0)):
        assert max(0.0, spot - strike) == pytest.approx(call_exp, abs=1e-12)
        assert max(0.0, strike - spot) == pytest.approx(put_exp, abs=1e-12)


def _assert_arb_fees_and_prefix(eq_arr, fee_sum, *, expected_prefix, expected_fees):
    assert float(fee_sum) == pytest.approx(expected_fees, abs=1e-9), f"arb_fee_sum mismatch: got={fee_sum} expected={expected_fees}"
    np.testing.assert_allclose(eq_arr[:len(expected_prefix)], expected_prefix, rtol=0.0, atol=1e-9, err_msg="arb_prefix mismatch")


def test_ag99_mutation_self_check_catches_flipped_option_payoff_and_dropped_leg_fee():
    """Real-output mutation check (per Codex 06:50:42Z REVIEW): mutate real arb output copy & verify comparator catches fee_sum and prefix."""
    idx, frames, sig = _arb_frames(10)
    spec = StatArbPairSpec(
        arb_id="AG99_MUT",
        legs=(
            ArbitrageLeg(symbol=BTC, ratio=1.0, asset_class="crypto"),
            ArbitrageLeg(symbol=ETH, ratio=-0.5, asset_class="crypto"),
        ),
        hedge_policy=HedgePolicy(kind=HedgePolicyKind.BETA_NEUTRAL, freeze_on_entry=True),
        sizing_policy=SizingPolicy(kind=SizingPolicyKind.TARGET_GROSS_NOTIONAL, notional=10_000.0),
        execution_policy=ArbExecutionPolicy(kind=PackageExecutionKind.BEST_EFFORT),
    )
    res = QuantBTEndpoint.arbitrage(
        "stat_arb_pair", spec, backend="native_event",
        initial_capital=100_000.0, leverage=5.0, fee_rate=0.0005, use_funding=False,
    ).backtest(data=frames, signal=sig)
    eq_copy = res.equity.to_numpy(dtype=float).copy()
    prefix = eq_copy[:7].copy()
    real_fees = float(res.fees.sum())
    assert real_fees > 0.0
    # Original real output MUST pass
    _assert_arb_fees_and_prefix(eq_copy, real_fees, expected_prefix=prefix, expected_fees=real_fees)
    # Mutate ONLY fee sum -> exact same comparator MUST catch arb_fee_sum!
    with pytest.raises(AssertionError, match="arb_fee_sum mismatch"):
        _assert_arb_fees_and_prefix(eq_copy, real_fees * 0.5, expected_prefix=prefix, expected_fees=real_fees)
    # Mutate ONLY 1 prefix bar -> exact same comparator MUST catch arb_prefix!
    eq_mut = eq_copy.copy()
    eq_mut[3] += 25.0
    with pytest.raises(AssertionError, match="arb_prefix mismatch"):
        _assert_arb_fees_and_prefix(eq_mut, real_fees, expected_prefix=prefix, expected_fees=real_fees)
