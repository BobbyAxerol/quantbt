"""Scalar geometry only, never account replay or endpoint qualification.

The seed-731 properties use py_func and ordinary jitable arithmetic helpers.
Only the explicitly named real_dispatcher test invokes Numba compilation.
"""

import importlib
import inspect
from pathlib import Path
import sys
from types import ModuleType

import numpy as np
from numba import config as numba_config
import pytest


ARGUMENTS = (
    "equity", "position", "last_reference", "open_price", "high", "low", "close",
    "stop", "target", "contract_size", "maintenance_ratio", "high_first",
    "has_close_funding", "close_funding_rate", "improve_tp_gap", "tick_size",
)
REASONS = {None: 0, "stop_loss": 5, "take_profit": 6, "liquidation": 7}


@pytest.fixture(scope="module")
def geometry():
    # Keep the oracle isolated, but give cached Numba code its production module
    # identity so later kernel callers never depend on a test-only package.
    name = "_q121_ordered_numba_geometry"
    package = ModuleType(name)
    package.__path__ = [str(Path(__file__).resolve().parents[2] / "src/quantbt/core")]
    sys.modules[name] = package
    compiled = importlib.import_module("quantbt.core.intrabar_ordered_numba")
    reference = importlib.import_module(name + ".intrabar_ordered_path")
    dispatcher = compiled.ordered_intrabar_boundary_numba
    return dispatcher, getattr(dispatcher, "py_func", dispatcher), reference.ordered_intrabar_boundary


def inputs(**overrides):
    values = dict(
        equity=1000.0, position=190.0, last_reference=100.0, open_price=100.0,
        high=115.0, low=85.0, close=100.0, stop=90.0, target=np.nan,
        contract_size=1.0, maintenance_ratio=0.05, high_first=False,
        has_close_funding=False, close_funding_rate=0.0, improve_tp_gap=False, tick_size=0.0,
    )
    return values | overrides


def call(function, values):
    return function(*(values[name] for name in ARGUMENTS))


def assert_numeric_result(actual, expected):
    assert isinstance(actual, tuple) and len(actual) == 7
    assert actual[2] == expected[2]
    assert type(actual[2]) is int
    assert type(actual[5]) is bool and actual[5] == expected[5]
    assert type(actual[6]) is bool and actual[6] == expected[6]
    for index in (0, 1, 3, 4):
        assert type(actual[index]) is float
        if np.isnan(expected[index]):
            assert np.isnan(actual[index])
        else:
            assert actual[index] == pytest.approx(expected[index], rel=1e-12, abs=1e-10)


def assert_reference(geometry, values, function=None):
    _, python, reference = geometry
    arguments = {key: value for key, value in values.items()
                 if key not in ("has_close_funding", "close_funding_rate")}
    arguments["close_funding_rate"] = (
        values["close_funding_rate"] if values["has_close_funding"] else None
    )
    expected = reference(**arguments)
    actual = call(python if function is None else function, values)
    assert_numeric_result(actual, (
        expected.equity, expected.reference, REASONS[expected.reason],
        np.nan if expected.limit_price is None else expected.limit_price,
        expected.funding, expected.ambiguous, expected.funding_applied,
    ))
    return actual


def test_positional_geometry_api_has_no_quantity_step_or_account_inputs(geometry):
    _, python, _ = geometry
    parameters = inspect.signature(python).parameters
    assert tuple(parameters) == ARGUMENTS
    assert parameters["tick_size"].default == 0.0
    assert all(parameters[name].default is inspect.Parameter.empty for name in ARGUMENTS[:-1])


@pytest.mark.parametrize("side", [1, -1])
def test_literal_risk_first_passage_before_stop(geometry, side):
    result = assert_reference(geometry, inputs(
        position=side * 190.0, stop=90.0 if side > 0 else 110.0, high_first=side < 0,
    ))
    reference = 18000.0 / 180.5 if side > 0 else 20000.0 / 199.5
    assert_numeric_result(result, (190.0 * reference * 0.05, reference, 7, np.nan, 0.0, False, False))


@pytest.mark.parametrize("side", [1, -1])
def test_literal_stop_precedes_distant_risk(geometry, side):
    result = assert_reference(geometry, inputs(
        position=side * 19.0, maintenance_ratio=0.005,
        stop=90.0 if side > 0 else 110.0, high_first=side < 0,
    ))
    assert_numeric_result(result, (810.0, 90.0 if side > 0 else 110.0, 5, np.nan, 0.0, False, False))


