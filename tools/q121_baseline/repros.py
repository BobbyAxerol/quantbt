"""Tiny public-route observations. Known financial gaps are not passing fixes."""

from __future__ import annotations

from decimal import Decimal
import resource
import time

import numpy as np
import pandas as pd

from quantbt import (
    ArbitrageLeg, BasisArbitrageSpec, CarryModel, ContractType,
    FundingArbitrageSpec, HedgePolicy, HedgePolicyKind, PortfolioBacktestEngine,
    QuantBTEndpoint, SizingPolicy, SizingPolicyKind, SpotPerpCashCarrySpec,
    TriangularArbSpec,
)
from quantbt.core.schema import AccountConfig


def portfolio(index, targets, *, highs=None, lows=None, capital=1000, leverage=1,
              funding_rate=0, use_funding=False):
    values = np.asarray(targets, dtype=float)
    if values.ndim == 1:
        values = values[:, None]
    names = [f"S{i}" for i in range(values.shape[1])]
    marks = {name: pd.Series(100., index=index) for name in names}
    def prices(source):
        return {name: pd.Series(100. if source is None else source, index=index) for name in names}
    return PortfolioBacktestEngine(
        datetime_index=index, positions={name: pd.Series(values[:, j], index=index)
                                        for j, name in enumerate(names)},
        closes=marks, highs=prices(highs), lows=prices(lows),
        account=AccountConfig(initial_capital=capital, leverage=leverage),
        backend="native_portfolio", hedge_type="target_units", fee_rate=0,
        use_funding=use_funding, funding_rate=funding_rate,
    ).result


def spec(kind="funding", *, borrow_rate=0.0):
    legs = (ArbitrageLeg("BASE-SPOT", 1.0, role="primary"),
            ArbitrageLeg("BASE-PERP", -1.0, role="hedge", funding_enabled=True))
    cls = FundingArbitrageSpec
    if kind == "spot_short":
        cls = SpotPerpCashCarrySpec
        legs = (ArbitrageLeg("BASE-SPOT", -1.0, role="spot", contract_type=ContractType.SPOT),
                ArbitrageLeg("BASE-PERP", 1.0, role="perp", funding_enabled=True))
    return cls(
        arb_id="Q121_PUBLIC_CONTROL", legs=legs,
        hedge_policy=HedgePolicy(HedgePolicyKind.BASE_QTY_EQUAL, freeze_on_entry=True),
        sizing_policy=SizingPolicy(SizingPolicyKind.TARGET_NOTIONAL_TO_BASE_QTY,
                                   notional=100., reference_symbol="BASE-SPOT"),
        carry_model=CarryModel(kind="funding_and_borrow", borrow_rate=borrow_rate),
    )


def arb_run(model, *, funding=None):
    index = pd.date_range("2024-01-01", periods=4, freq="8h", tz="UTC")
    prices = {leg.symbol: pd.Series(100., index=index) for leg in model.legs}
    endpoint = QuantBTEndpoint.arbitrage(
        arb_type=model.arb_type.value, spec=model, backend="native_vectorized",
        initial_capital=1000., leverage=1., fee_rate=0., use_funding=True,
        funding_rate=0. if funding is None else funding,
    )
    return endpoint.backtest(datetime_index=index, closes=prices, highs=prices, lows=prices,
                             signal=pd.Series([0., 1., 1., 0.], index=index))


def daily_funding():
    daily = pd.date_range("2024-01-01", periods=4, freq="D", tz="UTC")
    hourly = pd.date_range(daily[0], daily[-1], freq="h")
    fine = portfolio(hourly, (hourly >= daily[1]).astype(float), use_funding=True, funding_rate=.01)
    coarse = portfolio(daily, [0, 1, 1, 1], use_funding=True, funding_rate=.01)
    expected = [1000., 1000., 997., 994.]
    observed = coarse.equity.tolist()
    fine_at_daily = fine.equity.reindex(daily).tolist()
    return {"id": "ISS68-DAILY", "issue": 68, "status": "ALREADY_FIXED" if np.allclose(observed, expected, rtol=0, atol=1e-9) and np.allclose(observed, fine_at_daily, rtol=0, atol=1e-9) else "PRESENT",
            "route": "PortfolioBacktestEngine/backend=native_portfolio",
            "expected": {"equity": expected, "funding_total_quote": 6.0},
            "actual": {"equity": observed, "hourly_at_daily": fine_at_daily, "funding_total_quote": float(coarse.funding.sum())},
            "first_divergence": None if np.allclose(observed, expected) else "carried funding at 2024-01-03",
            "limit": "Fixed positions/constant reference price; not arbitrary daily aggregation equivalence."}


