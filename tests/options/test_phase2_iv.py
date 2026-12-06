from __future__ import annotations

import math

import pytest

from quantbt import (
    IVStatus,
    black76_intrinsic,
    black76_price,
    implied_vol_black76,
    implied_vol_inverse_black76_base,
    inverse_black76_price_base,
)


def test_phase2_implied_vol_recovers_linear_generated_price():
    expected_vol = 0.73
    price = black76_price(100.0, 105.0, 0.8, expected_vol, "call", discount=0.98)

    result = implied_vol_black76(price, 100.0, 105.0, 0.8, "call", discount=0.98)

    assert result.status is IVStatus.OK
    assert result.ok
    assert result.implied_vol == pytest.approx(expected_vol, abs=1e-10)
    assert result.model_price == pytest.approx(price, abs=1e-10)


def test_phase2_implied_vol_recovers_inverse_base_generated_price():
    expected_vol = 0.61
    price = inverse_black76_price_base(95_000.0, 100_000.0, 0.4, expected_vol, "put")

    result = implied_vol_inverse_black76_base(price, 95_000.0, 100_000.0, 0.4, "put")

    assert result.status is IVStatus.OK
    assert result.implied_vol == pytest.approx(expected_vol, abs=1e-10)
    assert result.model_price == pytest.approx(price, abs=1e-12)


def test_phase2_implied_vol_returns_zero_at_intrinsic_boundary():
    intrinsic = black76_intrinsic(120.0, 100.0, "call")

    result = implied_vol_black76(intrinsic, 120.0, 100.0, 1.0, "call")

    assert result.status is IVStatus.OK
    assert result.implied_vol == 0.0


def test_phase2_implied_vol_invalid_prices_have_explicit_status():
    below = implied_vol_black76(0.5, 120.0, 100.0, 1.0, "call")
    above = implied_vol_black76(121.0, 120.0, 100.0, 1.0, "call")
    invalid = implied_vol_black76(math.nan, 120.0, 100.0, 1.0, "call")

    assert below.status is IVStatus.BELOW_INTRINSIC
    assert above.status is IVStatus.ABOVE_MAX_PRICE
    assert invalid.status is IVStatus.INVALID_INPUT
    assert math.isnan(below.implied_vol)
    assert math.isnan(above.implied_vol)


def test_phase2_implied_vol_invalid_type_returns_status_not_exception():
    result = implied_vol_black76("bad-price", 120.0, 100.0, 1.0, "call")

    assert result.status is IVStatus.INVALID_INPUT
    assert math.isnan(result.implied_vol)


@pytest.mark.parametrize(
    "solver, scale", [(implied_vol_black76, 100.), (implied_vol_inverse_black76_base, 1.)],
    ids=["linear", "inverse-base"],
)
def test_phase2_iv_respects_all_search_bounds(solver, scale):
    premium = scale * math.erf(.30 / (2. * math.sqrt(2.)))

    def solve(price, **bracket):
        return solver(price, 100., 100., 1., "call", **bracket)

    for bounds in (dict(vol_upper=.4, max_vol_upper=.2), dict(vol_lower=.2, vol_upper=.2)):
        rejected = solve(premium, **bounds)
        assert rejected.status is IVStatus.INVALID_INPUT and rejected.iterations == 0
        assert math.isnan(rejected.implied_vol)
    assert solve(0., vol_upper=.4, max_vol_upper=.2).status is IVStatus.INVALID_INPUT
    outside = solve(premium, vol_upper=.1, max_vol_upper=.2)
    assert outside.status is IVStatus.NOT_BRACKETED
    assert outside.model_price == pytest.approx(scale * math.erf(.20 / (2. * math.sqrt(2.))))
    for bounds in (dict(vol_upper=.3, max_vol_upper=.3), dict(vol_upper=.2, max_vol_upper=.3),
                   dict(vol_lower=.3, vol_upper=.4, max_vol_upper=.5)):
        edge = solve(premium, **bounds)
        assert edge.ok and edge.implied_vol == .3 and edge.iterations == 0
    ordinary = solve(premium, vol_lower=.1, vol_upper=.4, max_vol_upper=.5)
    assert ordinary.ok and ordinary.implied_vol == pytest.approx(.3, abs=1e-10)

    intrinsic = solve(0.)
    assert intrinsic.ok and intrinsic.implied_vol == 0.
    excluded = solve(0., vol_lower=.2)
    assert excluded.status is IVStatus.NOT_BRACKETED and math.isnan(excluded.implied_vol)