@pytest.mark.parametrize("equity,reason", [(1000.0, 7), (2000.0, 5)])
def test_literal_opening_risk_stop_tp_ties_have_frozen_priority(geometry, equity, reason):
    result = assert_reference(geometry, inputs(
        equity=equity, position=100.0, maintenance_ratio=0.1, stop=100.0, target=100.0,
    ))
    assert_numeric_result(result, (equity, 100.0, reason, np.nan, 0.0, True, False))


@pytest.mark.parametrize("side,equity,stop", [(1, 31.0, 92.0), (-1, 35.0, 108.0)])
def test_literal_interior_risk_stop_tie(geometry, side, equity, stop):
    result = assert_reference(geometry, inputs(
        equity=equity, position=float(side), high=116.0, low=84.0,
        stop=stop, maintenance_ratio=0.25, high_first=side < 0,
    ))
    assert_numeric_result(result, (stop * 0.25, stop, 7, np.nan, 0.0, False, False))


def test_literal_interior_risk_tp_tie(geometry):
    result = assert_reference(geometry, inputs(
        equity=210.0, position=1.0, high=120.0, low=100.0, stop=np.nan,
        target=110.0, maintenance_ratio=2.0, high_first=True,
    ))
    assert_numeric_result(result, (220.0, 110.0, 7, np.nan, 0.0, False, False))


@pytest.mark.parametrize("side", [1, -1])
def test_actual_entry_fill_basis_is_marked_to_open_before_risk(geometry, side):
    result = assert_reference(geometry, inputs(
        equity=960.0, position=side * 190.0, last_reference=100.0 + side,
        has_close_funding=True, close_funding_rate=-1.0,
    ))
    assert_numeric_result(result, (770.0, 100.0, 7, np.nan, 0.0, False, False))


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("improve", [False, True])
def test_opening_tp_gap_is_an_extra_point_not_a_later_extreme(geometry, side, improve):
    opening = 120.0 if side > 0 else 80.0
    target = 110.0 if side > 0 else 90.0
    result = assert_reference(geometry, inputs(
        position=side * 2.0, open_price=opening, high=125.0, low=75.0,
        stop=95.0 if side > 0 else 105.0, target=target,
        high_first=side < 0, improve_tp_gap=improve,
        has_close_funding=True, close_funding_rate=0.5,
    ))
    assert_numeric_result(result, (
        1040.0, opening, 6, opening if improve else target, 0.0, True, False,
    ))


@pytest.mark.parametrize("side", [1, -1])
def test_literal_stop_gap_returns_geometry_not_an_invented_fill(geometry, side):
    opening = 80.0 if side > 0 else 120.0
    result = assert_reference(geometry, inputs(
        position=side * 2.0, open_price=opening, high=125.0, low=75.0,
        stop=90.0 if side > 0 else 110.0,
    ))
    assert_numeric_result(result, (960.0, opening, 5, np.nan, 0.0, False, False))


def test_named_extreme_order_and_whole_bar_ambiguity(geometry):
    high_first = assert_reference(geometry, inputs(target=110.0, high_first=True))
    low_first = assert_reference(geometry, inputs(target=110.0))
    assert_numeric_result(high_first, (2900.0, 110.0, 6, 110.0, 0.0, True, False))
    assert low_first[2] == 7 and low_first[5] is True


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("rate", [0.0, 0.03, -0.03])
def test_close_settlement_signed_amount_and_explicit_zero_cost_flag(geometry, side, rate):
    result = assert_reference(geometry, inputs(
        position=side * 19.0, high=100.0, low=100.0, stop=np.nan,
        maintenance_ratio=0.5, has_close_funding=True, close_funding_rate=rate,
    ))
    funding = side * 1900.0 * rate
    assert_numeric_result(result, (
        1000.0 - funding, 100.0, 7 if funding > 50.0 else 0, np.nan, funding, False, True,
    ))


def test_absent_close_funding_does_not_use_a_nonzero_rate(geometry):
    result = assert_reference(geometry, inputs(
        position=19.0, high=100.0, low=100.0, stop=np.nan,
        maintenance_ratio=0.5, close_funding_rate=1.0,
    ))
    assert_numeric_result(result, (1000.0, 100.0, 0, np.nan, 0.0, False, False))


