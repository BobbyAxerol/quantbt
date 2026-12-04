"""An inactive but reconciled wallet must never qualify the traded pilot."""
from types import SimpleNamespace as NS
from fractions import Fraction

import pytest

from tools.q121_runtime.spot164_acceptance import report_text, require_behavior


@pytest.mark.parametrize("family,scenario,count", [("index_basket", "base", 6), ("index_basket", "adverse", 4),
    ("triangular", "base", 21), ("triangular", "adverse", 14)])
def test_accounting_pass_with_zero_fill_cannot_certify_positive_branch(family, scenario, count):
    row = dict(original_fills=0, terminal_currency_counts={"USDT": 2000000000000}, resource_checks=[])
    with pytest.raises(ValueError, match="branches not exercised"):
        require_behavior(row, family, scenario)
    row.update(original_fills=count, terminal_currency_counts={"USDT": 1, "ETH": 1})
    require_behavior(row, family, scenario)


def test_adverse_zero_inventory_and_unexercised_resource_fail_separately():
    row = dict(original_fills=14, terminal_currency_counts={"USDT": 1}, resource_checks=[])
    with pytest.raises(ValueError, match="prescribed inventory"):
        require_behavior(row, "triangular", "adverse")
    row.update(original_fills=21, resource_checks=[dict(currency="BTC", actual_predecessor_net_count=0,
        actual_consumer_debit_count=0)])
    with pytest.raises(ValueError, match="resource branch"):
        require_behavior(row, "triangular", "base")


def test_report_reason_text_is_kept_exact_and_missing_is_not_invented():
    values = [None, "QUANTITY_MINIMUM"]
    output = report_text(NS(reports_available=True, report_count=2, report_reasons=values))
    values[1] = "changed"
    assert output["report_reasons"] == [None, "QUANTITY_MINIMUM"]
    for value in (None, [], [None]):
        with pytest.raises(ValueError):
            report_text(NS(reports_available=True, report_count=2, report_reasons=value))


def test_report_reason_numeric_codes_are_not_replaced_with_guessed_strings():
    with pytest.raises(TypeError):
        report_text(NS(reports_available=True, report_count=1, report_reasons=[123]))


@pytest.mark.parametrize("quantity,tick,budget,minimum_cost", [(".0001", ".01", 800, 1000000),
    (".000001", ".01", 600, 10000), (".001", ".0001", 600, 100000)])
def test_retained_broad_band_is_a_literal_untradable_negative_control(quantity, tick, budget, minimum_cost):
    # Admission reserves at the upper bound, not the eventual observed open.
    # Keep the failed original request intact; this is not a new trading band.
    cost = Fraction(quantity)*Fraction(tick)*10**12
    assert cost == minimum_cost
    assert Fraction(budget)//cost == 0
