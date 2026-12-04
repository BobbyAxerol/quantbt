"""Pure literal-grid, economic-unit and request preflight checks."""
from decimal import Decimal
from fractions import Fraction

import pytest

from tests.q12116 import public_clause_fixtures as fixtures


@pytest.fixture(autouse=True)
def no_public_financial_execution_in_preflight(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('source preflight cannot execute a financial account')
    monkeypatch.setattr(fixtures.algorithms, 'run', forbidden)


def test_common_lattice_and_sequential_floor_are_not_interchangeable():
    value = fixtures.grid_facts()
    assert value['common'] == value['feasible'] == Decimal('0.30')
    assert value['residual'] == Decimal('0.20')
    assert value['lots'] == (5, 3)
    assert value['sequential'] == Decimal('0.40')
    with pytest.raises(ValueError):
        fixtures.lot_counts(value['sequential'])


def test_neutral_exposure_grid_accounts_for_unequal_multipliers():
    value = fixtures.grid_facts()
    assert value['neutral_step'] == Decimal('0.60')
    assert value['neutral_at_cap'] == 0
    assert value['neutral_lots'] == (10, 3)
    assert Fraction(10) * Fraction('0.06') == Fraction(3) * Fraction('0.10') * 2


@pytest.mark.parametrize('case,gross,fees,cash', [
    ('C01Q', -6, '1.98', '992.02'), ('C01E', 0, '2.64', '997.36')])
def test_literal_economics_include_multiplier_and_each_fill_fee(case, gross, fees, cash):
    value = fixtures.request(case)
    nodes = value.order_bundle.package_bundle.plans[0].nodes
    first, second = (Fraction(n.command.demand_count) * Fraction(i.quantity_quantum)
        * Fraction(i.multiplier) for n, i in zip(nodes[:2], value.instruments, strict=True))
    assert (first - second) * 20 == gross
    assert (first + second) * 220 / 100 == Fraction(fees)
    assert Fraction(1000) + gross - Fraction(fees) == Fraction(cash)
    assert all(n.command.reduce_only for n in nodes[2:])
    assert [(o.economic_at, o.received_at) for o in value.order_bundle.opportunities] == [(5, 5), (6, 6), (20, 20), (21, 21)]


def test_twap_horizon_and_limit_policy_are_fixed():
    value = fixtures.request('C02')
    spec, = value.order_bundle.algorithm_bundle.tasks
    assert spec.policy.twap and spec.policy.child_count == 2 and spec.policy.cadence_ns == 10
    assert (spec.starts_at, spec.submit_at, spec.deadline_at) == (2, 2, 17)
    assert spec.template.style == 'limit' and spec.template.price_ticks == 100
    assert [(o.economic_at, o.lots) for o in value.order_bundle.opportunities] == [(3, 1), (30, 5)]


def test_future_price_mutation_changes_only_one_available_opportunity_price():
    first, second = fixtures.request('C03'), fixtures.request('C04')
    original = first.order_bundle.opportunities[0]
    mutation = second.order_bundle.opportunities[0]
    assert (original.economic_at, original.available_at, original.received_at) == (10, 10, 10)
    assert (original.price_ticks, mutation.price_ticks) == (100, 101)
    assert first.order_bundle.profile.feedback_latency_ns == 2
    from dataclasses import replace
    assert replace(second, order_bundle=replace(second.order_bundle, opportunities=(original,))) == first


def test_unknown_case_fails_before_account_construction():
    with pytest.raises(ValueError, match='unknown fixed'):
        fixtures.request('not-registered')