def alias_funding():
    model = spec()
    valid = arb_run(model, funding={"BASE-PERP": .01})
    wrong = arb_run(model, funding={"WRONG-ALIAS": .01})
    return {"id": "ISS68-ALIAS", "issue": 68, "status": "PRESENT",
            "route": "QuantBTEndpoint.arbitrage/funding/native_vectorized",
            "expected": {"invalid_alias": "reject before financial execution"},
            "actual": {"invalid_alias_accepted": True, "valid_funding": float(valid.funding.sum()),
                       "wrong_alias_funding": float(wrong.funding.sum()), "valid_equity": valid.equity.tolist(),
                       "wrong_alias_equity": wrong.equity.tolist()},
            "first_divergence": "NativeVectorizedBackend._funding_for_spec defaults absent funding-enabled key to0",
            "limit": "This package adapter observation does not imply every funding route accepts unknown bindings."}


def spot_debt():
    zero = arb_run(spec("spot_short", borrow_rate=0.))
    interest = arb_run(spec("spot_short", borrow_rate=.365))
    return {"id": "ISS69-SPOT-DEBT", "issue": 69, "status": "PRESENT",
            "route": "QuantBTEndpoint.arbitrage/spot_perp_cash_carry/native_vectorized",
            "expected": {"without_borrow_capacity": "reject short spot or require explicit modeled borrowing contract",
                         "illustrative_interest_quote": 100. * .365 * (16 / (365 * 24))},
            "actual": {"spot_short_accepted_without_capacity": True,
                       "positions": interest.positions.to_numpy().tolist(),
                       "borrow0_equity": zero.equity.tolist(), "borrow0365_equity": interest.equity.tolist(),
                       "borrow_rate_changes_equity": not np.array_equal(zero.equity, interest.equity)},
            "first_divergence": "SpotPerpCashCarrySpec lowers to linear target quantities without spot/debt postings",
            "limit": "Illustrative simple ACT/365 interest is an independent example, not a currently supported venue profile."}


def triangle():
    model = TriangularArbSpec(
        arb_id="Q121_TRI", legs=(ArbitrageLeg("AB", 1, base_currency="A", quote_currency="B"),
                                  ArbitrageLeg("BC", 1, base_currency="B", quote_currency="C"),
                                  ArbitrageLeg("CA", 1, base_currency="C", quote_currency="A")),
        hedge_policy=HedgePolicy(HedgePolicyKind.NOTIONAL_NEUTRAL),
        sizing_policy=SizingPolicy(SizingPolicyKind.TARGET_GROSS_NOTIONAL, notional=100),
    )
    try:
        arb_run(model)
    except NotImplementedError as error:
        guard = str(error)
    else:
        raise AssertionError("triangle route changed: reconcile baseline, do not infer currency conservation")
    expected = float(Decimal(100) * Decimal('.99') ** 3)
    return {"id": "ISS70-TRIANGLE", "issue": 70, "status": "PRESENT",
            "route": "QuantBTEndpoint.arbitrage/triangular/native_vectorized",
            "expected": {"ideal_three_conversion_output_quote": expected,
                         "reference_only": True, "assumptions": "fair rates; output fee1%; no rounding"},
            "actual": {"guard": guard, "executable_currency_cycle": False},
            "first_divergence": "QuantBTEndpoint._run_arbitrage schema-only guard before execution",
            "limit": "Guard conformance is not execution/atomicity certification."}


