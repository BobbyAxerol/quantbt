"""Public reports and option admission, against hand-ledger controls independent of the engine."""
from decimal import Decimal, localcontext

import pandas as pd
import pytest

from quantbt import OptionPackageIntent, OptionPackageLeg, OrderSide, QuantBTEndpoint
from tests.options.conftest import option_phase3_chain, option_phase3_registry  # noqa: F401
from tests.q12116.test_wfo_completed_report_scope import recorded_wfo


def _observed_day_oracle(equity, days):
    # The legacy reporting profile compares adjacent observed daily closes.
    # The downside sample only includes losses; CAGR uses elapsed calendar time.
    with localcontext() as ctx:
        ctx.prec = 50
        nav = [Decimal(str(v)) for v in equity]
        returns = [b / a - 1 for a, b in zip(nav, nav[1:])]
        mean = sum(returns) / len(returns)
        stdev = (sum((r - mean) ** 2 for r in returns) / (len(returns) - 1)).sqrt()
        losses = [-r for r in returns if r < 0]
        downside = (sum(r * r for r in losses) / len(losses)).sqrt()
        growth = (nav[-1] / nav[0]) ** (Decimal("365.25") / (len(nav) - 1)) - 1
        worst = max(1 - v / max(nav[:i+1]) for i, v in enumerate(nav))
        return {
            "sharpe": float(mean * Decimal(days).sqrt() / stdev),
            "sortino": float(mean * Decimal(days).sqrt() / downside),
            "omega": float(sum(r for r in returns if r > 0) / sum(losses)),
            "cagr_pct": float(100 * growth),
            "max_drawdown_pct": float(100 * worst),
            "calmar": float(growth / worst),
        }


@pytest.mark.parametrize("side", [1, -1])
def test_p0_report_uses_daily_net_returns_not_fill_win_rate(side, capsys):
    idx = pd.date_range("2025-01-01", periods=6, freq="D", tz="UTC")
    prices = [100, 100, 110, 90, 105, 105]
    data = pd.DataFrame({key: prices for key in ("open", "high", "low", "close")},
                        index=idx, dtype=float).assign(volume=10_000.0)
    ep = QuantBTEndpoint.signal_notional(
        backend="native_event", initial_capital=10_000.0, leverage=10.0,
        alloc_per_trade=1_000.0, fee_rate=0.001, slippage_bps=0.0, use_funding=False,
    )
    result = ep.backtest(data=data, signal=pd.Series([0, side, side, side, side, 0], index=idx, dtype=float))
    # Ten units at 100, entry fee 1.00, exit at 105 costs 1.05.
    nav = [10000, 9999, 9999 + side * 100, 9999 - side * 100, 9999 + side * 50, 9997.95 + side * 50]
    assert result.equity.tolist() == pytest.approx(nav, rel=0, abs=1e-9)
    for days, report in [(365, ep.metrics), (365, ep.full_report()), (365, ep.show_metrics()),
                         (252, ep.full_report(trading_days=252)), (252, ep.show_metrics(trading_days=252))]:
        for key, value in _observed_day_oracle(nav, days).items():
            assert report[key] == pytest.approx(value, rel=1e-10, abs=1e-10), key
        # No typed episode witness here. A matching ledger alone cannot supply trade win rate.
        assert report["closed_outcomes_v1"]["status"] == "unavailable"
        assert report["closed_outcomes_v1"]["metrics"] == []
    assert capsys.readouterr().out.strip()


@pytest.mark.parametrize("whole", [True, False])
def test_p0_wfo_episode_roster_is_all_or_unavailable_on_all_report_views(whole, capsys):
    ep, _ = recorded_wfo(whole=whole)
    for report in [ep.metrics, ep.full_report(), ep.show_metrics()]:
        group = report["closed_outcomes_v1"]
        if not whole:
            assert group["status"] == "unavailable"
            assert not group["metrics"]
            continue
        assert group["status"] == "available"
        values = {m["metric_id"].split(".")[-1]: m["value"] for m in group["metrics"]}
        # Partial TP +20, final SL -80, fees 0.4 + 0.088 + 0.288. One losing episode.
        assert values["net_pnl"] == pytest.approx(-60.776)
        assert values["closed_count"] == 1
        assert values["win_rate"] == 0
    assert capsys.readouterr().out.strip()


@pytest.mark.parametrize("capital,accepted", [(2100.20, False), (2100.21, True), (2100.22, True)])
def test_p0_option_entry_fee_moves_initial_margin_by_one_cent(
    option_phase3_chain, option_phase3_registry, capital, accepted
):
    # One BTC call, cost 0.021 BTC, mark 0.0205, BTC/USD 100000.
    # IM 2050. Spread costs 50 and fee costs 0.21 before admission.
    package = OptionPackageIntent(
        timestamp_ns=int(option_phase3_chain["timestamp_ns"].min()), package_id="long", quantity=1.0,
        legs=(OptionPackageLeg(instrument_id="BTC-01FEB26-100000-C.DERIBIT", side=OrderSide.BUY, ratio=1.0),),
    )
    result = QuantBTEndpoint.options(
        initial_capital=capital, reporting_currency="USD", initial_balances={"USD": capital},
        conversion_rates={"BTC": 100_000.0}, fee_rate=0.0001,
    ).backtest(chain=option_phase3_chain, instruments=option_phase3_registry, packages=[package])
    row = result.packages_report.iloc[0]
    assert row["preflight_initial_margin"] == pytest.approx(2050.0)
    assert row["preflight_equity"] == pytest.approx(capital - 50.21, rel=0, abs=1e-9)
    assert row["preflight_available_collateral"] == pytest.approx(capital - 2100.21, abs=1e-9)
    assert row["status"] == ("filled" if accepted else "rejected")
    assert len(result.fills_report) == int(accepted)
    if not accepted:
        assert row["reject_reason"] == "POST_COST_MARGIN"
    assert result.equity.tolist() == pytest.approx(
        [capital - 50.21 if accepted else capital] * 2, rel=0, abs=1e-9
    )


