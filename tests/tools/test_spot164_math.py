"""Pure literal oracles only; importing/running native fixtures is forbidden.

Triangle numbers come from tests/packages_q12111/test_public_packages.py;
basket numbers come from tests/families_q12112/funding_calendar.py. These tests
restate their supplied fills, not their matching/reservation/clock machinery.
"""
from dataclasses import FrozenInstanceError, replace
from decimal import Decimal, localcontext
from fractions import Fraction

import pytest

from tools.q121_runtime.spot164_math import (
    Currency, CurrencyCount, ResourceAllocation, SpotFee, SpotFill, SpotLeg,
    SpotResource, allocate, consume, fee_inclusive_buy_lots, fill_fees,
    fill_flows, require_funded, resource_from_fills,
)


def counts(rows):
    return {row.currency.code: row.count for row in rows}


def triangle():
    a, b, c = (Currency(code, "0.0001") for code in ("A", "B", "C"))
    ab = SpotLeg("ab", a, b, "0.0001", "1",
                 (SpotFee(b, "quote_notional", "0.01"),))
    bc = SpotLeg("bc", b, c, "0.0001", "1",
                 (SpotFee(c, "quote_notional", "0.01"),))
    ac = SpotLeg("ac", a, c, "0.0001", "1",
                 (SpotFee(a, "base_quantity", "0.01"),))
    return a, b, c, ab, bc, ac


def test_triangle_literal_full_net_outputs_and_three_fill_fees():
    a, b, c, ab, bc, ac = triangle()
    first = SpotFill("f1", ab, "sell", 1_000_000, 2)
    second = SpotFill("f2", bc, "sell", 1_980_000, 3)
    third = SpotFill("f3", ac, "buy", 980_100, 6)
    assert counts(require_funded(first, (CurrencyCount(a, 1_000_000),))) == {
        "A": -1_000_000, "B": 1_980_000}
    assert counts(fill_fees(first)) == {"B": 20_000}
    assert counts(fill_flows(second)) == {"B": -1_980_000, "C": 5_880_600}
    assert counts(fill_fees(second)) == {"C": 59_400}
    assert counts(fill_flows(third)) == {"A": 970_299, "C": -5_880_600}
    assert counts(fill_fees(third)) == {"A": 9_801}

    rb = allocate(resource_from_fills("ab", b, (first,)), "bc", maximum_count=10_000_000)
    assert rb.allocations[0].limit_count == 1_980_000
    rb = consume(rb, "bc", second, available=(CurrencyCount(b, 1_980_000),))
    assert (rb.unallocated_count, rb.undebited_count) == (0, 0)
    rc = allocate(resource_from_fills("bc", c, (second,)), "ac", maximum_count=10_000_000)
    assert fee_inclusive_buy_lots(ac, 6, CurrencyCount(c, 5_880_600), 10_000_000) == 980_100
    rc = consume(rc, "ac", third, available=(CurrencyCount(c, 5_880_600),))
    assert (rc.undebited_count, rc.allocations[0].remaining_count) == (0, 0)
    assert 1_000_000 + counts(fill_flows(first))["A"] + counts(fill_flows(third))["A"] == 970_299


def test_triangle_literal_partial_cap_preserves_unswept_currency():
    a, b, c, ab, bc, ac = triangle()
    first = SpotFill("f1", ab, "sell", 1_000_000, 2)
    second = SpotFill("f2", bc, "sell", 1_980_000, 3)
    third = SpotFill("f3", ac, "buy", 500_000, 6)
    resource = allocate(resource_from_fills("bc", c, (second,)), "ac", maximum_count=3_000_000)
    assert fee_inclusive_buy_lots(ac, 6, CurrencyCount(c, 3_000_000), 10_000_000) == 500_000
    updated = consume(resource, "ac", third, available=(CurrencyCount(c, 5_880_600),))
    assert counts(fill_flows(third)) == {"A": 495_000, "C": -3_000_000}
    assert (updated.unallocated_count, updated.undebited_count) == (2_880_600, 2_880_600)
    assert resource.undebited_count == 5_880_600  # Immutable predecessor, no hidden drain.
    assert counts(fill_flows(first)) == {"A": -1_000_000, "B": 1_980_000}


