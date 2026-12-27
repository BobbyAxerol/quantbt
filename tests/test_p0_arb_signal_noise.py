"""A signal and its hedge weights must share the same decision clock."""
from math import nextafter, inf

import pandas as pd
import pytest

from quantbt import (
    ArbitrageLeg, HedgePolicy, LinearPackageArbSpec, QuantBTEndpoint,
    SizingPolicy, build_arbitrage_order_plan,
)
from tests.test_phase8_arbitrage_phase_c import PERP, QUARTERLY, _basis_spec

IDX = pd.date_range("2025-01-01", periods=6, freq="h", tz="UTC")
RESIDUE = 1.0 - 0.9 - 0.1


def linear(dynamic, scale=1.0):
    return LinearPackageArbSpec(
        "signal", (ArbitrageLeg("A", 1, qty_step=.001), ArbitrageLeg("B", -1, qty_step=.001)),
        HedgePolicy("signed_contracts", freeze_on_entry=not dynamic),
        SizingPolicy("target_base_qty", base_qty=scale),
    )


@pytest.mark.parametrize("backend", ["native_event", "native_vectorized"])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("dynamic", [True, False])
def test_ratio_decisions_and_residue_exit(backend, side, dynamic):
    values = pd.Series([0., 1., nextafter(1., 0.), RESIDUE, RESIDUE, 0.], IDX) * side
    prices = pd.Series(100.0, IDX)
    result = QuantBTEndpoint.arbitrage(
        arb_type="linear_package_v1", backend=backend, spec=linear(dynamic),
        initial_capital=10000.0, leverage=10.0, maintenance_ratio=.05, fee_rate=0., slippage_bps=0.,
    ).simulate(
        datetime_index=IDX, closes=dict(A=prices, B=prices), signal=values,
        hedge_ratios={"B": pd.Series([-1, -1, -2, -3, -4, -5], IDX)},
    )
    assert result.positions.Position_A.tolist() == [0, side, side, 0, 0, 0]
    assert result.positions.Position_B.tolist() == [0, -side, -2 * side if dynamic else -side, 0, 0, 0]
    assert result.metadata["package_rejection_report"].empty


@pytest.mark.parametrize("scale", [1., 1e13, 1e18])
def test_pending_entry_keeps_original_ratio_and_raw_signal(scale):
    prices = pd.Series(100., IDX)
    unit = 1. / scale
    signal = pd.Series([0., unit, nextafter(unit, inf), unit, 2 * unit, 0.], IDX)
    original = signal.copy()
    plan = build_arbitrage_order_plan(
        IDX, linear(False, scale), signal, dict(A=prices, B=prices.mask(IDX == IDX[1])),
        hedge_ratios={"B": pd.Series([-1, -1, -2, -2, -3, -3], IDX)}, defer_missing_closes=True,
    )
    assert plan.target_units.B.tolist() == [0, 0, -1, -1, -6, 0]
    pd.testing.assert_series_equal(plan.signals, original)
    pd.testing.assert_series_equal(signal, original)


def test_slow_drift_compares_with_last_decision_instead_of_last_sample():
    values = pd.Series([0, 1, 1 + 6e-13, 1 + 12e-13, 1 + 16e-13, RESIDUE], IDX)
    prices = pd.Series([100, 100, 125, 200, 250, 250], IDX)
    plan = build_arbitrage_order_plan(
        IDX, _basis_spec(), values, {PERP: prices, QUARTERLY: prices}, min_abs_delta=.5
    )
    assert plan.target_units[QUARTERLY].tolist() == [0., 100., 100., 50., 50., 0.]


