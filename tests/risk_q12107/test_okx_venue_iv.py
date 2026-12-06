"""Calibration oracles for a causal snapshot of OKX option-summary fields."""

from dataclasses import replace
from math import exp, sqrt

import pytest

from quantbt.core.financial_replay import FinancialPrice
from quantbt.options.margin_grid import OkxBlack76OptionV1
from quantbt.options.venue_iv import OkxOptionSummaryQuoteV1, fit_okx_option_summary_iv

YEAR = 31_536_000_000_000_000
FAMILY = "BTC-USD"
SOURCE = "a" * 64


def quote(expiry, moneyness, vol):
    forward = FinancialPrice(100., 0, 0, revision=1, maximum_age_ns=100)
    return OkxOptionSummaryQuoteV1(family=FAMILY, expiry_ns=expiry, strike=100. * exp(moneyness),
                                   forward=forward, mark_vol=replace(forward, value=vol))


def option(strike, expiry):
    forward = FinancialPrice(100., 0, 0, revision=1, maximum_age_ns=100)
    return OkxBlack76OptionV1(instrument=0, strike=strike, expiry_ns=expiry, right="call",
        forward=forward, volatility=replace(forward, value=.1), annual_rate=replace(forward, value=0.),
        mark_revision=1)


def fit(rows):
    return fit_okx_option_summary_iv(rows, family=FAMILY, as_of_ns=0, source_sha256=SOURCE)


def test_venue_iv_interpolates_total_variance_and_ignores_late_revision():
    rows = tuple(quote(tenor * YEAR, x, vol) for tenor, vols in ((1, (.2, .4)), (2, (.3, .5)))
                 for x, vol in zip((-.1, .1), vols))
    surface = fit(rows)
    # At zero log moneyness the slices have total variance .10 and .34.
    calibrated = surface.option(option(100., 3 * YEAR // 2), family=FAMILY)
    assert calibrated.volatility.value == pytest.approx(sqrt(.22 / 1.5))
    assert calibrated.volatility.maximum_age_ns == 100
    future = replace(rows[0], mark_vol=replace(rows[0].mark_vol, value=.8, available_at=1, revision=2))
    assert fit((*rows, future)) == surface
    with pytest.raises(ValueError, match="coverage"):
        surface.option(option(140., YEAR), family=FAMILY)
    with pytest.raises(ValueError, match="qualified"):
        surface.option(option(100., YEAR), family="ETH-USD")


def test_missing_mark_can_use_synchronous_bid_ask_and_crossed_quote_is_rejected():
    node = quote(YEAR, 0., .3)
    bid = replace(node.mark_vol, value=.2)
    ask = replace(node.mark_vol, value=.4)
    without_mark = replace(node, mark_vol=None, bid_vol=bid, ask_vol=ask)
    assert fit((without_mark,)).option(option(100., YEAR), family=FAMILY).volatility.value == pytest.approx(.3)
    with pytest.raises(ValueError, match="crossed"):
        fit((replace(without_mark, bid_vol=ask, ask_vol=bid),))


def test_calibrated_option_drives_black76_grid_consumed_by_native_account():
    from quantbt.options.margin_grid import OkxBlack76ShockV1, okx_black76_stress_frame
    from tests.q12116.test_native_maintenance_price_grid import _simulate

    from .test_venue_account_successor import account_policy, okx_point

    surface = fit((quote(YEAR, 0., .2),))
    calibrated = surface.option(option(100., YEAR), family=FAMILY)

    def builder(anchor, scenarios):
        shocks = tuple(OkxBlack76ShockV1(scenario_id=row.scenario_id, instrument=0,
                                      volatility_shift=.2 if row.scenario_id == 1 else 0.)
                       for row in scenarios)
        return (okx_black76_stress_frame(anchor, scenarios, (calibrated,), shocks),)

    request = account_policy(modeled_grids=builder)
    point = okx_point(_simulate(request))
    assert point.available and point.grid_as_of_ns == 0
    assert point.economic_nav == pytest.approx(84.0688650891884)
    assert point.maintenance_margin > 0.