def test_basket_literal_partial_fills_share_one_cash_budget_not_three_wallets():
    cash = Currency("CASH", ".01")
    a, b = Currency("A", ".01"), Currency("B", ".01")
    fee = SpotFee(cash, "quote_notional", ".01")
    first = SpotFill("basket-a", SpotLeg("a", a, cash, 1, 1, (fee,)), "buy", 4, 10)
    second = SpotFill("basket-b", SpotLeg("b", b, cash, 1, 1, (fee,)), "buy", 2, 20)
    assert counts(require_funded(first, (CurrencyCount(cash, 15_000),))) == {
        "A": 400, "CASH": -4_040}
    assert counts(require_funded(second, (CurrencyCount(cash, 10_960),))) == {
        "B": 200, "CASH": -4_040}
    assert fill_fees(first)[0].count == fill_fees(second)[0].count == 40
    assert 15_000 - 4_040 - 4_040 == 6_920 == 2_880 + 4_040
    # 4,040 reserved leaves are an external fixture fact, not available funds.
    third = SpotFill("basket-c", SpotLeg("c", Currency("C", ".01"), cash, 1, 1, (fee,)),
                     "buy", 1, 30)
    with pytest.raises(ValueError, match="unfunded debit"):
        require_funded(third, (CurrencyCount(cash, 2_880),))


@pytest.mark.parametrize("amount,expected", [
    (".025", 2), (".035", 4), ("-.025", -2), ("-.035", -4),
])
def test_literal_half_even_signed_currency_counts(amount, expected):
    assert Currency("USD", ".01").count(Decimal(amount)) == expected


def test_round_each_rule_and_each_partial_fill_before_aggregation():
    base, quote = Currency("X", ".1"), Currency("Q", ".01")
    leg = SpotLeg("leg", base, quote, ".1", "1", (SpotFee(quote, "quote_notional", ".25"),))
    small = SpotFill("one", leg, "buy", 1, 1)
    joined = replace(small, fill_id="joined", lots=2)
    assert fill_fees(small)[0].count == 2  # .025 -> two cents, not three.
    assert fill_fees(joined)[0].count == 5
    assert 2 + 2 != 5
    two_rules = replace(leg, fees=(*leg.fees, *leg.fees))
    assert [row.count for row in fill_fees(replace(small, leg=two_rules))] == [2, 2]
    assert counts(fill_flows(replace(small, leg=two_rules))) == {"Q": -14, "X": 1}


def test_asymmetric_quantity_price_and_currency_quanta_no_context_rounding():
    base, quote, third = Currency("B", ".001"), Currency("Q", ".05"), Currency("T", ".0001")
    leg = SpotLeg("asymmetric", base, quote, ".006", ".25", (
        SpotFee(base, "base_quantity", ".25"),
        SpotFee(quote, "quote_notional", ".1"),
        SpotFee(third, "native_per_lot", ".00015"),
    ))
    fill = SpotFill("f", leg, "buy", 5, 50)  # .030 B at 12.5 Q/B, gross .375 Q.
    with localcontext() as context:
        context.prec = 2
        assert counts(fill_flows(fill)) == {"B": 22, "Q": -9, "T": -8}
        assert [row.count for row in fill_fees(fill)] == [8, 1, 8]
    assert CurrencyCount(base, 30).amount == Fraction(3, 100)
    with pytest.raises(ValueError, match="unfunded debit in T"):
        require_funded(fill, (CurrencyCount(quote, 9),))
    require_funded(fill, (CurrencyCount(quote, 9), CurrencyCount(third, 8)))


