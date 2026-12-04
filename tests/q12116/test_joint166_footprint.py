"""Literal quantity/mark/FX footprint controls, not native account executions."""
from types import SimpleNamespace

import numpy as np
import pytest

from tools.q121_runtime.joint166_footprint import event_drawdown, grid_footprint


def history():
    return SimpleNamespace(buffers=dict(
        kinds=np.array([0, 4], dtype="u1"), clocks=np.array([[0]*4, [1]*4], dtype="i8"),
        price_offsets=np.array([0, 5, 10]), price_keys=np.array([[0, 0], [0, 1], [0, 2], [1, 0], [1, 1]]*2),
        price_clocks=np.array([[0, 0, 10]]*10), price_values=np.array([1., 3000., 1.02, 3000., 100.]*2),
        wallet_offsets=np.array([0, 1, 2]), wallet_keys=np.array([[0, 1], [0, 1]]),
        wallet_counts=np.array([[200_000_000, 0, 0, 0, 0, 0, 0]]*2),
        position_offsets=np.array([0, 2, 4]), position_keys=np.array([[0, 0], [0, 1]]*2),
        position_lots=np.array([-1000, 500]*2), valid=np.array([True, True]), nav=np.array([20_000., 20_000.])))


def test_notional_uses_actual_quantity_marks_and_fx_not_unrealized_pnl():
    row = grid_footprint(history())[1]
    assert row["signed_notional_usdt"] == pytest.approx(dict(spot=6000., perp=-3000., ta=51.))
    assert row["gross_notional_usdt"] == 9051 and row["signed_net_notional_usdt"] == 3051
    assert row["gross_nav_ratio"] == pytest.approx(9051/20_000)
    assert row["active"] and row["perp_lots"] == -1000


@pytest.mark.parametrize("clock", ((0, 0, 0), (0, 2, 10), (2, 2, 10)))
def test_stale_future_fx_is_not_a_peg_or_zero_exposure(clock):
    source = history(); source.buffers["price_clocks"][7] = clock
    row = grid_footprint(source)[1]
    assert row["signed_notional_usdt"]["ta"] is None
    assert row["gross_notional_usdt"] is None and row["gross_nav_ratio"] is None


def test_zero_positions_need_no_fabricated_price_and_zero_nav_no_ratio():
    source = history(); source.buffers["position_lots"][:] = 0; source.buffers["wallet_counts"][:] = 0
    source.buffers["price_clocks"][:, 1] = 10; source.buffers["nav"][:] = 0
    row = grid_footprint(source)[1]
    assert row["gross_notional_usdt"] == 0 and row["gross_nav_ratio"] is None and not row["active"]


def test_unknown_scope_never_becomes_qualified_footprint():
    source = history(); source.buffers["position_keys"][2] = (1, 0)
    with pytest.raises(ValueError, match="single-account"):
        grid_footprint(source)


def test_event_depth_preserves_same_clock_order_without_inventing_time():
    source = SimpleNamespace(buffers=dict(clocks=np.array([[0], [0], [1]]),
        valid=np.array([True, True, True]), nav=np.array([100., 90., 110.])))
    result = event_drawdown(source, 0, 1)
    assert result["value"] == pytest.approx(.1) and result["observations"] == 3
    source.buffers["valid"][1] = False; source.buffers["nav"][1] = np.nan
    result = event_drawdown(source, 0, 1)
    assert result["value"] is None and result["invalid_observations"] == 1


@pytest.mark.parametrize("opening", (0., -1.))
def test_nonpositive_window_opening_has_unavailable_dd_not_exception(opening):
    source = SimpleNamespace(buffers=dict(clocks=np.array([[0], [1]]),
        valid=np.array([True, True]), nav=np.array([opening, 1.])))
    result = event_drawdown(source, 0, 1)
    assert result["value"] is None and result["status"] == "UNAVAILABLE"
