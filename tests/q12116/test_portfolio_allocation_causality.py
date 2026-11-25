"""Literal allocation and causal-prefix tests without an account/JIT/native."""
import numpy as np
import pytest
from quantbt.backends.native_portfolio import NativePortfolioBackend as B


@pytest.mark.parametrize('units,beta',[
    ([2.,0.],[1.,1.]),([-2.,0.],[1.,1.]),([1.,-1.],[1.,-1.]),
    ([1.,1.],[-1.,-2.]),([0.,0.],[1.,2.]),([1.,-1.],[0.,0.]),
])
def test_beta_neutral_without_two_beta_poles_is_flat(units,beta):
    got=B._apply_mode(mode='beta_neutral',target_units=np.array([units]),
        closes=np.full((1,2),100.),contract_sizes=np.ones(2),
        betas=np.array(beta),risk_vol=np.ones((1,2)))
    assert np.array_equal(got,np.zeros((1,2)))


def test_beta_neutral_two_sided_preserves_independent_expected_units():
    got=B._apply_mode(mode='beta_neutral',target_units=np.array([[2.,-1.]]),
        closes=np.array([[110.,90.]]),contract_sizes=np.ones(2),
        betas=np.array([1.,2.]),risk_vol=np.ones((1,2)))
    np.testing.assert_allclose(got,[[20/11,-10/9]],rtol=0,atol=1e-14)
    assert abs(float(np.sum(got*np.array([[110.,90.]])*np.array([1.,2.]))))<1e-12


def test_two_sided_beta_allocation_preserves_a_zero_beta_leg():
    got=B._apply_mode(mode='beta_neutral',target_units=np.array([[1.,-1.,1.]]),
        closes=np.full((1,3),100.),contract_sizes=np.ones(3),betas=np.array([1.,1.,0.]),risk_vol=np.ones((1,3)))
    np.testing.assert_array_equal(got,[[1.,-1.,1.]])


def test_inverse_volatility_uses_a_causal_rolling_prefix():
    prices=np.array([[100.,100.],[200.,110.],[100.,120.],[200.,100.],[100.,90.],[200.,80.]])
    changed=prices.copy();changed[4:]=[[1e6,1.],[1.,1e6]]
    old=B._risk_volatility_matrix(prices,lookback=2)
    new=B._risk_volatility_matrix(changed,lookback=2)
    np.testing.assert_array_equal(old[:4],new[:4])
    assert abs(old[2,0]-2**.5*np.log(2))<1e-14


@pytest.mark.parametrize('mode,want',[('market_neutral',[1.5,-1.5]),
    ('equal_weight',[1.5,-1.5]),('directional',[2.,0.]),('longshort',[2.,-1.])])
def test_literal_allocation_modes(mode,want):
    got=B._apply_mode(mode=mode,target_units=np.array([[2.,-1.]]),closes=np.full((1,2),100.),
        contract_sizes=np.ones(2),betas=np.ones(2),risk_vol=np.ones((1,2)))
    np.testing.assert_array_equal(got,[want])


def test_inverse_volatility_is_not_a_covariance_risk_budget_solver():
    got=B._apply_mode(mode='risk_parity',target_units=np.array([[1.,-1.]]),closes=np.full((1,2),100.),
        contract_sizes=np.ones(2),betas=np.ones(2),risk_vol=np.array([[.1,.2]]))
    np.testing.assert_allclose(got,[[4/3,-2/3]],rtol=0,atol=1e-14)