def test_input_output_and_third_fee_units_on_sell_are_not_quote_by_default():
    base, quote, third = Currency("B", ".001"), Currency("Q", ".01"), Currency("T", ".1")
    leg = SpotLeg("sell", base, quote, ".1", "2", (
        SpotFee(base, "base_quantity", ".1"),
        SpotFee(quote, "quote_notional", ".01"),
        SpotFee(third, "native_per_lot", ".15"),
    ))
    fill = SpotFill("s", leg, "sell", 2, 5)
    assert counts(fill_flows(fill)) == {"B": -220, "Q": 198, "T": -3}
    with pytest.raises(ValueError, match="unfunded debit in B"):
        require_funded(fill, (CurrencyCount(base, 200), CurrencyCount(third, 3)))
    require_funded(fill, (CurrencyCount(base, 220), CurrencyCount(third, 3)))


def test_explicit_third_currency_quote_tariff_is_not_implicit_fx():
    base, quote, third = Currency("B", "1"), Currency("Q", ".01"), Currency("T", ".001")
    leg = SpotLeg("l", base, quote, 1, 1, (SpotFee(third, "quote_notional", ".002"),))
    fill = SpotFill("f", leg, "buy", 2, 3)
    assert counts(fill_flows(fill)) == {"B": 2, "Q": -600, "T": -12}


def test_minimum_fees_and_quote_inclusive_sizing_leave_dust():
    base, quote = Currency("B", ".1"), Currency("Q", ".01")
    leg = SpotLeg("buy", base, quote, ".1", "1", (SpotFee(quote, "quote_notional", ".01", 3),))
    assert fee_inclusive_buy_lots(leg, 1, CurrencyCount(quote, 102), 100) == 9
    assert fee_inclusive_buy_lots(leg, 1, CurrencyCount(quote, 103), 100) == 10
    assert fee_inclusive_buy_lots(leg, 1, CurrencyCount(quote, 10_000), 2) == 2
    assert fee_inclusive_buy_lots(leg, 1, CurrencyCount(quote, 0), 100) == 0
    assert fee_inclusive_buy_lots(leg, 1, CurrencyCount(quote, 12), 100) == 0
    assert fee_inclusive_buy_lots(leg, 1, CurrencyCount(quote, 13), 100) == 1
    actual = SpotFill("actual", leg, "buy", 9, 1)
    assert counts(fill_flows(actual)) == {"B": 9, "Q": -93}
    assert 102 - 93 == 9
    with pytest.raises(ValueError, match="unfunded debit"):
        require_funded(replace(actual, lots=10), (CurrencyCount(quote, 102),))


def test_quote_cost_sizing_monotone_across_rounding_ties_and_large_cap():
    base, quote = Currency("B", ".1"), Currency("Q", ".01")
    leg = SpotLeg("buy", base, quote, ".1", ".25", (SpotFee(quote, "quote_notional", ".1"),))
    assert [fee_inclusive_buy_lots(leg, 1, CurrencyCount(quote, value), 10**18)
            for value in (0, 1, 2, 3, 4, 5, 6)] == [0, 0, 1, 1, 1, 2, 2]
    assert fee_inclusive_buy_lots(leg, 1, CurrencyCount(quote, 6), 0) == 0


def resource():
    base, quote = Currency("B", "1"), Currency("Q", "1")
    source = SpotLeg("source", base, quote, 1, 1)
    fill = SpotFill("source-fill", source, "sell", 11, 1)
    return base, quote, resource_from_fills("source", quote, (fill,))


def test_fraction_floor_cap_and_partial_actual_debit_are_distinct():
    base, quote, original = resource()
    allotted = allocate(original, "consumer", fraction=Fraction(2, 3), maximum_count=6)
    assert (allotted.allocations[0].limit_count, allotted.unallocated_count) == (6, 5)
    buy = SpotFill("partial", SpotLeg("consumer", base, quote, 1, 1), "buy", 4, 1)
    used = consume(allotted, "consumer", buy, available=(CurrencyCount(quote, 11),))
    assert (used.allocations[0].remaining_count, used.unallocated_count, used.undebited_count) == (2, 5, 7)
    assert allocate(original, "floor", fraction=Fraction(1, 3), maximum_count=99).allocations[0].limit_count == 3
    with pytest.raises(ValueError, match="oversubscribed"):
        allocate(used, "other", fraction=Fraction(1), maximum_count=6)
    with pytest.raises(ValueError, match="duplicate"):
        allocate(used, "consumer", maximum_count=1)
    with pytest.raises(ValueError, match="already consumed"):
        consume(used, "consumer", buy, available=(CurrencyCount(quote, 11),))


