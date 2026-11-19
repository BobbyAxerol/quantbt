"""Cold exact bracket oracles, never an account, native extension, or JIT."""
from __future__ import annotations

import builtins
from copy import copy, deepcopy
from dataclasses import FrozenInstanceError
from decimal import Decimal, Inexact, Rounded, localcontext
from fractions import Fraction
import importlib.util
import inspect
from itertools import product
from math import ceil, floor
from pathlib import Path
import pickle
import sys
from types import ModuleType, SimpleNamespace as NS

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def cold(monkeypatch):
    package = "_q12116_contingent_contract_cold"
    real_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        assert name.split(".")[0] not in {
            "quantbt", "_quantbt_native", "quantbt_native", "numba", "optuna",
        }, f"unexpected financial/native/JIT import: {name}"
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)
    for suffix in ("", ".contracts"):
        module = ModuleType(package + suffix)
        module.__path__ = []
        monkeypatch.setitem(sys.modules, module.__name__, module)

    def load(suffix):
        path = ROOT / "src/quantbt/contracts" / (suffix + ".py")
        spec = importlib.util.spec_from_file_location(package + ".contracts." + suffix, path)
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, spec.name, module)
        spec.loader.exec_module(module)
        return module

    shared = load("_shared")
    numeric = load("numeric")
    contingent = load("contingent")
    return NS(module=contingent, numeric=numeric, Error=shared.ContractError)


def resolve(cold, spec, *, numerator=110, denominator=1, side=1, profit=True, rounding="exact"):
    return cold.module.resolve_level_v1(
        spec, anchor_numerator=numerator, anchor_denominator=denominator,
        entry_side=side, is_profit=profit, rounding=cold.numeric.RoundingMode(rounding),
    )


def test_reuses_shared_numeric_errors_counts_checks_and_all_rounding_modes(cold):
    for name in ("ContractError", "RoundingMode", "checked_count", "_checked", "_rounded", "_fail"):
        assert getattr(cold.module, name) is getattr(cold.numeric, name)
    parameters = inspect.signature(cold.module.resolve_level_v1).parameters
    for name in ("anchor_numerator", "anchor_denominator", "entry_side", "is_profit", "rounding"):
        assert parameters[name].kind is inspect.Parameter.KEYWORD_ONLY
        assert parameters[name].default is inspect.Parameter.empty


@pytest.mark.parametrize("side,profit,numerator,denominator,expected", (
    (1, False, 1, 10, 99), (1, True, 1, 5, 132),
    (-1, False, 1, 10, 121), (-1, True, 1, 5, 88),
))
def test_actual_anchor_110_not_signal_100_resolves_named_long_short_oracles(
    cold, side, profit, numerator, denominator, expected,
):
    spec = cold.module.LevelSpecV1("fraction", numerator, denominator)
    assert resolve(cold, spec, side=side, profit=profit) == expected


def test_actual_weighted_sum_1060_over_10_anchors_vwap_106_without_signal_guessing(cold):
    weighted = 4 * 100 + 6 * 110
    assert weighted == 1060 and Fraction(weighted, 10) == 106
    spec = cold.module.LevelSpecV1("distance_ticks", 1)
    assert resolve(cold, spec, numerator=weighted, denominator=10, profit=False) == 105
    assert resolve(cold, spec, numerator=weighted, denominator=10, profit=True) == 107
    assert resolve(cold, spec, numerator=weighted, denominator=10, side=-1, profit=False) == 107


def test_fractional_vwap_is_not_rounded_before_relative_level_resolution(cold):
    spec = cold.module.LevelSpecV1("fraction", 1, 3)
    assert Fraction(213, 2) == Fraction(1065, 10)
    assert resolve(cold, spec, numerator=213, denominator=2) == 142
    assert resolve(cold, spec, numerator=213, denominator=2, profit=False) == 71


@pytest.mark.parametrize("rounding,expected", (
    ("exact", None), ("floor", 109), ("ceiling", 110),
    ("toward_zero", 109), ("half_even", 110),
))
def test_fractional_tick_distance_has_explicit_existing_rounding_policy(cold, rounding, expected):
    spec = cold.module.LevelSpecV1("distance_ticks", 3)
    if expected is None:
        with pytest.raises(cold.Error) as caught:
            resolve(cold, spec, numerator=213, denominator=2, rounding=rounding)
        assert caught.value.code == "OFF_GRID"
    else:
        assert resolve(cold, spec, numerator=213, denominator=2, rounding=rounding) == expected
        assert cold.module.resolve_level_v1(
            spec, anchor_numerator=213, anchor_denominator=2,
            entry_side=1, is_profit=True, rounding=rounding,
        ) == expected