@pytest.mark.parametrize("high_first", [False, True])
def test_close_arrival_risk_cannot_be_rescued_by_credit(geometry, high_first):
    # Directed positive points isolate a final-segment crossing; candle shape
    # validation belongs to tape preparation, not this scalar geometry helper.
    result = assert_reference(geometry, inputs(
        equity=100.0, position=10.0, high=105.0, low=95.0, close=90.0,
        stop=90.0, maintenance_ratio=0.0, high_first=high_first,
        has_close_funding=True, close_funding_rate=-1.0,
    ))
    assert_numeric_result(result, (0.0, 90.0, 7, np.nan, 0.0, False, False))


@pytest.mark.parametrize("rate,reason,equity", [(0.0, 6, 700.0), (0.2, 7, 480.0)])
def test_close_point_tp_waits_for_funding_and_post_funding_risk(geometry, rate, reason, equity):
    result = assert_reference(geometry, inputs(
        equity=600.0, position=10.0, high=105.0, low=95.0, close=110.0,
        stop=np.nan, target=110.0, maintenance_ratio=0.5,
        has_close_funding=True, close_funding_rate=rate,
    ))
    assert_numeric_result(result, (
        equity, 110.0, reason, 110.0 if reason == 6 else np.nan,
        1100.0 * rate, False, True,
    ))


@pytest.mark.parametrize("rate,reason,equity", [(0.0, 5, 900.0), (0.6, 7, 360.0)])
def test_close_point_stop_waits_for_post_funding_risk(geometry, rate, reason, equity):
    result = assert_reference(geometry, inputs(
        position=10.0, high=105.0, low=95.0, close=90.0, stop=90.0,
        maintenance_ratio=0.5, has_close_funding=True, close_funding_rate=rate,
    ))
    assert_numeric_result(result, (equity, 90.0, reason, np.nan, 900.0 * rate, False, True))


@pytest.mark.parametrize("reason", [5, 6, 7])
def test_no_close_funding_for_earlier_exit_even_when_open_equals_close(geometry, reason):
    values = inputs(has_close_funding=True, close_funding_rate=0.1)
    if reason == 5:
        values.update(position=19.0, maintenance_ratio=0.005)
    elif reason == 6:
        values.update(target=110.0, high_first=True)
    result = assert_reference(geometry, values)
    assert result[2] == reason and result[4] == 0.0 and result[6] is False


@pytest.mark.parametrize("side,opening", [(1, 40.0), (-1, 160.0)])
def test_zero_maintenance_opening_insolvency_precedes_funding_credit(geometry, side, opening):
    result = assert_reference(geometry, inputs(
        equity=999.24, position=side * 19.0, open_price=opening,
        high=opening, low=opening, close=opening, stop=np.nan,
        maintenance_ratio=0.0, has_close_funding=True, close_funding_rate=-side * 0.2,
    ))
    assert_numeric_result(result, (-140.76, opening, 7, np.nan, 0.0, False, False))


@pytest.mark.parametrize("equity,reason,applied", [(1.0, 0, True), (0.0, 7, False), (-1.0, 7, False)])
def test_zero_inventory_has_no_division_or_fabricated_exposure(geometry, equity, reason, applied):
    result = assert_reference(geometry, inputs(
        equity=equity, position=0.0, stop=np.nan, has_close_funding=True, close_funding_rate=0.1,
    ))
    assert_numeric_result(result, (equity, 100.0, reason, np.nan, 0.0, False, applied))


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("quantity", [1e-12, 0.00012345, 1.0 / 3.0, 1.4142135623730951, 19.123456789])
def test_arbitrary_positive_quantity_is_not_requantized_for_zero_qty_step(geometry, side, quantity):
    result = assert_reference(geometry, inputs(
        equity=1000.0 * quantity, position=side * quantity, contract_size=2.0,
        maintenance_ratio=0.005, stop=90.0 if side > 0 else 110.0,
        high_first=side < 0,
    ))
    assert_numeric_result(result, (
        980.0 * quantity, 90.0 if side > 0 else 110.0, 5, np.nan, 0.0, False, False,
    ))