def test_exhausted_and_zero_allocation_cannot_drain_or_refill():
    base, quote, original = resource()
    buy = SpotFill("once", SpotLeg("consumer", base, quote, 1, 1), "buy", 6, 1)
    allocated = allocate(original, "consumer", maximum_count=6)
    spent = consume(allocated, "consumer", buy, available=(CurrencyCount(quote, 6),))
    assert spent.allocations[0].remaining_count == 0
    with pytest.raises(ValueError, match="overspent"):
        consume(spent, "consumer", replace(buy, fill_id="new", lots=1), available=(CurrencyCount(quote, 5),))
    zero = allocate(original, "consumer", maximum_count=0)
    floored_zero = allocate(original, "consumer", fraction=Fraction(1, 100), maximum_count=11)
    assert floored_zero.allocations[0].limit_count == 0
    with pytest.raises(ValueError, match="overspent"):
        consume(zero, "consumer", buy, available=(CurrencyCount(quote, 11),))


def test_resource_budget_consumes_input_fee_not_just_principal():
    base, quote, original = resource()
    leg = SpotLeg("consumer", base, quote, 1, 1, (SpotFee(quote, "quote_notional", ".1"),))
    fill = SpotFill("f", leg, "buy", 10, 1)
    allocated = allocate(original, "consumer", maximum_count=10)
    with pytest.raises(ValueError, match="overspent"):
        consume(allocated, "consumer", fill, available=(CurrencyCount(quote, 11),))
    funded = allocate(original, "consumer", maximum_count=11)
    assert consume(funded, "consumer", fill, available=(CurrencyCount(quote, 11),)).undebited_count == 0


def test_resource_rejects_duplicate_source_or_nonpositive_net_output():
    a, b, _, ab, _, _ = triangle()
    fill = SpotFill("same", ab, "sell", 100, 2)
    with pytest.raises(ValueError, match="unique"):
        resource_from_fills("ab", b, (fill, fill))
    with pytest.raises(ValueError, match="positive actual"):
        resource_from_fills("ab", a, (fill,))
    with pytest.raises(ValueError, match="ancestor"):
        resource_from_fills("wrong", b, (fill,))
    heavy = replace(ab, fees=(SpotFee(b, "quote_notional", 1),))
    with pytest.raises(ValueError, match="positive actual"):
        resource_from_fills("ab", b, (replace(fill, leg=heavy),))


def test_partial_predecessor_is_not_requested_full_resource():
    a, b, _, ab, bc, _ = triangle()
    partial = SpotFill("partial", ab, "sell", 100, 2)
    output = resource_from_fills("ab", b, (partial,))
    assert output.output_count == 198
    allotted = allocate(output, "bc", maximum_count=10_000_000)
    assert allotted.allocations[0].limit_count == 198
    oversize = SpotFill("oversize", bc, "sell", 199, 3)
    with pytest.raises(ValueError, match="unfunded"):
        consume(allotted, "bc", oversize, available=(CurrencyCount(b, 198),))
    with pytest.raises(ValueError, match="unfunded"):
        require_funded(partial, (CurrencyCount(a, 99),))


def test_multiple_actual_predecessor_fills_round_before_net_output_sum():
    base, quote = Currency("B", ".1"), Currency("Q", ".01")
    leg = SpotLeg("source", base, quote, ".1", 1, (SpotFee(quote, "quote_notional", ".25"),))
    first, second = SpotFill("p1", leg, "sell", 1, 1), SpotFill("p2", leg, "sell", 1, 1)
    assert resource_from_fills("source", quote, (first, second)).output_count == 16
    joined = replace(first, fill_id="joined", lots=2)
    assert resource_from_fills("source", quote, (joined,)).output_count == 15


