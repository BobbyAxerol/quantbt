"""Independent P06-02 Black-76 oracle for a declared European payoff."""

import math

import pytest

from quantbt import black76_price, inverse_black76_greeks_base, linear_black76_greeks


def _discounted_payoff(forward, strike, years, volatility, discount, right, inverse):
    """Integrate the payoff against the standardized terminal lognormal law."""
    total_vol = volatility * math.sqrt(years)
    payoff_boundary = (math.log(strike / forward) + total_vol * total_vol / 2.) / total_vol
    lower, upper, sign = (payoff_boundary, 12., 1.) if right == "call" else (-12., payoff_boundary, -1.)
    panels = 4096
    step = (upper - lower) / panels

    def weighted_payoff(index):
        z = lower + index * step
        terminal = forward * math.exp(total_vol * z - total_vol * total_vol / 2.)
        density = math.exp(-z * z / 2.) / math.sqrt(2. * math.pi)
        weight = 1 if index in (0, panels) else 2 + 2 * (index % 2)
        return weight * max(sign * (terminal - strike), 0.) * density

    result = discount * step / 3. * math.fsum(weighted_payoff(index) for index in range(panels + 1))
    return result / forward if inverse else result


@pytest.mark.parametrize("right", ("call", "put"))
@pytest.mark.parametrize("inverse", (False, True))
def test_public_black76_price_and_greeks_match_independent_terminal_payoff(right, inverse):
    forward, strike, years, vol, discount = 100., 105., .75, .3, .97

    def value(fwd=forward, tau=years, sigma=vol):
        return _discounted_payoff(fwd, strike, tau, sigma, discount, right, inverse)

    price = value()
    h_price, h_year, h_vol = .01, .00001, .00001
    above, below = value(fwd=forward + h_price), value(fwd=forward - h_price)
    expect_delta = (above - below) / (2. * h_price)
    expect_gamma = (above - 2. * price + below) / (h_price * h_price)
    expect_vega = (value(sigma=vol + h_vol) - value(sigma=vol - h_vol)) / (2. * h_vol)
    expect_theta = (value(tau=years - h_year) - value(tau=years + h_year)) / (2. * h_year)
    greeks_fn = inverse_black76_greeks_base if inverse else linear_black76_greeks
    actual = greeks_fn(forward, strike, years, vol, right, discount=discount)

    assert actual.price == pytest.approx(price, rel=1e-9)
    if not inverse:
        assert black76_price(forward, strike, years, vol, right, discount=discount) == pytest.approx(price, rel=1e-9)
    assert actual.delta == pytest.approx(expect_delta, rel=2e-6)
    assert actual.gamma == pytest.approx(expect_gamma, rel=2e-6)
    assert actual.vega == pytest.approx(expect_vega, rel=2e-6)
    assert actual.theta == pytest.approx(expect_theta, rel=2e-6)