def random_inputs(rng):
    opening = float(rng.uniform(1.0, 10000.0))
    high = opening * float(rng.uniform(1.0, 1.5))
    low = opening * float(rng.uniform(0.5, 1.0))
    quantity = float(np.exp(rng.uniform(-12.0, 5.0)))
    contract_size = float(rng.uniform(0.01, 3.0))
    return inputs(
        equity=quantity * opening * contract_size * float(rng.uniform(-0.05, 1.5)),
        position=quantity * (1.0 if rng.integers(2) else -1.0),
        last_reference=opening * float(rng.uniform(0.9, 1.1)), open_price=opening,
        high=high, low=low, close=float(rng.uniform(low, high)),
        stop=np.nan if rng.integers(4) == 0 else float(rng.uniform(low * 0.8, high * 1.2)),
        target=np.nan if rng.integers(4) == 0 else float(rng.uniform(low * 0.8, high * 1.2)),
        contract_size=contract_size, maintenance_ratio=float(rng.choice([0.0, 0.005, 0.05, 0.5, 1.0, 2.0])),
        high_first=bool(rng.integers(2)), has_close_funding=bool(rng.integers(2)),
        close_funding_rate=float(rng.uniform(-0.3, 0.3)), improve_tp_gap=bool(rng.integers(2)),
    )


def test_seed731_python_property_matches_reference_without_jit(geometry):
    dispatcher, _, _ = geometry
    signatures = tuple(getattr(dispatcher, "signatures", ()))
    rng = np.random.default_rng(731)
    for _ in range(256):
        assert_reference(geometry, random_inputs(rng))
    assert tuple(getattr(dispatcher, "signatures", ())) == signatures


def test_seed731_scaling_actual_inventory_and_equity_preserves_geometry(geometry):
    _, python, _ = geometry
    rng = np.random.default_rng(731)
    for _ in range(64):
        values = random_inputs(rng)
        scale = float(rng.uniform(0.01, 100.0))
        original = assert_reference(geometry, values)
        scaled = call(python, values | {
            "position": values["position"] * scale, "equity": values["equity"] * scale,
        })
        assert_numeric_result(scaled, (
            original[0] * scale, original[1], original[2], original[3],
            original[4] * scale, original[5], original[6],
        ))


@pytest.mark.parametrize("field", [
    "equity", "position", "last_reference", "open_price", "high", "low", "close",
    "contract_size", "maintenance_ratio", "close_funding_rate",
])
@pytest.mark.parametrize("value", [np.nan, np.inf, -np.inf])
def test_nonfinite_scalar_inputs_fail_before_any_early_exit(geometry, field, value):
    _, python, _ = geometry
    with pytest.raises(ValueError, match="finite"):
        call(python, inputs(equity=-1.0) | {field: value})


@pytest.mark.parametrize("field", ["last_reference", "open_price", "high", "low", "close", "contract_size"])
@pytest.mark.parametrize("value", [0.0, -1.0])
def test_prices_and_multiplier_must_be_strictly_positive(geometry, field, value):
    _, python, _ = geometry
    with pytest.raises(ValueError, match="positive"):
        call(python, inputs() | {field: value})


@pytest.mark.parametrize("field", ["stop", "target"])
@pytest.mark.parametrize("value", [0.0, -1.0, np.inf, -np.inf])
def test_only_nan_is_an_absent_protection_not_invalid_finite_or_infinity(geometry, field, value):
    _, python, _ = geometry
    with pytest.raises(ValueError, match="NaN or finite positive"):
        call(python, inputs() | {field: value})


def test_nan_protections_and_zero_maintenance_are_valid(geometry):
    result = assert_reference(geometry, inputs(
        position=1.0, stop=np.nan, target=np.nan, maintenance_ratio=0.0,
    ))
    assert_numeric_result(result, (1000.0, 100.0, 0, np.nan, 0.0, False, False))


def test_negative_maintenance_ratio_is_not_admitted(geometry):
    _, python, _ = geometry
    with pytest.raises(ValueError, match="nonnegative"):
        call(python, inputs(maintenance_ratio=-0.001))


@pytest.mark.parametrize("field", ARGUMENTS[:11] + ("close_funding_rate",))
@pytest.mark.parametrize("value", [True, np.bool_(False), "1", 1.0 + 0.0j, [1.0], np.array([1.0]), np.array(1.0), None])
def test_numeric_inputs_are_real_scalars_not_booleans_strings_or_vectors(geometry, field, value):
    _, python, _ = geometry
    with pytest.raises(TypeError, match="real numeric scalars"):
        call(python, inputs() | {field: value})


@pytest.mark.parametrize("field", ["high_first", "has_close_funding", "improve_tp_gap"])
@pytest.mark.parametrize("value", [0, 1, 0.0, np.nan, "yes", None])
def test_flags_require_booleans(geometry, field, value):
    _, python, _ = geometry
    with pytest.raises(TypeError, match="requires a boolean"):
        call(python, inputs() | {field: value})