def test_output_fee_above_received_output_requires_existing_currency_not_credit():
    base, quote = Currency("B", "1"), Currency("Q", "1")
    leg = SpotLeg("l", base, quote, 1, 1, (SpotFee(base, "base_quantity", 0, 3),))
    fill = SpotFill("f", leg, "buy", 1, 1)
    assert counts(fill_flows(fill)) == {"B": -2, "Q": -1}
    with pytest.raises(ValueError, match="unfunded debit in B"):
        require_funded(fill, (CurrencyCount(quote, 1),))
    require_funded(fill, (CurrencyCount(quote, 1), CurrencyCount(base, 2)))


def test_zero_fee_rate_is_explicit_and_minimum_is_still_a_per_fill_fee():
    base, quote = Currency("B", "1"), Currency("Q", ".01")
    leg = SpotLeg("l", base, quote, 1, 1, (SpotFee(quote, "quote_notional", Decimal("0"), 2),))
    assert fill_fees(SpotFill("f", leg, "buy", 1, 1))[0].count == 2
    assert fill_fees(SpotFill("g", replace(leg, fees=(replace(leg.fees[0], minimum_count=0),)),
                              "buy", 1, 1))[0].count == 0


@pytest.mark.parametrize("value", [True, False, 0.1, float("nan"), float("inf"), None, object()])
def test_approximate_or_wrong_numeric_types_are_rejected(value):
    with pytest.raises(TypeError):
        Currency("Q", value)


@pytest.mark.parametrize("value", [0, -1, "0", "-0.1", "NaN", "Infinity", Decimal("NaN"), Decimal("-Infinity")])
def test_invalid_quanta_never_become_zero_or_abs_values(value):
    with pytest.raises(ValueError):
        Currency("Q", value)


@pytest.mark.parametrize("field,value", [("lots", 0), ("lots", -1), ("price_ticks", 0),
    ("price_ticks", -1), ("lots", True), ("price_ticks", Decimal("2")), ("side", 1)])
def test_invalid_fill_units(field, value):
    _, _, _, ab, _, _ = triangle()
    valid = SpotFill("f", ab, "sell", 1, 2)
    with pytest.raises((TypeError, ValueError)):
        replace(valid, **{field: value})


def test_invalid_fees_currencies_and_quantum_conflicts_fail_explicitly():
    base, quote = Currency("B", ".01"), Currency("Q", ".01")
    with pytest.raises(TypeError, match="fee Currency"):
        SpotFee(None, "quote_notional", ".01")
    for rate in ("NaN", "Infinity", "-.01"):
        with pytest.raises(ValueError):
            SpotFee(quote, "quote_notional", rate)
    with pytest.raises(ValueError, match="basis"):
        SpotFee(quote, "guess_fx", ".01")
    with pytest.raises(ValueError, match="minimum"):
        SpotFee(quote, "quote_notional", ".01", -1)
    with pytest.raises(ValueError, match="representable"):
        SpotLeg("bad", base, quote, ".001", 1)
    with pytest.raises(ValueError, match="conflicting"):
        SpotLeg("bad", base, quote, ".01", 1, (SpotFee(Currency("Q", ".1"), "quote_notional", ".01"),))
    with pytest.raises(ValueError, match="differ"):
        SpotLeg("bad", base, base, ".01", 1)


def test_reject_zero_quantized_notional_and_wrong_availability():
    base, quote = Currency("B", ".001"), Currency("Q", "1")
    leg = SpotLeg("l", base, quote, ".001", ".01")
    with pytest.raises(ValueError, match="rounds to zero"):
        fill_flows(SpotFill("f", leg, "buy", 1, 1))
    assert fee_inclusive_buy_lots(leg, 1, CurrencyCount(quote, 0), 1) == 0
    fill = SpotFill("f", leg, "buy", 100_000, 1)
    for available in ((CurrencyCount(quote, -1),), (CurrencyCount(quote, 1), CurrencyCount(quote, 1)),
                      (CurrencyCount(Currency("Q", ".1"), 10),)):
        with pytest.raises(ValueError):
            require_funded(fill, available)