@pytest.mark.parametrize("anchor,expected", ((211, 108), (213, 110)))
def test_half_even_ties_use_resolved_tick_parity_not_anchor_parity(cold, anchor, expected):
    spec = cold.module.LevelSpecV1("distance_ticks", 3)
    assert resolve(cold, spec, numerator=anchor, denominator=2, rounding="half_even") == expected


def test_absolute_ticks_do_not_depend_on_anchor_side_or_profit_direction(cold):
    spec = cold.module.LevelSpecV1("absolute_ticks", 77)
    for side, profit, rounding in product((-1, 1), (False, True), cold.numeric.RoundingMode):
        assert resolve(cold, spec, numerator=213, denominator=2, side=side,
                       profit=profit, rounding=rounding) == 77


def test_positive_fraction_may_exceed_one_only_when_resolved_price_remains_positive(cold):
    spec = cold.module.LevelSpecV1("fraction", 3, 2)
    assert resolve(cold, spec, numerator=10) == 25
    assert resolve(cold, spec, numerator=10, side=-1, profit=False) == 25
    for side, profit in ((1, False), (-1, True)):
        with pytest.raises(cold.Error, match="PRICE_DOMAIN"):
            resolve(cold, spec, numerator=10, side=side, profit=profit)


def test_zero_negative_and_rounded_to_zero_prices_are_never_repaired(cold):
    for spec in (cold.module.LevelSpecV1("distance_ticks", 110),
                 cold.module.LevelSpecV1("distance_ticks", 111),
                 cold.module.LevelSpecV1("fraction", 1)):
        for mode in cold.numeric.RoundingMode:
            with pytest.raises(cold.Error, match="PRICE_DOMAIN"):
                resolve(cold, spec, profit=False, rounding=mode)
    spec = cold.module.LevelSpecV1("distance_ticks", 1)
    for mode in ("floor", "toward_zero", "half_even"):
        with pytest.raises(cold.Error, match="PRICE_DOMAIN"):
            resolve(cold, spec, numerator=3, denominator=2, profit=False, rounding=mode)
    assert resolve(cold, spec, numerator=3, denominator=2, profit=False, rounding="ceiling") == 1


@pytest.mark.parametrize("kind", ("absolute_ticks", "distance_ticks"))
def test_absolute_and_distance_are_integer_tick_counts_not_rational_tick_specs(cold, kind):
    with pytest.raises(cold.Error):
        cold.module.LevelSpecV1(kind, 2, 2)


@pytest.mark.parametrize("kind", (None, True, "", "ticks", "fraction ", [], {}))
@pytest.mark.parametrize("constructor", ("LevelSpecV1", "QuantitySpecV1"))
def test_unknown_kind_never_selects_an_implicit_policy(cold, kind, constructor):
    with pytest.raises(cold.Error):
        getattr(cold.module, constructor)(kind, 1)


@pytest.mark.parametrize("value", (True, False, 1.0, "1", Decimal("1"), None,
                                   float("nan"), float("inf"), 0, -1, 2**63, -(2**63) - 1))
@pytest.mark.parametrize("field", ("numerator", "denominator"))
@pytest.mark.parametrize("constructor,kind", (("LevelSpecV1", "fraction"), ("QuantitySpecV1", "share")))
def test_spec_components_are_positive_int64_counts_without_bool_or_decimal_coercion(
    cold, value, field, constructor, kind,
):
    components = dict(numerator=1, denominator=1)
    components[field] = value
    with pytest.raises(cold.Error) as caught:
        getattr(cold.module, constructor)(kind, **components)
    assert caught.value.code and caught.value.field and caught.value.action