@pytest.mark.parametrize("available,received", [(20, 30), (30, 20), (30, 30)])
def test_p0_ri_payment_requires_both_availability_and_receipt(available, received):
    from quantbt.core.carry import CarryEvent
    from quantbt.diagnostics import AccessPolicy, regime_funding_witness, review_regime_funding_vintage

    source, role = "2" * 64, "diagnostic_development"
    event = CarryEvent(1, "funding_payment", (2,), 10, available, 11, 0, rate="-.006", received_at=received)
    witness = regime_funding_witness(event, source_id=source, role=role)
    access = AccessPolicy("p0-payment", (role,), (witness.manifest_id,), 30, "diagnostic")
    args = dict(source_id=source, estimate=None, final=(event, witness), access=access, max_estimate_age_ns=5)
    before = review_regime_funding_vintage(**args, cutoff_ns=29).data
    assert before["final"]["rate"] is None
    assert before["final"]["reason"] == "SOURCE_NOT_AVAILABLE_AT_CUTOFF"
    at = review_regime_funding_vintage(**args, cutoff_ns=30).data
    assert at["usage"] == "DESCRIPTIVE_ONLY"
    assert at["final"]["rate"] == "-.006"
    assert at["final"]["ready_ns"] == 30
    assert at["estimate"]["status"] == "MISSING"


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("leverage,capital,reason", [
    (1.0, 100.03, "insufficient_initial_margin"),
    (1.0, 100.04, None),
    (25.0, 5.04, "insufficient_maintenance_margin"),
    (25.0, 5.05, None),
])
def test_p0_nautilus_portfolio_admission_after_fee(side, leverage, capital, reason):
    pytest.importorskip("nautilus_trader")
    symbol = "ETHUSDT-PERP.BINANCE"
    idx = pd.date_range("2026-02-01T06:00Z", periods=4, freq="h")
    bars = pd.DataFrame(100.0, columns=["open", "high", "low", "close"], index=idx).assign(volume=1000.0)
    target = pd.DataFrame({symbol: [0.0, float(side), 0.0, 0.0]}, index=idx)
    result = QuantBTEndpoint.portfolio(
        backend="nautilus", sizing="target_units", initial_capital=capital,
        leverage=leverage, maintenance_ratio=0.05, use_funding=False, report_level="full",
    ).simulate(data={symbol: bars}, positions=target)
    # 1 @ 100 costs 0.04 each way. IM permits equality, MM requires strict headroom.
    if reason:
        refusal, = result.metadata["nautilus_order_refusals"]
        assert refusal["reason"] == reason
        assert refusal["timestamp_ns"] == idx[1].value
        assert len(result.fills) == 0
        assert result.equity.tolist() == pytest.approx([capital] * 4)
    else:
        assert len(result.fills) == 2
        assert result.positions.iloc[:, 0].tolist() == [0.0, side, 0.0, 0.0]
        assert result.equity.tolist() == pytest.approx([capital, capital - 0.04, capital - 0.08, capital - 0.08])


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("capital,accepted", [(5300.52, False), (5300.53, True)])
def test_p0_atomic_options_admit_both_or_neither_after_aggregate_fees(
    option_phase3_chain, option_phase3_registry, reverse, capital, accepted
):
    # Either leg alone is affordable. Joint debit = (0.021 + 0.032) * 100000 + 0.53.
    # Mark = (0.0205 + 0.031) * 100000 = 5150. IM equals mark for these two longs.
    symbols = ("BTC-01FEB26-100000-C.DERIBIT", "BTC-01FEB26-110000-P.DERIBIT")
    legs = tuple(OptionPackageLeg(instrument_id=s, side=OrderSide.BUY, ratio=1.0) for s in symbols)
    package = OptionPackageIntent(
        timestamp_ns=int(option_phase3_chain["timestamp_ns"].min()),
        package_id="two_longs", legs=legs[::-1] if reverse else legs,
    )
    result = QuantBTEndpoint.options(
        initial_capital=capital, reporting_currency="USD", initial_balances={"USD": capital},
        conversion_rates={"BTC": 100_000.0}, fee_rate=0.0001,
    ).backtest(chain=option_phase3_chain, instruments=option_phase3_registry, packages=[package])
    row = result.packages_report.iloc[0]
    assert row["atomicity"] == "simulated_atomic_all_or_none"
    assert row["preflight_initial_margin"] == pytest.approx(5150.0)
    assert row["preflight_available_collateral"] == pytest.approx(capital - 5300.53, abs=1e-9)
    if accepted:
        assert sorted(fill.price for fill in result.fills) == pytest.approx([0.021, 0.032])
    else:
        assert row["reject_reason"] == "POST_COST_MARGIN"
        assert len(result.fills) == 0
    assert result.equity.tolist() == pytest.approx([5150.0 if accepted else capital] * 2, rel=0, abs=1e-9)
