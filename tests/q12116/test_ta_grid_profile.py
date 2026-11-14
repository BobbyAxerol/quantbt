from fractions import Fraction

import pytest

from tools.q121_runtime.apf166_ta_grid import TAGrid, expected_bar_exit


@pytest.mark.parametrize("side,stop,take", [(1, 9704, 10612), (-1, 10308, 9400)])
def test_actual_fill_relative_levels_and_rounding(side, stop, take):
    result = TAGrid().protection(side=side, actual_fill_price="100.06", stop_distance=".03025")
    assert (result.stop_ticks, result.take_ticks) == (stop, take)
    assert all(0 <= e < Fraction(1, 100) if side == 1 else -Fraction(1, 100) < e <= 0
               for e in result.errors)
    shifted = TAGrid().protection(side=side, actual_fill_price="101.06", stop_distance=".03025")
    assert shifted.stop_ticks != result.stop_ticks
    assert shifted.take_ticks != result.take_ticks


def test_partial_fill_vwap_can_be_rational_without_snapping_each_fill():
    price = (2 * Fraction("100.01") + Fraction("100.02")) / 3
    value = TAGrid().protection(side=1, actual_fill_price=price, stop_distance=".03")
    assert value.entry_price == price
    assert 0 <= value.errors[0] < Fraction(".01")


@pytest.mark.parametrize("budget,price,expected", [(100, "2000.00", 50), (200, "2001.01", 99)])
def test_lot_floor_never_exceeds_notional_cap(budget, price, expected):
    grid = TAGrid()
    lots = grid.entry_lots(budget, price)
    assert lots == expected
    assert lots * grid.lot * Fraction(price) <= budget < (lots + 1) * grid.lot * Fraction(price)


def test_reported_quantization_shortfall_is_not_called_economically_negligible():
    grid, price = TAGrid(), "2001.01"
    for cap, lots, notional, shortfall in ((100, 49, "98.04949", "1.95051"),
                                         (200, 99, "198.09999", "1.90001")):
        assert grid.entry_lots(cap, price) == lots
        assert lots * grid.lot * Fraction(price) == Fraction(notional)
        assert cap - Fraction(notional) == Fraction(shortfall)


def test_exact_quantization_bounds_across_many_prices_and_distances():
    grid = TAGrid()
    for ticks in range(100001, 100502, 7):
        price = ticks * grid.tick
        for side in (-1, 1):
            for distance in (Fraction(1, 100), Fraction(7, 1000), Fraction(3, 20)):
                result = grid.protection(side=side, actual_fill_price=price, stop_distance=distance)
                assert all(abs(error) < grid.tick for error in result.errors)
                assert all(error >= 0 if side == 1 else error <= 0 for error in result.errors)


@pytest.mark.parametrize("side,bar,reason,price", [
    (1, (100, 115, 85, 100), "STOP", 90),
    (-1, (100, 125, 75, 100), "STOP", 110),
    (1, (80, 105, 75, 100), "STOP", 80),
    (-1, (120, 125, 90, 100), "STOP", 120),
    (1, (125, 130, 121, 125), "TAKE", 120),
    (-1, (75, 79, 70, 75), "TAKE", 80),
    (1, (125, 130, 85, 125), "STOP", 90),
    (-1, (75, 115, 70, 75), "STOP", 110),
])
def test_completed_bar_goldens_are_stop_first_and_gap_conservative(side, bar, reason, price):
    protection = TAGrid().protection(side=side, actual_fill_price=100, stop_distance=".1")
    result = expected_bar_exit(protection, **dict(zip(("opening", "high", "low", "closing"), bar)))
    assert result == (reason, Fraction(price))


def test_terminal_open_position_has_no_fabricated_exit():
    protection = TAGrid().protection(side=1, actual_fill_price=100, stop_distance=".1")
    assert expected_bar_exit(protection, opening=100, high=105, low=99, closing=102) is None


@pytest.mark.parametrize("call", [
    lambda: TAGrid().price_ticks("100.001"),
    lambda: TAGrid().entry_lots(1, "2000"),
    lambda: TAGrid().entry_lots(100, 2000.0),
    lambda: TAGrid().protection(side=True, actual_fill_price=100, stop_distance=".1"),
    lambda: TAGrid().protection(side=-1, actual_fill_price=100, stop_distance=".5"),
    lambda: TAGrid().protection(side=1, actual_fill_price="100.01", stop_distance=".000001"),
    lambda: TAGrid().price_ticks("NaN"),
    lambda: TAGrid().price_ticks("1e999999999"),
    lambda: TAGrid().price_ticks(str(2**64)),
])
def test_invalid_quantization_rejects_without_clipping(call):
    with pytest.raises(ValueError):
        call()