@pytest.mark.parametrize("field,value", (
    ("anchor_numerator", True), ("anchor_denominator", False),
    ("anchor_numerator", 110.0), ("anchor_denominator", Decimal("1")),
    ("anchor_numerator", 0), ("anchor_denominator", -1),
    ("entry_side", True), ("entry_side", 1.0), ("entry_side", 0), ("entry_side", 2),
    ("is_profit", 1), ("is_profit", None), ("rounding", "implicit"),
))
def test_anchor_direction_and_rounding_guards_are_explicit(cold, field, value):
    options = dict(anchor_numerator=110, anchor_denominator=1, entry_side=1,
                   is_profit=True, rounding=cold.numeric.RoundingMode.EXACT)
    options[field] = value
    with pytest.raises(cold.Error):
        cold.module.resolve_level_v1(cold.module.LevelSpecV1("distance_ticks", 1), **options)


def test_level_resolver_requires_a_typed_level_not_a_quantity_or_mapping(cold):
    for spec in (None, {}, "fraction", cold.module.QuantitySpecV1("share", 1, 2)):
        with pytest.raises(cold.Error):
            resolve(cold, spec)


def test_i128_anchors_are_wider_than_int64_but_final_ticks_remain_int64(cold):
    wide = 2**80
    spec = cold.module.LevelSpecV1("distance_ticks", 1)
    assert resolve(cold, spec, numerator=wide, denominator=wide) == 2
    assert resolve(cold, spec, numerator=cold.numeric.I128_MAX,
                   denominator=cold.numeric.I128_MAX) == 2
    maximum = cold.numeric.I64_MAX
    assert resolve(cold, cold.module.LevelSpecV1("absolute_ticks", maximum)) == maximum
    with pytest.raises(cold.Error, match="NUMERIC_OVERFLOW"):
        resolve(cold, spec, numerator=maximum)


@pytest.mark.parametrize("field", ("numerator", "denominator"))
@pytest.mark.parametrize("sign", (-1, 1))
def test_anchor_components_enforce_symmetric_i128_not_unbounded_python_ints(cold, field, sign):
    values = dict(numerator=110, denominator=1)
    values[field] = sign * (cold.numeric.I128_MAX + 1)
    with pytest.raises(cold.Error, match="NUMERIC_OVERFLOW"):
        resolve(cold, cold.module.LevelSpecV1("absolute_ticks", 1), **values)


def test_checked_level_products_denominators_and_sums_cannot_overflow_i128(cold):
    maximum = cold.numeric.I128_MAX
    cases = (
        (cold.module.LevelSpecV1("distance_ticks", 1), maximum, 1, True),
        (cold.module.LevelSpecV1("distance_ticks", 2), 1, maximum, False),
        (cold.module.LevelSpecV1("fraction", 2), maximum, 1, True),
        (cold.module.LevelSpecV1("fraction", 1, 2), 1, maximum, True),
    )
    for spec, numerator, denominator, profit in cases:
        with pytest.raises(cold.Error, match="NUMERIC_OVERFLOW"):
            resolve(cold, spec, numerator=numerator, denominator=denominator, profit=profit)


def test_ratio_cross_cancellation_matches_native_checked_intermediate_order(cold):
    maximum = cold.numeric.I128_MAX
    spec = cold.module.LevelSpecV1("fraction", 1, 2)
    assert resolve(cold, spec, numerator=2, denominator=maximum,
                   rounding="ceiling") == 1
    assert resolve(cold, cold.module.LevelSpecV1("fraction", 2, 2),
                   numerator=maximum, denominator=maximum) == 2


def _expected_round(value, mode):
    if mode == "exact":
        return value.numerator if value.denominator == 1 else None
    if mode == "floor":
        return floor(value)
    if mode == "ceiling":
        return ceil(value)
    return int(value) if mode == "toward_zero" else round(value)


def test_bounded_rational_level_properties_agree_with_independent_fraction_oracle(cold):
    specs = (cold.module.LevelSpecV1("absolute_ticks", 7),
             cold.module.LevelSpecV1("distance_ticks", 2),
             cold.module.LevelSpecV1("fraction", 1, 3),
             cold.module.LevelSpecV1("fraction", 3, 2))
    for numerator, denominator, side, profit, spec, mode in product(
        range(1, 9), range(1, 4), (-1, 1), (False, True), specs, cold.numeric.RoundingMode,
    ):
        anchor = Fraction(numerator, denominator)
        direction = side if profit else -side
        value = (Fraction(spec.numerator) if spec.kind == "absolute_ticks" else
                 anchor + direction * spec.numerator if spec.kind == "distance_ticks" else
                 anchor * (1 + direction * Fraction(spec.numerator, spec.denominator)))
        expected = _expected_round(value, mode.value)
        if value <= 0 or expected is None or expected <= 0:
            with pytest.raises(cold.Error):
                resolve(cold, spec, numerator=numerator, denominator=denominator,
                        side=side, profit=profit, rounding=mode)
        else:
            assert resolve(cold, spec, numerator=numerator, denominator=denominator,
                           side=side, profit=profit, rounding=mode) == expected