def test_numpy_numeric_and_boolean_scalars_have_primitive_outputs(geometry):
    values = inputs(
        equity=np.int64(1000), position=np.float32(19.0), contract_size=np.int32(1),
        maintenance_ratio=np.float64(0.005), high_first=np.bool_(False),
        has_close_funding=np.bool_(False), improve_tp_gap=np.bool_(False),
    )
    assert_numeric_result(assert_reference(geometry, values), (
        810.0, 90.0, 5, np.nan, 0.0, False, False,
    ))


@pytest.mark.parametrize("overrides", [
    dict(position=1e308, last_reference=90.0, contract_size=10.0),
    dict(equity=1e308, position=1e307, last_reference=90.0),
    dict(position=1e308, high=100.0, low=100.0),
    dict(equity=1e300, position=1e150, last_reference=1e150, open_price=1e150,
         high=1e150, low=1e150, close=1e150, maintenance_ratio=1e20),
    dict(equity=-1e308, position=1.0, last_reference=1e308, open_price=1e308,
         high=1e308, low=1e308, close=1e308, maintenance_ratio=1.0),
    dict(equity=1e308, position=-1.0, last_reference=1.0, open_price=1.0,
         high=1e308, low=1.0, close=1.0, maintenance_ratio=1.0, high_first=True),
    dict(equity=1e250, position=1.0, last_reference=1e200, open_price=1e200,
         high=1e200, low=1e200, close=1e200, has_close_funding=True, close_funding_rate=1e200),
    dict(equity=1e308, position=1.0, last_reference=1.0, open_price=1.0,
         high=1.0, low=1.0, close=1.0, has_close_funding=True, close_funding_rate=-1e308),
])
def test_unrepresentable_arithmetic_fails_instead_of_returning_infinity(geometry, overrides):
    _, python, _ = geometry
    values = inputs(stop=np.nan, target=np.nan, maintenance_ratio=0.0) | overrides
    with pytest.raises(ValueError, match="overflow"):
        call(python, values)


def test_real_dispatcher_nopython_numeric_tuple_and_error_witness(geometry):
    dispatcher, _, _ = geometry
    assert not numba_config.DISABLE_JIT, "real dispatcher geometry witness requires JIT enabled"
    cases = (
        inputs(),
        inputs(position=-19.123456789, stop=110.0, maintenance_ratio=0.005, high_first=True),
        inputs(position=100.0, maintenance_ratio=0.1, stop=100.0, target=100.0),
        inputs(position=2.0, open_price=120.0, high=125.0, low=75.0,
               stop=95.0, target=110.0, improve_tp_gap=True),
        inputs(position=19.0, high=100.0, low=100.0, stop=np.nan,
               maintenance_ratio=0.5, has_close_funding=True, close_funding_rate=0.0),
        inputs(position=19.0, high=100.0, low=100.0, stop=np.nan,
               maintenance_ratio=0.5, has_close_funding=True, close_funding_rate=0.03),
        inputs(equity=600.0, position=10.0, high=105.0, low=95.0, close=110.0,
               stop=np.nan, target=110.0, maintenance_ratio=0.5,
               has_close_funding=True, close_funding_rate=0.2),
        inputs(equity=100.0, position=10.0, high=105.0, low=95.0, close=90.0,
               stop=90.0, maintenance_ratio=0.0,
               has_close_funding=True, close_funding_rate=-1.0),
        inputs(position=19.0, maintenance_ratio=0.005,
               has_close_funding=True, close_funding_rate=0.1),
        inputs(position=0.0, stop=np.nan, has_close_funding=True),
    )
    for values in cases:
        assert_reference(geometry, values, function=dispatcher)
    with pytest.raises(ValueError, match="positive"):
        call(dispatcher, inputs(close=0.0))
    with pytest.raises(ValueError, match="overflow"):
        call(dispatcher, inputs(position=1e308, last_reference=90.0, contract_size=10.0))
    assert dispatcher.nopython_signatures
    assert len(dispatcher.nopython_signatures) == len(dispatcher.signatures)
    assert dispatcher.targetoptions["nopython"] is True
    assert dispatcher.targetoptions["nogil"] is True
    assert not dispatcher.targetoptions.get("fastmath", False)
    assert all(not result.objectmode for result in dispatcher.overloads.values())
