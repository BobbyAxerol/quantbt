"""Independent opening/risk arithmetic; no endpoint or account execution."""
from dataclasses import FrozenInstanceError
from decimal import Decimal
import importlib.util
from pathlib import Path
import sys

import pytest


@pytest.fixture(scope="module")
def chronology():
    path = Path(__file__).resolve().parents[2] / "src/quantbt/core/event_chronology.py"
    name = "_q121_p0_chronological_arithmetic"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("side,opening,equity,mm,terminal", [
    (1, 100, "999.24", "9.5", "998.48"),
    (-1, 100, "999.24", "9.5", "998.48"),
    (1, 80, "619.24", "7.6", "618.632"),
    (-1, 120, "619.24", "11.4", "618.328"),
    (1, 47.6, "3.64", "4.522", None),
    (-1, 151.9, "13.14", "14.4305", None),
    (1, 40, "-140.76", "3.8", None),
    (-1, 160, "-140.76", "15.2", None),
])
def test_original_opening_counterexample_expected_boundaries(chronology, side, opening, equity, mm, terminal):
    expected = Decimal("999.24") + side * Decimal(19) * (Decimal(str(opening)) - 100)
    assert expected == Decimal(equity)
    result = chronology.mark_boundary(999.24, [side * 19], [100], [opening], [opening], [1], [2], [.005])
    assert result.equity == pytest.approx(float(expected), abs=1e-10)
    assert result.maintenance_margin == pytest.approx(float(Decimal(mm)), abs=1e-12)
    assert (result.equity > result.maintenance_margin) == (terminal is not None)
    if terminal is not None:
        fee = Decimal(19) * Decimal(str(opening)) * Decimal("0.0004")
        assert expected - fee == Decimal(terminal)


@pytest.mark.parametrize("side,opening", [(1,80),(-1,120)])
def test_negative_free_initial_margin_is_not_opening_insolvency(chronology, side, opening):
    result = chronology.mark_boundary(999.24, [side*19], [100], [opening], [opening], [1], [2], [.005])
    assert result.free_initial_margin < 0 < result.maintenance_margin < result.equity


def test_valuation_feed_and_risk_feed_are_not_interchangeable(chronology):
    result = chronology.mark_boundary(1000, [2], [100], [105], [120], [10], [4], [.02])
    assert result.equity == 1100
    assert result.gross_notional == 2400
    assert result.initial_margin == 600
    assert result.maintenance_margin == 48
    assert result.free_initial_margin == 500
    with pytest.raises(FrozenInstanceError):
        result.equity = 0


def test_joint_multi_symbol_marks_use_actual_signed_inventory(chronology):
    result = chronology.mark_boundary(1000, [2,-3], [100,200], [110,190], [115,195], [10,2], [5,3], [.01,.02])
    assert result.equity == 1260
    assert result.gross_notional == 3470
    assert result.initial_margin == 850
    assert result.maintenance_margin == pytest.approx(46.4)


@pytest.mark.parametrize("start,end,threshold,above,expected", [
    (100,120,110,True,.5), (120,100,110,False,.5),
    (100,120,100,True,0), (100,80,100,False,0),
    (100,120,120,True,1), (120,100,100,False,1),
    (100,105,110,True,None), (120,115,110,False,None),
    (100,100,100,True,0), (100,100,110,True,None),
    (100,120,90,True,0), (120,100,130,False,0),
])
def test_first_passage_uses_inclusive_current_or_remaining_segment(chronology,start,end,threshold,above,expected):
    assert chronology.first_passage_fraction(start,end,threshold,above) == expected


def test_child_activated_after_an_extreme_cannot_use_that_prefix(chronology):
    assert chronology.first_passage_fraction(100,120,110,True) == .5
    assert chronology.first_passage_fraction(108,95,110,True) is None


def test_long_risk_crossing_solves_headroom_not_end_of_bar_liquidation(chronology):
    crossing = chronology.risk_crossing_fraction(999.24, [19], [100], [40], [100], [40], [1], [.005])
    start = Decimal("999.24") - Decimal("9.5")
    end = Decimal("999.24") - 19*60 - Decimal("3.8")
    expected = start / (start - end)
    assert crossing == pytest.approx(float(expected), abs=1e-15)
    assert 0 < crossing < 1


@pytest.mark.parametrize("equity,quantity,price,end,ratio,expected", [
    (10,1,100,90,.1,0), (9,1,100,90,.1,0),
    (-1,1,100,110,.1,0), (1000,1,100,90,.1,None),
    (0,0,100,200,.1,0), (1,0,100,200,.1,None),
    (10,1,100,100,.1,0),
])
def test_risk_initial_ties_and_flat_insolvency_remain_explicit(chronology,equity,quantity,price,end,ratio,expected):
    assert chronology.risk_crossing_fraction(equity,[quantity],[price],[end],[price],[end],[1],[ratio]) == expected


def test_short_risk_crossing_and_safe_joint_hedge(chronology):
    expected = (Decimal("999.24")-Decimal("9.5")) / Decimal("1145.7")
    crossing = chronology.risk_crossing_fraction(999.24,[-19],[100],[160],[100],[160],[1],[.005])
    assert crossing == pytest.approx(float(expected), abs=1e-15)
    assert chronology.risk_crossing_fraction(100,[1,-1],[100,100],[160,160],[100,100],[160,160],
                                             [1,1],[.01,.01]) is None


@pytest.mark.parametrize("field,value", [("positions",[]),("risk_prices",[0]),("leverages",[0]),
    ("multipliers",[-1]),("maintenance_ratios",[-.1]),("valuation_prices",[float('nan')]),
    ("previous_valuation_prices",[float('inf')]),("positions",[True]),("risk_prices",[100,100])])
def test_boundary_invalid_units_shapes_and_nonfinite_fail_closed(chronology,field,value):
    arguments=dict(equity=1000,positions=[1],previous_valuation_prices=[100],valuation_prices=[100],
                   risk_prices=[100],multipliers=[1],leverages=[2],maintenance_ratios=[.005])
    arguments[field]=value
    with pytest.raises((ValueError,TypeError)):
        chronology.mark_boundary(**arguments)


@pytest.mark.parametrize("arguments", [(0,100,50,True),(100,float('nan'),50,True),
    (100,110,0,True),(100,110,105,1),(True,110,105,True)])
def test_first_passage_rejects_invalid_inputs(chronology,arguments):
    with pytest.raises((ValueError,TypeError)):
        chronology.first_passage_fraction(*arguments)


def test_unrepresentable_financial_arithmetic_is_not_infinity(chronology):
    with pytest.raises(ValueError,match='overflow'):
        chronology.mark_boundary(1000,[1e308],[100],[110],[110],[10],[1],[.01])
    with pytest.raises(ValueError,match='overflow'):
        chronology.risk_crossing_fraction(1000,[1e308],[100],[110],[100],[110],[10],[.01])