def test_actual_seven_not_requested_ten_four_twenty_percent_targets_leave_runner_three(cold):
    targets = (cold.module.QuantitySpecV1("share", 1, 5),) * 4
    result = cold.module.allocate_targets_v1(7, targets)
    assert result.target_lots == (1, 1, 1, 1) and result.runner_lots == 3
    requested = cold.module.allocate_targets_v1(10, targets)
    assert requested.target_lots == (2, 2, 2, 2) and requested.runner_lots == 2


def test_arbitrary_decimal_shares_are_explicit_integer_ratios_and_keep_floor_dust(cold):
    targets = tuple(cold.module.QuantitySpecV1("share", numerator, 10) for numerator in (1, 2, 7))
    result = cold.module.allocate_targets_v1(7, targets)
    assert result.target_lots == (0, 1, 4) and result.runner_lots == 2
    assert cold.module.allocate_targets_v1(1, (cold.module.QuantitySpecV1("share", 1, 5),) * 4
                                          ).target_lots == (0, 0, 0, 0)


@pytest.mark.parametrize("shares", (((3, 5), (3, 5)),
    ((30000000000000001, 100000000000000000), (70000000000000000, 100000000000000000))))
def test_total_shares_above_one_reject_before_floor_even_when_floor_hides_excess(cold, monkeypatch, shares):
    targets = tuple(cold.module.QuantitySpecV1("share", n, d) for n, d in shares)

    def forbidden(*args, **kwargs):
        pytest.fail("oversubscribed exact shares reached floor rounding")

    monkeypatch.setattr(cold.module, "_rounded", forbidden)
    with pytest.raises(cold.Error, match="TARGET_OVERSUBSCRIPTION"):
        cold.module.allocate_targets_v1(1, targets)


def test_fixed_and_mixed_targets_never_clip_or_renormalize_actual_lots(cold):
    fixed = lambda count: cold.module.QuantitySpecV1("fixed_lots", count)
    share = lambda n, d: cold.module.QuantitySpecV1("share", n, d)
    for targets in ((fixed(8),), (fixed(4), fixed(4)), (fixed(4), share(3, 5)),
                    (share(1, 1), fixed(1))):
        with pytest.raises(cold.Error, match="TARGET_OVERSUBSCRIPTION"):
            cold.module.allocate_targets_v1(7, targets)
    result = cold.module.allocate_targets_v1(7, (fixed(2), share(1, 2), share(1, 4)))
    assert result.target_lots == (2, 3, 1) and result.runner_lots == 1


def test_quantity_share_domain_and_fixed_denominator_are_not_price_distance_rules(cold):
    with pytest.raises(cold.Error):
        cold.module.QuantitySpecV1("share", 3, 2)
    with pytest.raises(cold.Error):
        cold.module.QuantitySpecV1("fixed_lots", 2, 2)
    full = cold.module.QuantitySpecV1("share", 2, 2)
    assert cold.module.allocate_targets_v1(7, (full,)).target_lots == (7,)