@pytest.mark.parametrize("backend", ["native_event", "native_vectorized"])
@pytest.mark.parametrize("oversized", [1e13, 1e18])
@pytest.mark.parametrize("reset", [True, False])
def test_rejected_signal_does_not_set_a_permanent_noise_floor(backend, oversized, reset):
    price = pd.Series(100., IDX)
    result = QuantBTEndpoint.arbitrage(
        arb_type="linear_package_v1", backend=backend, spec=linear(False),
        initial_capital=10000., leverage=10., maintenance_ratio=.05, fee_rate=0., slippage_bps=0.,
    ).simulate(
        datetime_index=IDX, closes=dict(A=price, B=price),
        signal=pd.Series([0., oversized, 0. if reset else 1., 1., 1., 0.], IDX),
    )
    assert result.positions.Position_A.tolist() == [0, 0, 0 if reset else 1, 1, 1, 0]
    assert result.positions.Position_B.tolist() == [0, 0, 0 if reset else -1, -1, -1, 0]
    assert result.metadata["package_rejection_report"].timestamp.tolist() == [IDX[1]]


@pytest.mark.parametrize("factor", [2.0**-43, 1.0, 1e13])
@pytest.mark.parametrize("size", [1., 1e6])
@pytest.mark.parametrize("dynamic", [False, True])
def test_cancellation_is_invariant_to_units(factor, size, dynamic):
    price = pd.Series(1., IDX)
    inputs = pd.Series([0., 1., nextafter(1., 0.), RESIDUE, RESIDUE, 0.], IDX) * factor
    plan = build_arbitrage_order_plan(
        IDX, linear(dynamic, size / factor), inputs, dict(A=price, B=price),
        hedge_ratios={"B": pd.Series([-1, -1, -1, -2, -3, -3], IDX)},
    )
    assert not plan.rejections
    assert [o.timestamp for o in plan.orders] == [IDX[1]] * 2 + [IDX[3]] * 2
    assert plan.target_units.A.iloc[1] > 0
    assert not plan.target_units.iloc[3:].any().any()


@pytest.mark.parametrize("backend", ["native_event", "native_vectorized"])
@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("first", [50.1, 500.7, 1e6])
def test_resize_and_close_from_accumulated_flow(backend, sign, first):
    prices = pd.Series(1., IDX)
    # A rolling flow with exact decimal sum zero and a multi-ULP float residue.
    residue = pd.Series([8., .3, -8., -.3]).cumsum().iloc[-1]
    assert 2e-16 < abs(residue) < 1e-14
    signal = sign * pd.Series([0., first, .3, residue, residue, 0.], IDX)
    result = QuantBTEndpoint.arbitrage(
        arb_type="linear_package_v1", backend=backend, spec=linear(False),
        initial_capital=1e7, leverage=10., maintenance_ratio=.05,
        fee_rate=0., slippage_bps=0,
    ).simulate(datetime_index=IDX, closes=dict(A=prices, B=prices), signal=signal)
    for symbol, side in (("A", sign), ("B", -sign)):
        assert result.positions[f"Position_{symbol}"].tolist() == [
            0., first * side, .3 * side, 0., 0., 0.
        ]


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("scale", [1., 1e13, 2.0**-43])
def test_frozen_ratio_ignores_roundoff_but_tracks_cumulative_drift(side, scale):
    price = pd.Series(100., IDX)
    values = [0., 1., 1. + 4 * 2.**-52, 1. + 8 * 2.**-52, 1. + 20 * 2.**-52, 0.]
    signal = pd.Series(values, IDX) * side * scale
    plan = build_arbitrage_order_plan(
        IDX, linear(False, 1. / scale), signal, dict(A=price, B=price),
        hedge_ratios={"B": pd.Series([-1, -1, -2, -3, -4, -4], IDX)},
    )
    assert plan.target_units.B.tolist() == [0, -side, -side, -side, -4 * side, 0]
    pd.testing.assert_series_equal(plan.signals, signal)


def test_held_band_cannot_hide_a_large_order_at_high_scale():
    price = pd.Series(1., IDX)
    signal = pd.Series([0., 1., 1. + 4 * 2.**-52, 0., 0., 0.], IDX)
    plan = build_arbitrage_order_plan(
        IDX, linear(False, 1e15), signal, dict(A=price, B=price),
        hedge_ratios={"B": pd.Series([-1, -1, -2, -2, -2, -2], IDX)},
    )
    assert plan.target_units.A.iloc[2] > plan.target_units.A.iloc[1]
    assert plan.target_units.B.iloc[2] <= -2e15