def test_immutable_nested_records_do_not_alias_mutable_inputs():
    base, quote, original = resource()
    fees = [SpotFee(quote, "native_per_lot", ".1")]
    leg = SpotLeg("l", base, quote, 1, 1, fees)
    fees.clear()
    assert len(leg.fees) == 1
    debit_rows = [["fill", 2]]
    row = ResourceAllocation("c", 3, debit_rows)
    debit_rows[0][1] = 99
    assert row.debits == (("fill", 2),)
    for record, name, value in ((base, "quantum", 2), (leg, "fees", ()),
                                (original, "output_count", 99), (row, "limit_count", 99)):
        with pytest.raises(FrozenInstanceError):
            setattr(record, name, value)


@pytest.mark.parametrize("fraction", [0, -1, Fraction(3, 2), "NaN", True, .5])
def test_invalid_resource_share_is_not_clipped(fraction):
    _, _, original = resource()
    with pytest.raises((TypeError, ValueError)):
        allocate(original, "c", fraction=fraction, maximum_count=10)


def test_unknown_wrong_currency_or_reused_ancestor_consumer_rejected():
    base, quote, original = resource()
    fill = SpotFill("source-fill", SpotLeg("consumer", base, quote, 1, 1), "buy", 1, 1)
    with pytest.raises(ValueError, match="unknown"):
        consume(original, "consumer", fill, available=(CurrencyCount(quote, 11),))
    allocated = allocate(original, "consumer", maximum_count=11)
    with pytest.raises(ValueError, match="ancestor fill"):
        consume(allocated, "consumer", fill, available=(CurrencyCount(quote, 11),))
    with pytest.raises(ValueError, match="belong"):
        consume(allocated, "wrong", fill, available=(CurrencyCount(quote, 11),))
    with pytest.raises(ValueError, match="self-consuming"):
        allocate(original, "source", maximum_count=1)
    with pytest.raises(ValueError, match="no debit"):
        consume(allocated, "consumer", replace(fill, fill_id="sell", side="sell"),
                available=(CurrencyCount(base, 1),))


def test_invalid_sizing_budget_caps_and_resource_types_are_not_coerced():
    base, quote, original = resource()
    leg = SpotLeg("l", base, quote, 1, 1)
    for budget, cap in ((CurrencyCount(base, 11), 11), (CurrencyCount(quote, -1), 11),
                        (CurrencyCount(quote, 11), -1), (CurrencyCount(quote, 11), True)):
        with pytest.raises((TypeError, ValueError)):
            fee_inclusive_buy_lots(leg, 1, budget, cap)
    for maximum in (-1, True, Decimal("1")):
        with pytest.raises((TypeError, ValueError)):
            allocate(original, "c", maximum_count=maximum)
    with pytest.raises(TypeError, match="Currency"):
        resource_from_fills("source", None, ())
    with pytest.raises(TypeError, match="SpotResource"):
        allocate(None, "c", maximum_count=1)
    with pytest.raises(TypeError, match="integer"):
        CurrencyCount(quote, True)
    with pytest.raises(TypeError, match="exact"):
        quote.count(1, exact="yes")


def test_resource_unit_conflict_and_cross_consumer_double_debit_rejected():
    base, quote, original = resource()
    source = SpotFill("source-fill", SpotLeg("source", base, quote, 1, 1), "sell", 11, 1)
    with pytest.raises(ValueError, match="conflicting resource"):
        resource_from_fills("source", Currency("Q", ".5"), (source,))
    with pytest.raises(ValueError, match="already consumed"):
        SpotResource("source", quote, 11, ("source-fill",), (
            ResourceAllocation("one", 5, (("repeated", 1),)),
            ResourceAllocation("two", 5, (("repeated", 1),)),
        ))