def test_sixty_four_targets_is_the_exact_bound_and_each_uses_the_same_actual_q0(cold):
    targets = (cold.module.QuantitySpecV1("share", 1, 64),) * 64
    result = cold.module.allocate_targets_v1(128, targets)
    assert result.target_lots == (2,) * 64 and result.runner_lots == 0
    with pytest.raises(cold.Error):
        cold.module.allocate_targets_v1(128, targets + targets[:1])
    maximum = cold.numeric.I64_MAX
    large = cold.module.allocate_targets_v1(maximum, targets)
    assert large.target_lots == (maximum // 64,) * 64 and large.runner_lots == 63


@pytest.mark.parametrize("value", (True, False, 7.0, "7", Decimal("7"), None, 0, -1, 2**63, -(2**63) - 1))
def test_actual_lots_are_positive_int64_not_requested_or_coerced_counts(cold, value):
    with pytest.raises(cold.Error):
        cold.module.allocate_targets_v1(value, (cold.module.QuantitySpecV1("fixed_lots", 1),))


def test_targets_are_a_nonempty_bounded_typed_tuple_not_a_mutable_or_guessed_collection(cold):
    spec = cold.module.QuantitySpecV1("share", 1, 2)
    for targets in ((), [spec], iter((spec,)), None, "share", (None,), (True,),
                    (cold.module.LevelSpecV1("absolute_ticks", 1),)):
        with pytest.raises(cold.Error):
            cold.module.allocate_targets_v1(7, targets)


def test_int64_quantity_products_are_checked_in_i128_and_exact_share_sum_overflow_rejects(cold):
    maximum = cold.numeric.I64_MAX
    for target in (cold.module.QuantitySpecV1("fixed_lots", maximum),
                   cold.module.QuantitySpecV1("share", maximum, maximum)):
        result = cold.module.allocate_targets_v1(maximum, (target,))
        assert result.target_lots == (maximum,) and result.runner_lots == 0
    tiny = tuple(cold.module.QuantitySpecV1("share", 1, maximum - offset) for offset in (0, 2, 4))
    with pytest.raises(cold.Error, match="NUMERIC_OVERFLOW"):
        cold.module.allocate_targets_v1(7, tiny)


def test_share_addition_uses_gcd_common_denominator_before_checked_products(cold):
    maximum = cold.numeric.I64_MAX
    targets = tuple(cold.module.QuantitySpecV1("share", 1, denominator)
                    for denominator in (maximum, maximum - 2, maximum))
    result = cold.module.allocate_targets_v1(7, targets)
    assert result.target_lots == (0, 0, 0) and result.runner_lots == 7


def test_bounded_allocation_properties_match_independent_same_q0_fraction_floors(cold):
    shares = (Fraction(1, 5), Fraction(1, 4), Fraction(1, 3), Fraction(1, 2), Fraction(2, 3))
    for actual, left, right in product(range(1, 13), shares, shares):
        targets = tuple(cold.module.QuantitySpecV1("share", value.numerator, value.denominator)
                        for value in (left, right))
        if left + right > 1:
            with pytest.raises(cold.Error):
                cold.module.allocate_targets_v1(actual, targets)
        else:
            expected = (floor(actual * left), floor(actual * right))
            result = cold.module.allocate_targets_v1(actual, targets)
            assert result.target_lots == expected and result.runner_lots == actual - sum(expected)
            assert sum(result.target_lots) + result.runner_lots == actual


def test_frozen_specs_and_allocation_have_no_mutable_alias_and_survive_copy_pickle(cold):
    level = cold.module.LevelSpecV1("fraction", 1, 5)
    quantity = cold.module.QuantitySpecV1("share", 1, 5)
    allocation = cold.module.allocate_targets_v1(7, (quantity,) * 4)
    for value, field, replacement in ((level, "numerator", 2), (quantity, "denominator", 10),
                                      (allocation, "target_lots", (7,))):
        assert copy(value) == deepcopy(value) == pickle.loads(pickle.dumps(value)) == value
        with pytest.raises(FrozenInstanceError):
            setattr(value, field, replacement)
    assert isinstance(allocation.target_lots, tuple)
    with pytest.raises(cold.Error):
        cold.module.TargetAllocationV1([1], 6)
    for lots, runner in (((True,), 6), ((-1,), 8), ((1,), True), ((1,), -1), ((0,), 0)):
        with pytest.raises(cold.Error):
            cold.module.TargetAllocationV1(lots, runner)


def test_caller_decimal_context_cannot_change_explicit_rational_resolution(cold):
    with localcontext() as context:
        context.prec = 2
        context.traps[Inexact] = context.traps[Rounded] = True
        assert resolve(cold, cold.module.LevelSpecV1("fraction", 1, 5)) == 132
        allocation = cold.module.allocate_targets_v1(7, (cold.module.QuantitySpecV1("share", 1, 5),) * 4)
        assert allocation.target_lots == (1, 1, 1, 1) and allocation.runner_lots == 3
