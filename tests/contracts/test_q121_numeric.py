"""Q121-02-W02/W03, E121-02/03: boundary oracles, not engine certification.

Expected values are hand-calculated or independently enumerated with Fraction.
The same finite TSV is included by the pure Rust module's unit tests. Nothing
here requires or asserts a new capability in the installed native extension.
"""

from __future__ import annotations

import csv
from dataclasses import FrozenInstanceError
from decimal import Decimal, Inexact, InvalidOperation, Rounded, localcontext
from fractions import Fraction
from itertools import product
from pathlib import Path

import numpy as np
import pytest

from quantbt.contracts._shared import ContractError, canonical_json
from quantbt.contracts.numeric import (
    I64_MAX,
    I64_MIN,
    BudgetMode,
    CurrencyRoundingPolicyV1,
    DecimalQuantumV1,
    FeeCurrencyRole,
    NumericToleranceV1,
    PriceDomain,
    PricePolicyV1,
    PricePurpose,
    QuantityUnit,
    QuantityV1,
    RoundingMode,
    checked_count,
    common_lot_step,
    quote_budget_to_base,
    validate_rate,
)


CORPUS_PATH = (
    Path(__file__).resolve().parents[2]
    / "rust/crates/quantbt-domain/tests/fixtures/q121_numeric_v1.tsv"
)
with CORPUS_PATH.open(encoding="ascii", newline="") as source:
    CORPUS = tuple(csv.DictReader(source, delimiter="\t"))


def _decimal_list(text):
    return [] if not text else text.split(",")


def _evaluate(row):
    op, args = row["operation"], row["inputs"].split("|")
    if op == "decimal":
        return PricePolicyV1(DecimalQuantumV1("1"), PriceDomain.SIGNED).validate(args[0])
    if op == "count":
        return DecimalQuantumV1(args[0]).count(args[1], args[2])
    if op == "amount":
        return DecimalQuantumV1(args[0]).amount(int(args[1]))
    if op in ("add", "sub", "mul"):
        left = QuantityV1(int(args[2]), DecimalQuantumV1(args[0]), args[1])
        if op == "mul":
            return left.checked_mul(int(args[3])).count
        right = QuantityV1(int(args[5]), DecimalQuantumV1(args[3]), args[4])
        return (left.checked_add(right) if op == "add" else left.checked_sub(right)).count
    if op == "common":
        ratios = None if args[1] == "default" else _decimal_list(args[1])
        return common_lot_step(_decimal_list(args[0]), ratios)
    if op == "price":
        step, domain, lower, upper, value, purpose = args
        policy = PricePolicyV1(DecimalQuantumV1(step), domain, lower or None, upper or None)
        return policy.validate(value) if purpose == "validate" else policy.quantize(value, purpose)
    if op == "rate":
        return validate_rate(args[0], allow_negative=args[1] == "true")
    if op == "budget":
        budget, price, lot, mode, role, fee = args
        return quote_budget_to_base(budget, price, DecimalQuantumV1(lot),
                                    mode=mode, fee_role=role, fee_rate=fee)
    if op == "post":
        step, currency, mode, events = args
        policy = CurrencyRoundingPolicyV1(currency, DecimalQuantumV1(step), mode)
        with localcontext() as context:
            context.prec = 80
            return sum((policy.post(value) for value in _decimal_list(events)), Decimal(0))
    if op == "tolerance":
        unit, absolute, relative, left, right, comparison_unit = args
        return NumericToleranceV1(unit, float(absolute), float(relative)).close(
            float(left), float(right), unit=comparison_unit)
    raise AssertionError(f"unknown corpus operation: {op}")


@pytest.mark.parametrize("row", CORPUS, ids=lambda row: row["case_id"])
def test_q121_shared_finite_corpus(row):
    expected = row["expected"]
    if expected.startswith("error:"):
        with pytest.raises(ContractError) as caught:
            _evaluate(row)
        assert caught.value.code == expected.removeprefix("error:")
        assert caught.value.field and caught.value.action
    else:
        result = _evaluate(row)
        if expected in ("true", "false"):
            assert result is (expected == "true")
        else:
            assert result == Decimal(expected)


def test_q121_corpus_is_finite_and_has_no_duplicate_cases():
    assert 100 <= len(CORPUS) <= 256
    assert len({row["case_id"] for row in CORPUS}) == len(CORPUS)
    assert all(set(row) == {"case_id", "operation", "inputs", "expected"} for row in CORPUS)


def _enumerated_count(value, step, mode):
    candidates = range(-20, 21)
    if mode is RoundingMode.EXACT:
        return next((count for count in candidates if count * step == value), None)
    if mode is RoundingMode.FLOOR:
        return max(count for count in candidates if count * step <= value)
    if mode is RoundingMode.CEILING:
        return min(count for count in candidates if count * step >= value)
    if mode is RoundingMode.TOWARD_ZERO:
        feasible = [count for count in candidates if abs(count * step) <= abs(value)
                    and (count == 0 or (count > 0) == (value > 0))]
        return max(feasible, key=abs)
    return min(candidates, key=lambda count: (abs(count * step - value), count % 2))


