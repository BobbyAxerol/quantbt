from __future__ import annotations

import math

import pytest

from quantbt import (
    black76_intrinsic,
    black76_parity_residual,
    black76_parity_value,
    black76_price,
    inverse_black76_price_base,
    linear_black76_greeks,
)


def test_phase2_linear_black76_put_call_parity_and_intrinsic_limits():
    forward = 100.0
    strike = 95.0
    tau = 0.75
    vol = 0.42
    discount = 0.97

    call = black76_price(forward, strike, tau, vol, "call", discount=discount)
    put = black76_price(forward, strike, tau, vol, "put", discount=discount)

    assert call > black76_intrinsic(forward, strike, "call", discount=discount)
    assert put > black76_intrinsic(forward, strike, "put", discount=discount)
    assert black76_parity_value(forward, strike, discount=discount) == pytest.approx(discount * (forward - strike))
    assert black76_parity_residual(call, put, forward, strike, discount=discount) == pytest.approx(0.0, abs=1e-10)


def test_phase2_linear_black76_zero_time_or_zero_vol_returns_intrinsic():
    assert black76_price(100.0, 90.0, 0.0, 0.5, "call") == pytest.approx(10.0)
    assert black76_price(100.0, 110.0, 1.0, 0.0, "put") == pytest.approx(10.0)


def test_phase2_otm_tail_keeps_positive_call_put_and_greek_signs():
    low, high = 25_000., 27_054.759639595504
    tau, vol, discount = 1. / 365, .2, .997
    # Independent normal-tail erfc oracle for the OTM call and its
    # mirrored put, using separately calculated d1=-7.54.
    expected = 7.881361156978181e-13 * discount
    tail_delta = .5 * math.erfc(7.54 / math.sqrt(2.0)) * discount
    for forward, strike, right, sign in ((low, high, "call", 1), (high, low, "put", -1)):
        price = black76_price(forward, strike, tau, vol, right, discount=discount)
        assert price == pytest.approx(expected, rel=1e-10, abs=0.)
        assert 0. < price < discount * (forward if right == "call" else strike)
        assert inverse_black76_price_base(forward, strike, tau, vol, right, discount=discount) == pytest.approx(
            expected / forward, rel=1e-10, abs=0.)
        greeks = linear_black76_greeks(forward, strike, tau, vol, right, discount=discount)
        put_tail = .5 * math.erfc((7.54 + vol * math.sqrt(tau)) / math.sqrt(2.0)) * discount
        assert greeks.delta == pytest.approx(sign * (tail_delta if right == "call" else put_tail),
                                             rel=1e-10, abs=0.)
        assert greeks.price == price and math.isfinite(greeks.gamma)
        assert black76_price(forward - 1., strike, tau, vol, right, discount=discount) * sign < price * sign
        assert black76_price(forward, strike, tau, vol * 1.05, right, discount=discount) > price


def test_phase2_atm_small_total_vol_retains_time_value():
    forward = 100.
    vol = 1.e-18
    expected = forward * vol / math.sqrt(2. * math.pi)
    assert black76_price(forward, forward, 1., vol, "call") == pytest.approx(expected, rel=1e-14, abs=0.)
    assert black76_price(forward, forward, 1., vol, "put") == pytest.approx(expected, rel=1e-14, abs=0.)


def test_phase2_linear_black76_rejects_invalid_inputs():
    with pytest.raises(ValueError, match="forward"):
        black76_price(0.0, 100.0, 1.0, 0.2, "call")
    with pytest.raises(ValueError, match="strike"):
        black76_price(100.0, -1.0, 1.0, 0.2, "call")
    with pytest.raises(ValueError, match="option_kind"):
        black76_price(100.0, 100.0, 1.0, 0.2, "straddle")
    with pytest.raises(ValueError, match="volatility"):
        black76_price(100.0, 100.0, 1.0, math.nan, "call")