def receipt_drift():
    from quantbt import build_arbitrage_order_plan
    model = BasisArbitrageSpec(
        arb_id="Q121_FIXED_UNITS_PROXY", legs=spec().legs,
        hedge_policy=HedgePolicy(HedgePolicyKind.BASE_QTY_EQUAL, freeze_on_entry=True),
        sizing_policy=spec().sizing_policy,
    )
    index = pd.date_range("2024-01-01", periods=4, freq="D", tz="UTC")
    prices = {leg.symbol: pd.Series(100., index=index) for leg in model.legs}
    plan = build_arbitrage_order_plan(datetime_index=index, spec=model, closes=prices,
                                      signal=pd.Series([0., 1., 1., 1.], index=index))
    actual = plan.target_units.iloc[-1].tolist()
    return {"id": "ISS71A-RECEIPT", "issue": 71, "status": "DOC_GAP",
            "route": "build_arbitrage_order_plan/BasisArbitrageSpec; explicitly not a receipt ledger",
            "expected": {"fixed_one_share_ratio1_then102_underlying_delta": .02},
            "actual": {"fixed_quantity_plan": actual, "reference_delta": float(actual[0] * 1.02 + actual[1]),
                       "receipt_reward_execution_certified": False},
            "first_divergence": "No current generic receipt/debt/reward lifecycle in this linear proxy",
            "limit": "Fixed units are valid policy; original user receipt/sweep convention is not reproduced by this synthetic plan."}


def joint_path():
    index = pd.date_range("2024-01-01", periods=4, freq="h", tz="UTC")
    result = portfolio(index, [[0, 0], [5, -5], [5, -5], [0, 0]],
                       highs=[100, 100, 120, 100], lows=[100, 100, 80, 100], capital=100, leverage=20)
    return {"id": "ISS71B-JOINT", "issue": 71, "status": "PRESENT",
            "route": "PortfolioBacktestEngine/native_portfolio; two distinct symbols sharing identical price path",
            "expected": {"coherent_path_equity": [100.] * 4, "price_pnl": 0.,
                         "independent_extrema_stress_equity": -100., "close_maintenance_quote": 5.},
            "actual": {"equity": result.equity.tolist(), "liquidated": bool(result.liquidated)},
            "first_divergence": "Independent long-low/short-high stress enters liquidation before a coherent joint path",
            "limit": "Declared conservative OHLC convention, not evidence of an observed simultaneous path; basis shocks remain possible."}


def apf_surface():
    known = {name: callable(getattr(QuantBTEndpoint, name, None))
             for name in ("apf", "alpha_portfolio_fit", "arbitrage_support_matrix")}
    returns = np.array([.01, -.02, .03])
    return {"id": "ISS72-APF", "issue": 72, "status": "DOC_GAP",
            "route": "QuantBTEndpoint public API inventory; no APF route assumed",
            "expected": {"equal_return_dependence": 1., "double_capital_double_dollar_pnl": True},
            "actual": {"public_methods": known, "independent_scaled_return_correlation": float(np.corrcoef(returns, returns)[0, 1]),
                       "apf_service_exercised": False},
            "first_divergence": "Existing reports/diagnostics do not certify the proposed APF service",
            "limit": "Issue72 is title-only; this is surface inventory and arithmetic smoke, not APF acceptance."}


CASES = (daily_funding, alias_funding, spot_debt, triangle, receipt_drift, joint_path, apf_surface)


def run() -> dict:
    rows = []
    for function in CASES:
        start = time.perf_counter()
        row = function()
        row["elapsed_seconds"] = time.perf_counter() - start
        row["evidence_axes"] = {"contract_conformance": "BASELINE_OBSERVATION_ONLY",
                                "observed_data_integration": "NOT_RUN", "empirical_model_calibration": "NOT_RUN"}
        rows.append(row)
    return {"schema": "quantbt.q121.issue_observations.v1", "results": rows,
            "market_data": "SYNTHETIC_ONLY", "financial_runtime_changed": False,
            "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024}
