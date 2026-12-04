"""Independent exact-count arithmetic and no-op projection, never an engine."""
from dataclasses import replace
from fractions import Fraction
from itertools import product

import pytest

from tools.q121_runtime.stage3164_dust_reference import (
    QuoteBuy, compressed_mask, half_even, literal_control, require_capacity,
)


@pytest.mark.parametrize("value,expected", [
    ("0", 0), ("0.5", 0), ("1.5", 2), ("2.5", 2), ("3.5", 4),
    ("0.500000001", 1), ("1.499999999", 1), ("-0.5", 0),
    ("-1.5", -2), ("-2.5", -2), ("12.99999999", 13),
])
def test_exact_half_even_ties_without_float_rounding(value, expected):
    assert half_even(Fraction(value)) == expected


def test_original_literal_counts_and_repricing_counterexample():
    control = literal_control()
    assert control["actual_fill"] == dict(notional_count=199_907_145_300,
        fee_count=79_962_858, consumed_count=199_987_108_158)
    assert control["remaining_count"] == 12_891_842
    assert control["affordable_lots_at_original_budget"] == 5251
    assert control["reserve_one_lot"] == dict(notional_count=47_853_400,
        fee_count=19_141, consumed_count=47_872_541)
    assert control["reserve_completion_lots"] == control["actual_price_completion_lots"] == 0
    assert control["repricing_completion_lots"] == 1
    assert control["next_lot_cost_at_repricing"] == 20_008_000


@pytest.mark.parametrize("mode", ["fee_inclusive", "trade_notional"])
def test_exact_one_count_affordability_threshold(mode):
    terms = QuoteBuy(mode=mode)
    threshold = terms.amounts(1, 478534)["consumed_count"]
    assert terms.affordable(threshold - 1, 478534) == 0
    assert terms.affordable(threshold, 478534) == 1
    assert terms.affordable(threshold + 1, 478534) == 1


@pytest.mark.parametrize("mode,step,rate", tuple(product(
    ["fee_inclusive", "trade_notional"], [1, 2, 3], ["0", "0.0004", "0.01"])))
def test_reference_search_matches_small_exhaustive_oracle(mode, step, rate):
    terms = QuoteBuy(mode=mode, lattice_step=step, maximum_lots=60, fee_rate=rate)
    for price in (1, 100000, 478534):
        for target in (0, 1, 7, 20, 60):
            target = target // step * step
            threshold = terms.amounts(target, price)["consumed_count"]
            for budget in (max(0, threshold - 1), threshold, threshold + 1):
                expected = max(n for n in range(0, 61, step)
                               if terms.amounts(n, price)["consumed_count"] <= budget)
                assert terms.affordable(budget, price) == expected


def test_trade_notional_budget_does_not_hide_actual_quote_fee():
    fee_inclusive = QuoteBuy()
    notional = replace(fee_inclusive, mode="trade_notional")
    budget = notional.amounts(1, 478534)["notional_count"]
    assert fee_inclusive.affordable(budget, 478534) == 0
    assert notional.affordable(budget, 478534) == 1
    assert notional.amounts(1, 478534)["fee_count"] == 19_141


@pytest.mark.parametrize("field,value", [
    ("quantity_quantum", "0"), ("quote_quantum", "-1"),
    ("price_quantum", 0.01), ("fee_rate", "-0.01"),
    ("mode", "unknown"), ("lattice_step", 0), ("lattice_step", True),
    ("maximum_lots", 0), ("maximum_lots", 2**63),
])
def test_unsupported_terms_are_not_silently_called_zero_completion(field, value):
    with pytest.raises(ValueError):
        replace(QuoteBuy(), **{field: value})


@pytest.mark.parametrize("budget,price", [(-1, 1), (True, 1), (1, 0), (1, True), (2**63, 1)])
def test_invalid_inputs_are_not_dust(budget, price):
    with pytest.raises(ValueError):
        QuoteBuy().affordable(budget, price)


def test_coarser_lattice_is_not_rounded_up_or_paid_with_fabricated_cash():
    terms = QuoteBuy(lattice_step=3)
    threshold = terms.amounts(3, 478534)["consumed_count"]
    assert terms.affordable(threshold - 1, 478534) == 0
    assert terms.affordable(threshold, 478534) == 3
    with pytest.raises(ValueError, match="lattice"):
        terms.amounts(1, 478534)
    subquantum = replace(terms, quantity_quantum="0.000000000000001")
    with pytest.raises(ValueError, match="subquantum"):
        subquantum.affordable(1, 1)


def test_zero_completion_is_not_a_global_untradable_or_cancel_decision():
    terms = QuoteBuy()
    budget = literal_control()["remaining_count"]
    current = terms.affordable(budget, 478534)
    suffixes = [(380703, 100000), (200000, 50000), (478534, 478534)]
    for future in suffixes:
        assert terms.affordable(budget, 478534) == current == 0
        assert terms.affordable(budget, future[0]) >= 0
    assert terms.affordable(budget, 100000) == 1


def test_noop_projection_preserves_every_fixed_state_and_risk_decision():
    # Literal three-currency state, independent of any account implementation.
    # Two zero completions and two genuine pending effects precede a candidate.
    effects = [(0, 0, 0), (-400, 3, 0), (0, 0, 0), (-700, 0, 2)]
    active = (1, 3)
    candidate = (-300, 1, 0)

    def state(cash, chosen):
        base = (cash, 5, -2)
        return tuple(base[i] + sum(effects[j][i] for j in range(4) if chosen & (1 << j))
                     for i in range(3))

    def compressed_state(cash, chosen):
        base = (cash, 5, -2)
        return tuple(base[i] + sum(effects[j][i] for n, j in enumerate(active) if chosen & (1 << n))
                     for i in range(3))

    def risk(s):
        # This deliberately nonlinear fixture is not QuantBT's margin formula.
        im = max(0, 100 * abs(s[1] - s[2]) - s[0])
        mm = max(0, 20 * (abs(s[1]) + abs(s[2])) - s[0])
        shortfall = max(0, -s[0])
        return im, mm, shortfall

    decisions = set()
    for cash, mask in product((200, 1500, 10000), range(16)):
        reduced = compressed_mask(mask, active)
        before = state(cash, mask)
        after = tuple(a + b for a, b in zip(before, candidate, strict=True))
        equivalent_before = compressed_state(cash, reduced)
        equivalent_after = tuple(a + b for a, b in zip(equivalent_before, candidate, strict=True))
        assert before == equivalent_before and after == equivalent_after
        assert risk(before) == risk(equivalent_before) and risk(after) == risk(equivalent_after)
        decision = risk(after)[1] <= risk(before)[1] and risk(after)[2] <= risk(before)[2] and risk(after)[0] == 0
        decisions.add(decision)
    assert decisions == {True, False}, "proof fixture must include rejected risk transitions"
    assert {compressed_mask(mask, active) for mask in range(16)} == {0, 1, 2, 3}


def test_zero_effect_pending_orders_still_consume_capacity_slots():
    for pending in range(8):
        require_capacity(pending)
    with pytest.raises(ValueError, match="including zero"):
        require_capacity(8)


@pytest.mark.parametrize("mask,bits", [(256, ()), (1, (1, 1)), (1, (2, 1)),
    (1, (-1,)), (1, (8,)), (1, (True,)), (1, {1, 2})])
def test_invalid_projection_cannot_alias_a_real_completion(mask, bits):
    with pytest.raises(ValueError):
        compressed_mask(mask, bits)
