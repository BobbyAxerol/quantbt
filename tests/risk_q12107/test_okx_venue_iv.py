"""Calibration oracles for a causal snapshot of OKX option-summary fields."""

from dataclasses import replace
from math import erf, exp, sqrt

import pytest

from quantbt.core.financial_replay import FinancialPrice
from quantbt.options.margin_grid import OkxBlack76OptionV1
from quantbt.options.venue_iv import (
    OkxOptionSummaryQuoteV1,
    compare_okx_option_summary_iv,
    fit_okx_option_summary_iv,
)

YEAR = 31_536_000_000_000_000
FAMILY = "BTC-USD"
SOURCE = "a" * 64
REFERENCE = "b" * 64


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


def compare(training, held_out, *, as_of_ns=0, **kwargs):
    return compare_okx_option_summary_iv(
        training, held_out, family=FAMILY, as_of_ns=as_of_ns,
        fit_source_sha256=SOURCE, reference_source_sha256=REFERENCE, **kwargs,
    )


def test_held_out_comparison_scores_interpolation_at_unseen_strike_and_expiry():
    training = tuple(quote(tenor * YEAR, x, vol) for tenor, vols in ((1, (.2, .4)), (2, (.3, .5)))
                     for x, vol in zip((-.1, .1), vols))
    held_out = (quote(YEAR, 0., .32), quote(3 * YEAR // 2, 0., .4))
    receipt = compare(training, held_out)
    expected = (sqrt(.10), sqrt(.22 / 1.5))
    assert [row.fitted_vol for row in receipt.residuals] == pytest.approx(expected)
    assert receipt.mean_absolute_error == pytest.approx(sum(
        abs(value - row.mark_vol.value) for value, row in zip(expected, held_out)
    ) / 2)
    assert receipt.maximum_absolute_error == pytest.approx(.4 - expected[1])
    assert receipt.fit_source_sha256 == SOURCE and receipt.reference_source_sha256 == REFERENCE
    assert compare(tuple(reversed(training)), tuple(reversed(held_out))) == receipt
    revised = replace(held_out[1], mark_vol=replace(held_out[1].mark_vol, value=.42))
    changed = compare(training, (held_out[0], revised))
    assert changed.fit_policy_sha256 == receipt.fit_policy_sha256
    assert changed.comparison_sha256 != receipt.comparison_sha256


def test_held_out_comparison_rejects_overlap_stale_future_or_outside_coverage():
    training = (quote(YEAR, -.1, .2), quote(YEAR, .1, .4))
    node = quote(YEAR, 0., .32)
    with pytest.raises(ValueError, match="also appears in training"):
        compare(training, (training[0],))
    with pytest.raises(ValueError, match="duplicate"):
        compare(training, (node, node))
    with pytest.raises(ValueError, match="coverage"):
        compare(training, (quote(YEAR, .2, .4),))
    with pytest.raises(ValueError, match="at cutoff"):
        compare(training, (replace(node, mark_vol=replace(node.mark_vol, available_at=1)),))
    with pytest.raises(ValueError, match="at cutoff"):
        compare(training, (replace(node, mark_vol=replace(node.mark_vol, economic_at=-101)),))
    prior = replace(node, mark_vol=replace(node.mark_vol, economic_at=-1))
    with pytest.raises(ValueError, match="maximum clock skew"):
        compare(training, (prior,))
    assert compare(training, (prior,), maximum_clock_skew_ns=1).residuals[0].published_mark_vol.economic_at == -1


def test_cross_expiry_iv_and_premium_use_market_clock_despite_late_delivery():
    from quantbt.options.venue_iv_parity import OkxCoinOptionReferenceV1, compare_okx_coin_option_marks

    def observed(expiry, volatility, delivered_at):
        node = quote(expiry, 0., volatility)
        return replace(
            node, forward=replace(node.forward, available_at=delivered_at, maximum_age_ns=YEAR),
            mark_vol=replace(node.mark_vol, available_at=delivered_at, maximum_age_ns=YEAR),
        )

    expected_iv = sqrt(.12)
    expected_premium = erf(.15)
    expected_delta = (1. + expected_premium) / 2.
    receipts = []
    for delivered_at in (0, YEAR // 2):
        training = (observed(YEAR, .2, delivered_at), observed(2 * YEAR, .4, delivered_at))
        node = observed(3 * YEAR // 2, expected_iv, delivered_at)
        if delivered_at:
            with pytest.raises(ValueError, match="at cutoff"):
                compare(training, (node,), as_of_ns=delivered_at - 1)
        iv = compare(training, (node,), as_of_ns=delivered_at)
        assert iv.market_at_ns == 0 and iv.as_of_ns == delivered_at
        assert iv.residuals[0].fitted_vol == pytest.approx(expected_iv)
        reference = OkxCoinOptionReferenceV1(
            instrument_id="BTC-USD-710702-100-C", expiry_ns=node.expiry_ns, strike=100., right="call",
            forward=node.forward, mark_price_base=replace(node.mark_vol, value=expected_premium),
            bs_delta=replace(node.mark_vol, value=expected_delta),
            pa_delta=replace(node.mark_vol, value=expected_delta - expected_premium),
        )
        result = compare_okx_coin_option_marks(
            iv, (reference,), mark_source_sha256="c" * 64, greeks_source_sha256="d" * 64,
            knowledge_cutoff_ns=delivered_at, discount=1., price_tolerance_base=1e-12, delta_tolerance=1e-12,
        )
        assert result.within_tolerances
        assert result.residuals[0].fitted_price_base == pytest.approx(expected_premium)
        receipts.append(iv)
    immediate, delayed = receipts
    assert delayed.fit_policy_sha256 == immediate.fit_policy_sha256
    assert delayed.comparison_sha256 != immediate.comparison_sha256


def test_held_out_coin_mark_and_delta_comparison_binds_identity_cutoff_and_tolerance():
    from quantbt.options.venue_iv_parity import OkxCoinOptionReferenceV1, compare_okx_coin_option_marks

    training = (quote(YEAR, -.1, .2), quote(YEAR, .1, .2))
    node = quote(YEAR, 0., .2)
    iv = compare(training, (node,))
    mark = .07965567455405804
    delta = .539827837277029
    row = OkxCoinOptionReferenceV1(
        instrument_id="BTC-USD-710101-100-C", expiry_ns=YEAR, strike=100., right="call",
        forward=node.forward,
        mark_price_base=replace(node.mark_vol, value=mark),
        bs_delta=replace(node.mark_vol, value=delta),
        pa_delta=replace(node.mark_vol, value=delta - mark),
    )
    args = dict(mark_source_sha256="c" * 64, greeks_source_sha256="d" * 64,
                knowledge_cutoff_ns=0, discount=1., price_tolerance_base=1e-12, delta_tolerance=1e-12)
    receipt = compare_okx_coin_option_marks(iv, (row,), **args)
    assert receipt.within_tolerances and receipt.covered_nodes == receipt.expected_nodes == 1
    assert receipt.residuals[0].fitted_price_base == pytest.approx(mark)
    assert receipt.residuals[0].fitted_pa_delta == pytest.approx(delta - mark)
    with pytest.raises(ValueError, match="held-out contract"):
        compare_okx_coin_option_marks(iv, (replace(row, instrument_id="BTC-USD-710101-101-C"),), **args)
    with pytest.raises(ValueError, match="reference forward differs"):
        different_forward = replace(row, forward=replace(row.forward, value=101.))
        compare_okx_coin_option_marks(iv, (different_forward,), **args)
    delayed = replace(row, mark_price_base=replace(row.mark_price_base, available_at=1))
    with pytest.raises(ValueError, match="at cutoff"):
        compare_okx_coin_option_marks(iv, (delayed,), **args)
    skewed = replace(row, mark_price_base=replace(row.mark_price_base, economic_at=-1))
    with pytest.raises(ValueError, match="maximum clock skew"):
        compare_okx_coin_option_marks(iv, (skewed,), **args)
    assert compare_okx_coin_option_marks(iv, (skewed,), maximum_clock_skew_ns=1, **args).within_tolerances
    changed = replace(row, mark_price_base=replace(row.mark_price_base, value=mark + .001))
    failed = compare_okx_coin_option_marks(iv, (changed,), **args)
    assert not failed.within_tolerances and failed.comparison_sha256 != receipt.comparison_sha256

    partial_iv = compare(training, (node, quote(YEAR, .05, .2)))
    partial = compare_okx_coin_option_marks(
        partial_iv, (row,), expected_iv_comparison_sha256=partial_iv.comparison_sha256, **args,
    )
    assert partial.covered_nodes == 1 and partial.expected_nodes == 2 and not partial.within_tolerances
    assert partial.comparison_sha256 != receipt.comparison_sha256
    retained, missing = partial_iv.residuals
    for mutated in (
        replace(partial_iv, residuals=(retained,)),
        replace(partial_iv, residuals=(retained, missing, replace(missing, strike=110.))),
        replace(partial_iv, residuals=(retained, replace(missing, fitted_vol=.4))),
        replace(partial_iv, fit_partition_sha256=None),
    ):
        with pytest.raises(ValueError, match="receipt .*provenance"):
            compare_okx_coin_option_marks(mutated, (row,), **args)
    with pytest.raises(ValueError, match="receipt provenance mismatch"):
        compare_okx_coin_option_marks(
            iv, (row,), expected_iv_comparison_sha256=partial_iv.comparison_sha256, **args,
        )
