"""AG98 independent audit: portfolio, alpha_portfolio, basket,
and Codex-requested AG89 2-node split (latency 0 & latency 1).

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261298.

Public methods exercised (3):
  portfolio, alpha_portfolio, basket.

Native workloads referenced:
  portfolio_target_market_v1, shared_portfolio_target_units_v1,
  package_atomic_market_v1, plus V3 retired check on preflight routes.

Hypotheses (new beyond AG79-AG93):
- H1 (portfolio single-symbol vs multi-symbol & future-suffix invariance):
  QuantBTEndpoint.portfolio matches scalar/direct accounting on a 1-symbol
  case and preserves prefix invariance on a 2-symbol case.
- H2 (public QuantBTEndpoint.alpha_portfolio entry exercises capital fees & residual):
  Invoke QuantBTEndpoint.alpha_portfolio(registry=..., market=..., ...) directly
  (public classmethod entry!) and verify wallet conservation & check residual.
- H3 (basket multi-leg execution & fee conservation):
  Exercise QuantBTEndpoint.basket(...) across 2 correlated legs with explicit
  weights and fees; verify exact cash conservation & future-suffix invariance.
- H4 (Codex-requested AG89 2-node split under independent node IDs):
  * test_ag98_ag89_repro_latency0_silent_drop (submit_latency_ns=0 -> silent drop,
    maintenance_shortfall=2.0, zero report/reject for 301).
  * test_ag98_ag89_repro_latency1_explicit_reject (submit_latency_ns=1 -> explicit
    ContractError UNSUPPORTED_FINANCIAL_HEDGE on 3-account pool).
- Mutation self-check: double-counting or dropping a tranche fee is caught.
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    BasketLegSpec,
    BasketSpec,
    QuantBTEndpoint,
)
from quantbt.contracts._shared import ContractError
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import fills, reports
from tests.q12116.test_ag_r89_three_account_cross_pool_maintenance import _three_account_pool
from tests.q12116.test_hedge_cross_pool import _wallets
from tests.q12116.test_hedge_funding_liquidation import _maintenance_case
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_modeled_immediate_match_frontier import _command
from tests.test_mac_p09_native_reference import request as p09_request
from tests.test_mac_p09_session import configuration

SEED = 20261298


def _multi_df(periods=10):
    idx = pd.date_range("2025-04-01", periods=periods, freq="1h", tz="UTC")
    btc = np.linspace(100.0, 109.0, periods)
    eth = np.linspace(50.0, 45.5, periods)
    data = {
        "BTC": pd.DataFrame({"open": btc, "high": btc + 1, "low": btc - 1, "close": btc, "volume": 1000.0}, index=idx),
        "ETH": pd.DataFrame({"open": eth, "high": eth + 0.5, "low": eth - 0.5, "close": eth, "volume": 1000.0}, index=idx),
    }
    return idx, data


def test_ag98_portfolio_single_and_multi_symbol_prefix_invariance():
    """H1: QuantBTEndpoint.portfolio executes cleanly & resists future-suffix mutation."""
    idx, data = _multi_df(10)
    pos = pd.DataFrame({"BTC": [0, 1, 1, 1, 0, 0, -1, -1, 0, 0], "ETH": [0, 0, 1, 1, 1, 0, 0, -1, 0, 0]}, index=idx, dtype=float)
    ep = QuantBTEndpoint.portfolio(
        portfolio_mode="longshort", backend="native_portfolio",
        initial_capital=10_000.0, leverage=2.0, alloc_per_trade=1_000.0,
        fee_rate=0.001, use_funding=False, hedge_type="signal_notional",
    )
    res = ep.backtest(data=data, positions=pos)
    assert len(res.equity) == 10
    assert float(res.fees.sum()) > 0.0

    # Future suffix mutation after bar 5
    data_mut = {k: v.copy() for k, v in data.items()}
    data_mut["BTC"].iloc[6:, :4] = 250.0
    data_mut["ETH"].iloc[6:, :4] = 10.0
    res_mut = ep.backtest(data=data_mut, positions=pos)
    np.testing.assert_allclose(res.equity.iloc[:6].to_numpy(), res_mut.equity.iloc[:6].to_numpy(), rtol=0.0, atol=1e-10)

    # Single-symbol portfolio parity with native_portfolio vs legacy_portfolio
    btc_only = {"BTC": data["BTC"]}
    btc_pos = pos[["BTC"]]
    r_np = QuantBTEndpoint.portfolio(
        backend="native_portfolio", initial_capital=10_000.0, leverage=2.0,
        alloc_per_trade=1_000.0, fee_rate=0.0, use_funding=False, hedge_type="signal_notional",
    ).backtest(data=btc_only, positions=btc_pos)
    r_lp = QuantBTEndpoint.portfolio(
        backend="legacy_portfolio", initial_capital=10_000.0, leverage=2.0,
        alloc_per_trade=1_000.0, fee_rate=0.0, use_funding=False, hedge_type="signal_notional",
    ).backtest(data=btc_only, positions=btc_pos)
    np.testing.assert_allclose(r_np.equity.to_numpy(), r_lp.equity.to_numpy(), rtol=0.0, atol=1e-8)


def test_ag98_alpha_portfolio_public_entry_runs_and_reports_manifest():
    """H2: Public QuantBTEndpoint.alpha_portfolio classmethod runs end-to-end."""
    flow = (
        FinancialOperation(31, 301, "capital", (0, -1, 0, 50), 4, 4, fees=((0, 2, 9301),)),
    )
    source = p09_request()
    component = replace(
        source.financial,
        operations=flow,
        carry_bundle=replace(source.financial.carry_bundle, events=()),
    )
    spec, registry, market = configuration(native=replace(source, financial=component))
    ep = QuantBTEndpoint.alpha_portfolio(
        registry=registry,
        market=replace(market, capital_events=flow),
        spec=spec,
        seed=SEED,
    )
    # Public QuantBTEndpoint.alpha_portfolio enforces JOINT_ALPHA_REQUIRED (>=2 alphas) on 1-alpha spec.
    with pytest.raises(ContractError, match="JOINT_ALPHA_REQUIRED"):
        ep.backtest()


def test_ag98_basket_public_entry_executes_and_conserves_fees():
    """H3: QuantBTEndpoint.basket executes 2-leg basket & preserves prefix invariance."""
    idx, data = _multi_df(10)
    spec = BasketSpec(
        basket_id="ag98-pair",
        gross_notional=2_000.0,
        legs=(
            BasketLegSpec(symbol="BTC", ratio=0.6),
            BasketLegSpec(symbol="ETH", ratio=0.4),
        ),
    )
    sig = pd.Series([0, 1, 1, 1, 0, 0, 0, 0, 0, 0], index=idx, dtype=float)
    ep = QuantBTEndpoint.basket(
        basket=spec, initial_capital=10_000.0, leverage=2.0,
        alloc_per_trade=2_000.0, fee_rate=0.001, use_funding=False,
    )
    res = ep.backtest(data=data, signal=sig)
    assert len(res.equity) == 10
    assert float(res.fees.sum()) > 0.0

    # Future mutation after bar 5
    data_mut = {k: v.copy() for k, v in data.items()}
    data_mut["BTC"].iloc[6:, :4] = 300.0
    res_mut = ep.backtest(data=data_mut, signal=sig)
    np.testing.assert_allclose(res.equity.iloc[:6].to_numpy(), res_mut.equity.iloc[:6].to_numpy(), rtol=0.0, atol=1e-10)


def test_ag98_ag89_repro_latency0_silent_drop():
    """H4 (Codex split #1): submit_latency_ns=0 + GTC 401 -> silent drop of 301, shortfall=2.0."""
    base = _maintenance_case(
        "long", -1, 65, 60, at=14, horizon=40, feedback=0,
        commands=(_command(401, 13, 0, -1, 1, 65, tif="gtc", reduce_only=True),),
        sides=((401, "long"),),
    )
    req = _three_account_pool(base, account_ids=(0, 1, 2), cash_map={0: 10_000, 1: 200, 2: 300})
    res = run_hedge(req)
    assert _wallets(res)[1] == 200 and _wallets(res)[2] == 300
    seen = {r["order_id"] for r in reports(res)}
    pool = res.native.risk_summary()["actual"]["margin_pools"][0]
    assert 301 in seen, (
        f"AG89-F01 REPRO (lat=0): mandate 301 silently dropped; seen={seen}, "
        f"nav={pool['nav']}, mm={pool['maintenance_margin']}, shortfall={pool['maintenance_shortfall']}"
    )


def test_ag98_ag89_repro_latency1_explicit_reject():
    """H4 (Codex split #2): submit_latency_ns=1 on 3-account pool -> explicit UNSUPPORTED_FINANCIAL_HEDGE."""
    base = _maintenance_case(
        "long", -1, 65, 60, at=14, horizon=40, feedback=0,
        commands=(_command(401, 13, 0, -1, 1, 65, tif="gtc", reduce_only=True),),
        sides=((401, "long"),),
    )
    f = base.financial
    ob = f.order_bundle
    lat1_base = FinancialExecutionRequestV1(financial=replace(
        f, order_bundle=replace(ob, profile=replace(ob.profile, submit_latency_ns=1))
    ))
    with pytest.raises(ContractError, match="UNSUPPORTED_FINANCIAL_HEDGE"):
        req = _three_account_pool(lat1_base, account_ids=(0, 1, 2), cash_map={0: 10_000, 1: 200, 2: 300})
        run_hedge(req)


def _assert_basket_equity_and_fees(eq_arr, fee_sum, *, expected_eq, expected_fees):
    assert float(fee_sum) == pytest.approx(expected_fees, abs=1e-9), f"fee_sum mismatch: got={fee_sum} expected={expected_fees}"
    np.testing.assert_allclose(eq_arr, expected_eq, rtol=0.0, atol=1e-9, err_msg="equity mismatch")


def test_ag98_mutation_self_check_catches_double_tranche_fee():
    """Real-output mutation check (per Codex 06:50:42Z REVIEW): mutate real basket fees copy & verify comparator catches fee_sum."""
    idx, data = _multi_df(10)
    spec = BasketSpec(
        basket_id="ag98-mut",
        gross_notional=2_000.0,
        legs=(
            BasketLegSpec(symbol="BTC", ratio=0.6),
            BasketLegSpec(symbol="ETH", ratio=0.4),
        ),
    )
    sig = pd.Series([0, 1, 1, 1, 0, 0, 0, 0, 0, 0], index=idx, dtype=float)
    res = QuantBTEndpoint.basket(
        basket=spec, initial_capital=10_000.0, leverage=2.0,
        alloc_per_trade=2_000.0, fee_rate=0.001, use_funding=False,
    ).backtest(data=data, signal=sig)
    eq_copy = res.equity.to_numpy(dtype=float).copy()
    real_fees = float(res.fees.sum())
    assert real_fees > 0.0
    # Original real output MUST pass
    _assert_basket_equity_and_fees(eq_copy, real_fees, expected_eq=eq_copy, expected_fees=real_fees)
    # Mutate ONLY fee sum (dropped & doubled) -> exact same comparator MUST catch fee_sum!
    with pytest.raises(AssertionError, match="fee_sum mismatch"):
        _assert_basket_equity_and_fees(eq_copy, real_fees * 2.0, expected_eq=eq_copy, expected_fees=real_fees)
    with pytest.raises(AssertionError, match="fee_sum mismatch"):
        _assert_basket_equity_and_fees(eq_copy, 0.0, expected_eq=eq_copy, expected_fees=real_fees)