@pytest.mark.parametrize("step", ["0.03", "0.06", "0.10"])
def test_q121_w03_rounding_against_independent_finite_enumeration(step):
    quantum, exact_step = DecimalQuantumV1(step), Fraction(step)
    for hundredths, mode in product(range(-40, 41), RoundingMode):
        value = Decimal(hundredths).scaleb(-2)
        expected = _enumerated_count(Fraction(hundredths, 100), exact_step, mode)
        if expected is None:
            with pytest.raises(ContractError, match="OFF_GRID"):
                quantum.count(value, mode)
        else:
            assert quantum.count(value, mode) == expected
            assert quantum.quantize(value, mode) == quantum.amount(expected)


def test_e121_03_lattice_minimality_with_independent_fraction_scan():
    for steps in product(("0.02", "0.03", "0.06", "0.10"), repeat=2):
        for ratios in product(("0.5", "1", "2"), repeat=2):
            expected = next(
                Fraction(index, 200) for index in range(1, 121)
                if all((Fraction(index, 200) * Fraction(ratio) / Fraction(step)).denominator == 1
                       for step, ratio in zip(steps, ratios))
            )
            result = common_lot_step(iter(steps), iter(ratios))
            assert Fraction(result) == expected
            assert common_lot_step(reversed(steps), reversed(ratios)) == result


def test_e121_03_capacity_is_floored_without_relaxing_leg_grids():
    step = common_lot_step(["0.06", "0.10"])
    package_grid = DecimalQuantumV1(step)
    amount = package_grid.quantize("0.50", RoundingMode.FLOOR)
    assert amount == Decimal("0.30")
    assert Decimal("0.50") - amount == Decimal("0.20")
    assert [DecimalQuantumV1(leg).count(amount) for leg in ("0.06", "0.10")] == [5, 3]
    assert package_grid.quantize("0.29", RoundingMode.FLOOR) == 0


def test_q121_w02_budget_floor_against_independent_rational_inequalities():
    lot = DecimalQuantumV1("0.1")
    for budget, price, rate, mode in product(
        ("0", "0.05", "1", "100"), ("0.5", "3", "10"), ("-0.1", "0", "0.1"), BudgetMode
    ):
        factor = 1 + Fraction(rate) if mode is BudgetMode.FEE_INCLUSIVE else Fraction(1)
        cost_per_lot = Fraction(price) * Fraction(lot.step) * factor
        expected_count = Fraction(budget) // cost_per_lot
        planned = quote_budget_to_base(budget, price, lot, mode=mode,
                                       fee_role=FeeCurrencyRole.QUOTE, fee_rate=rate)
        assert Fraction(planned) == expected_count * Fraction(lot.step)
        assert expected_count * cost_per_lot <= Fraction(budget)
        assert (expected_count + 1) * cost_per_lot > Fraction(budget)


def test_q121_w02_budget_planning_is_not_posted_affordability():
    gross = quote_budget_to_base("0.015", "1", DecimalQuantumV1("0.001"),
                                mode="fee_inclusive", fee_role="quote", fee_rate="0.1")
    assert gross == Decimal("0.013")
    posting = CurrencyRoundingPolicyV1("asset:quote", DecimalQuantumV1("0.01"), "ceiling")
    actual_fee = posting.post(gross * Decimal("0.1"))
    assert actual_fee == Decimal("0.01")
    assert gross + actual_fee > Decimal("0.015")


def test_q121_w03_decimal_context_cannot_change_exact_results():
    with localcontext() as context:
        context.prec = 2
        context.traps[Inexact] = True
        context.traps[Rounded] = True
        lot = DecimalQuantumV1("0.0100")
        assert lot.amount(I64_MAX) == Decimal("92233720368547758.07")
        assert lot.count("-92233720368547758.08") == I64_MIN
        assert common_lot_step(["0.06", "0.10"], ["3", "2"]) == Decimal("0.1")
        assert CurrencyRoundingPolicyV1("asset:quote", lot).post("0.015") == Decimal("0.02")
        assert PricePolicyV1(lot, "bounded", "0", "1").quantize("0.255", "mark") == Decimal("0.26")
        assert quote_budget_to_base("100", "3", DecimalQuantumV1("0.1"),
                                    mode="fee_inclusive", fee_role="quote", fee_rate="0.1") == Decimal("30.3")


def test_q121_w03_invalid_decimal_errors_ignore_caller_traps():
    for trap in (False, True):
        with localcontext() as context:
            context.traps[InvalidOperation] = trap
            with pytest.raises(ContractError) as caught:
                DecimalQuantumV1("0.1").count("invalid")
            assert caught.value.code == "INVALID_NUMBER"


@pytest.mark.parametrize("steps,ratios", [(None, None), (1, None), ("0.1", None),
                                        (["0.1"], 1), (["0.1"], "1")])
