"""Short quote-floor margin at the admission boundary and quote reuse after rejection."""

from decimal import Decimal

import pytest

from quantbt import OptionPackageIntent, OptionPackageLeg, OrderSide, QuantBTEndpoint
from tests.options.conftest import option_phase3_chain, option_phase3_registry  # noqa: F401

CALL = "BTC-01FEB26-100000-C.DERIBIT"


def _trade(chain, registry, capital, fx, packages):
    return QuantBTEndpoint.options(
        initial_capital=capital,
        reporting_currency="USD",
        initial_balances={"USD": capital},
        conversion_rates={"BTC": fx},
        fee_rate=0.0001,
    ).backtest(chain=chain, instruments=registry, packages=packages)


def _intent(chain, name, **kwargs):
    return OptionPackageIntent(
        timestamp_ns=int(chain.timestamp_ns.min()),
        package_id=name,
        legs=(OptionPackageLeg(instrument_id=CALL, side=OrderSide.SELL, ratio=1.0),),
        **kwargs,
    )


@pytest.mark.parametrize("fx", [50000, 80258, 100000, 123456, 133480, 200000, 800000])
@pytest.mark.parametrize("qty", [1, 3, 10])
@pytest.mark.parametrize("cents", [-1, 0, 1])
def test_short_floor_after_spread_and_premium_fee(
    option_phase3_chain, option_phase3_registry, fx, qty, cents
):
    chain = option_phase3_chain
    # Index 99900 USD, quote-side floor 15%. Premium and fee are in BTC.
    im = max(Decimal("0.15") * 99900, Decimal("0.0205") * fx) * qty
    costs = (Decimal("0.0005") + Decimal("0.020") * Decimal("0.0001")) * fx * qty
    capital = im + costs + Decimal(cents) / 100
    r = _trade(
        chain,
        option_phase3_registry,
        float(capital),
        fx,
        [_intent(chain, "short", quantity=qty)],
    )
    row = r.packages_report.iloc[0]
    assert row.preflight_initial_margin == pytest.approx(float(im), rel=0, abs=1e-9)
    assert row.preflight_equity == pytest.approx(
        float(capital - costs), rel=0, abs=1e-9
    )
    assert row.status == ("filled" if cents >= 0 else "rejected")
    assert len(r.fills_report) == int(cents >= 0)
    if cents < 0:
        assert row.reject_reason == "POST_COST_MARGIN"
    assert r.equity.tolist() == pytest.approx(
        [float(capital - (costs if cents >= 0 else 0))] * 2, rel=0, abs=1e-9
    )


def test_rejected_credit_guard_returns_bid_depth(
    option_phase3_chain, option_phase3_registry
):
    chain = option_phase3_chain
    # Ten lots displayed. Sale credits 19998 USD after fees.
    packages = [
        _intent(chain, str(i), quantity=10, min_credit=v)
        for i, v in enumerate((19998.01, 19998, 1))
    ]
    r = _trade(chain, option_phase3_registry, 500000.0, 100000, packages)
    assert r.packages_report.status.tolist() == ["rejected", "filled", "rejected"]
    assert r.packages_report.iloc[0].reject_reason == "MIN_CREDIT_NOT_MET"
    assert len(r.fills_report) == 1
    assert r.equity.tolist() == pytest.approx([499498.0] * 2, rel=0, abs=1e-9)