def test_e121_03_noncollection_lots_fail_actionably(steps, ratios):
    with pytest.raises(ContractError, match="INVALID_LOTS"):
        common_lot_step(steps, ratios)


@pytest.mark.parametrize("value", [True, False, 1.0, Decimal("1"), "1", None])
def test_q121_w03_counts_never_round_or_coerce(value):
    with pytest.raises(ContractError, match="INVALID_COUNT"):
        checked_count(value)


def test_q121_w03_numpy_integer_bounds_are_checked_as_integers():
    assert checked_count(np.int64(I64_MIN)) == I64_MIN
    assert checked_count(np.uint64(I64_MAX)) == I64_MAX
    assert type(checked_count(np.uint64(1))) is int
    for value in (np.uint64(2**63), np.uint64(2**64 - 1)):
        with pytest.raises(ContractError, match="NUMERIC_OVERFLOW"):
            checked_count(value)


@pytest.mark.parametrize("value", [None, True, [], object(), "bad"])
def test_q121_w03_invalid_scalars_fail_actionably(value):
    with pytest.raises(ContractError, match="INVALID_NUMBER"):
        DecimalQuantumV1("0.1").count(value)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), Decimal("sNaN"), "-Infinity"])
def test_q121_w03_nonfinite_scalars_never_become_zero(value):
    with pytest.raises(ContractError, match="NONFINITE_NUMBER"):
        DecimalQuantumV1("0.1").count(value)


def test_q121_w03_float_boundary_uses_shortest_decimal_without_epsilon():
    assert DecimalQuantumV1("0.1").count(0.3) == 3
    with pytest.raises(ContractError, match="OFF_GRID"):
        DecimalQuantumV1("0.1").count(0.1 + 0.2)


@pytest.mark.parametrize("unit", list(QuantityUnit))
def test_q121_w02_typed_signed_quantity_is_immutable(unit):
    quantity = QuantityV1(-3, DecimalQuantumV1("0.1"), unit)
    assert quantity.amount == Decimal("-0.3")
    assert quantity.checked_add(quantity.checked_mul(-1)).count == 0
    with pytest.raises(FrozenInstanceError):
        quantity.count = 0


@pytest.mark.parametrize("bad", ["", " quote", "quote ", "quo\nte", "x" * 513])
def test_q121_w03_currency_and_tolerance_units_use_shared_identity_rules(bad):
    with pytest.raises(ContractError, match="INVALID_IDENTITY"):
        CurrencyRoundingPolicyV1(bad, DecimalQuantumV1("0.01"))
    with pytest.raises(ContractError, match="INVALID_IDENTITY"):
        NumericToleranceV1(bad, 0, 0)


@pytest.mark.parametrize("value", [True, "0.1", Decimal("0.1"), -0.1, float("inf"), 10**1000])
def test_q121_w03_invalid_tolerance_never_leaks_raw_conversion_errors(value):
    with pytest.raises(ContractError, match="INVALID_TOLERANCE"):
        NumericToleranceV1("quote", value, 0)
    with pytest.raises(ContractError, match="INVALID_TOLERANCE"):
        NumericToleranceV1("quote", 0, value)


@pytest.mark.parametrize("value,code", [(True, "INVALID_NUMBER"), ("1", "INVALID_NUMBER"),
                                       (10**1000, "NUMERIC_OVERFLOW")])
def test_q121_w03_analytical_comparison_has_typed_finite_inputs(value, code):
    with pytest.raises(ContractError, match=code):
        NumericToleranceV1("quote", 0, 0).close(value, 0, unit="quote")


def test_q121_w03_tolerances_do_not_relax_exact_grids():
    assert NumericToleranceV1("base", 0.01, 0).close(0.3, 0.301, unit="base")
    with pytest.raises(ContractError, match="OFF_GRID"):
        DecimalQuantumV1("0.1").count("0.301")
    with pytest.raises(ContractError, match="UNIT_MISMATCH"):
        NumericToleranceV1("base", 0.01, 0).close(0.3, 0.301, unit="quote")


def test_e121_02_domains_are_explicit_and_do_not_infer_product_names():
    assert PriceDomain.STRICT_POSITIVE is PriceDomain.POSITIVE
    with pytest.raises(ContractError, match="INVALID_NUMERIC_POLICY"):
        PricePolicyV1(DecimalQuantumV1("0.1"), "option")
    with pytest.raises(ContractError, match="INVALID_NUMERIC_POLICY"):
        validate_rate("-0.1", allow_negative="yes")
    assert validate_rate("-0.1", allow_negative=True) == Decimal("-0.1")


def test_q121_w03_exact_exports_keep_strings_and_integer_counts():
    text = canonical_json({"amount": DecimalQuantumV1("0.01").amount(I64_MAX), "count": I64_MAX})
    assert text == '{"amount":"92233720368547758.07","count":9223372036854775807}'
