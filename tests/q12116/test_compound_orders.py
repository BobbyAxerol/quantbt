"""Independent compound expectations, not a new execution or policy engine."""
from dataclasses import replace
from fractions import Fraction
import importlib
from pathlib import Path

import numpy as np
import pytest

from quantbt.core.financial_replay import FinancialInstrument
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.package_execution import PackageExecutionBundle, PackagePlan, PackageResource, PackageTrade

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def fixtures(monkeypatch):
    for folder in ("liquidity_q12109", "packages_q12111", "orders_q12108"):
        monkeypatch.syspath_prepend(str(ROOT / "tests" / folder))
    return tuple(importlib.import_module(name) for name in
                 ("test_public_depth", "test_public_packages", "test_public_hedge", "test_public_financial_orders"))


def test_partial_ioc_keeps_fees_original_task_and_terminal_remainder(fixtures):
    depth, package, _, _ = fixtures
    value = depth.request([depth.book_event(1, 1, levels=((-1, 100, 3),))], [])
    order = depth.place(10, 2, lots=10, tif="ioc").command
    plan = PackagePlan(package_id=1, profile_revision=1, account=0, starts_at=2,
        deadline_at=90, policy="sequential", nodes=(PackageTrade(node_id=1, command=order),))
    fee = OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=1)
    bundle = replace(value.order_bundle,
        instruments=(replace(value.order_bundle.instruments[0], taker_fees=(fee,)),),
        package_bundle=PackageExecutionBundle(plans=(plan,)))
    result = depth.run(replace(value, order_bundle=bundle))
    output = result.native.order_execution
    quantities = output.order_quantities.reshape(-1, 8)[0]
    assert tuple(quantities[:3]) == (10, 10, 3)
    assert int(quantities[6]) == 7 and int(quantities[4]) == 0
    assert Fraction(int(quantities[2]), int(quantities[0])) == Fraction(3, 10)
    assert "IMMEDIATE_REMAINDER_CANCELED" in output.report_reasons
    assert output.report_fee_counts.tolist() == [1]
    assert not np.any(output.reserve_counts)
    assert package.balances(result)[(0, 0)][0] == 19699
    assert package.balances(result)[(0, 1)][0] == 3
    assert result.nav == 19999
    assert not package.rows(output.packages, "package_flags")[0]["quantity_complete"]


def test_crossing_own_order_cancels_taker_without_income_or_liquidity_debit(fixtures):
    depth, package, _, _ = fixtures
    value = depth.request([
        depth.book_event(1, 1, levels=((1, 99, 5), (-1, 101, 5))),
        depth.book_event(2, 3, levels=((1, 99, 5), (-1, 100, 5)), previous=1)], [
        depth.place(10, 2, lots=1, side=-1, price=100, post_only=True),
        depth.place(11, 4, lots=1, price=100, tif="ioc")])
    value = replace(value, opening_balances=(*value.opening_balances, (0, 1, (1, 0, 0, 0, 0, 0, 0))))
    result = depth.run(value)
    assert depth.fills(result) == []
    output = result.native.order_execution
    assert "STP_CANCEL_TAKER" in output.report_reasons
    assert output.liquidity.counters[3] == 0
    assert output.report_fee_counts.tolist() == []
    assert package.balances(result)[(0, 0)][0] == 20000
    assert result.nav == 20100


def test_observed_l1_cannot_acquire_level_five_by_setting_a_depth_cap(fixtures):
    depth, *_ = fixtures
    with pytest.raises(ValueError, match="observed L1.*one|observed L1.*exactly"):
        depth.run(depth.request([depth.book_event(1, 1, levels=((-1, 100, 3),))],
            [depth.place(10, 2, tif="ioc")], maximum_levels=5, fidelity="observed_l1"))


def test_quote_depth_buy_funds_next_leg_only_with_actual_net_base(fixtures):
    depth, package, _, _ = fixtures
    fee = OrderExecutionFee(currency=1, basis="base_quantity", rate="0.5", minimum_count=0)
    instruments = (package.instrument(0, 1, 0, fees=(fee,)), package.instrument(1, 1, 0))
    nodes = (
        PackageTrade(node_id=1, command=package.command(0, 0, 1, 1_000_000,
            unit="quote_notional", price=11, tif="ioc")),
        PackageTrade(node_id=2, command=package.command(1, 1, -1, 100_000, price=10),
            after=(1,), resource=PackageResource(from_node=1, account=0, currency=1, maximum_count=100_000)))
    plan = PackagePlan(package_id=1, profile_revision=1, account=0, starts_at=2,
        deadline_at=90, policy="sequential", locus="native", nodes=nodes)
    value = package.request((plan,), instruments, ())
    first = depth.book_event(1, 1, levels=((-1, 10, 10000), (-1, 11, 20000)))
    liquidity = replace(depth.request([first], []).order_bundle.liquidity_bundle, events=(first,
        replace(depth.book_event(2, 1, levels=((1, 10, 100000),)), symbol=1)))
    result = package.run(replace(value, order_bundle=replace(value.order_bundle, liquidity_bundle=liquidity)))
    output = result.native.order_execution
    fill_mask = output.report_codes.reshape(-1, 2)[:, 0] == 3
    assert output.report_fill_delta_lots[fill_mask].tolist() == [10000, 20000, 15000]
    assert output.report_fee_counts.tolist() == [5000, 10000]
    assert package.balances(result)[(0, 1)][0] == 0
    assert package.balances(result)[(0, 0)][0] == 830000
    assert result.nav == 83


def test_partial_primary_base_fee_is_hedged_on_net_not_requested_quantity(fixtures):
    depth, package, hedge, _ = fixtures
    value = hedge.hedge_request(locus="native")
    bundle = value.order_bundle
    fee = OrderExecutionFee(currency=1, basis="base_quantity", rate="0.5", minimum_count=0)
    first = depth.book_event(1, 1, levels=((-1, 10, 10000), (-1, 11, 20000)))
    liquidity = replace(depth.request([first], []).order_bundle.liquidity_bundle, events=(first,
        replace(depth.book_event(2, 1, levels=((1, 10, 1000),)), symbol=1)))
    plan = bundle.package_bundle.plans[0]
    primary = replace(plan.nodes[0], command=replace(plan.nodes[0].command,
        demand_unit="quote_notional", demand_count=1_000_000, tif="ioc", price_ticks=11))
    plan = replace(plan, nodes=(primary, plan.nodes[1]),
        hedge=replace(plan.hedge, exposure_per_lot=0.5, maximum_lots=100))
    instruments = (replace(bundle.instruments[0], taker_fees=(fee,)),
        replace(bundle.instruments[1], quantity_quantum="0.5"))
    value = replace(value, instruments=(FinancialInstrument(0, "0.5"),),
        order_bundle=replace(bundle, instruments=instruments, scheduled_commands=(), opportunities=(),
            liquidity_bundle=liquidity, package_bundle=PackageExecutionBundle(plans=(plan,))))
    result = package.run(value)
    output = result.native.order_execution
    fill_mask = output.report_codes.reshape(-1, 2)[:, 0] == 3
    assert output.report_fill_delta_lots[fill_mask].tolist() == [10000, 20000, 3]
    assert output.report_fee_counts.tolist() == [5000, 10000]
    assert package.balances(result)[(0, 1)][0] == 15000
    assert result.native.position_lots.tolist() == [-3]
    assert package.rows(output.packages, "package_risk")[0]["actual_residual"] == pytest.approx(0, abs=1e-12)


def test_hedge_shortage_abandons_at_deadline_without_rolling_back_primary(fixtures):
    _, package, hedge, _ = fixtures
    value = hedge.hedge_request()
    value = replace(value, order_bundle=replace(value.order_bundle,
        opportunities=value.order_bundle.opportunities[:1]))
    result = package.run(value)
    output = result.native.order_execution
    assert output.original_fill_count == 1
    assert package.balances(result)[(0, 1)][0] == 30000
    assert not np.any(result.native.position_lots)
    risk = package.rows(output.packages, "package_risk")[0]
    assert risk["actual_residual"] == 3
    assert risk["absolute_residual_seconds"] == pytest.approx(270e-9, abs=1e-15)
    assert not package.rows(output.packages, "package_flags")[0]["quantity_complete"]


def test_exact_opportunity_retry_in_cumulative_late_cancel_does_not_double_hedge_or_fee(fixtures):
    _, _, _, original = fixtures
    value = original.fixture_request()
    bundle = value.order_bundle
    fee = OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=1)
    # Pending-risk completion needs an unambiguous fee role; explicitly use the
    # same modeled maker/taker fee rather than overriding its fail-closed guard.
    bundle = replace(bundle, instruments=tuple(replace(i, maker_fees=(fee,), taker_fees=(fee,)) for i in bundle.instruments),
        profile=replace(bundle.profile, report_mode="cumulative"))
    value = replace(value, order_bundle=bundle)
    retried = replace(bundle.opportunities[2], event_id=99, source_id=199, microstep=1)
    mutation = replace(value, order_bundle=replace(bundle, opportunities=(*bundle.opportunities, retried)))
    a, b = original.ActualFeedbackHedge(), original.ActualFeedbackHedge()
    baseline = original.endpoint().simulate(financial_request=value, strategy=a)
    actual = original.endpoint().simulate(financial_request=mutation, strategy=b)
    assert a.actions == b.actions and a.decisions == b.decisions
    assert actual.native.order_execution.original_fill_count == 4, actual.native.order_execution.report_reasons
    assert baseline.nav == actual.nav == pytest.approx(19999.96, abs=1e-8, rel=0)
    for name in ("report_times", "report_fill_delta_lots", "report_fee_counts", "report_ids"):
        np.testing.assert_array_equal(getattr(baseline.native.order_execution, name),
            getattr(actual.native.order_execution, name))


def test_same_supplied_prefix_policy_has_identical_facade_and_generic_execution():
    from tests.families_q12112.funding_calendar import PrefixRatioPolicy, stat_pair
    from tests.families_q12112.support import run, balances
    a, b = PrefixRatioPolicy(), PrefixRatioPolicy()
    value = stat_pair()
    facade = run(value, family="stat_arb_pair", strategy=a)
    generic = run(value, strategy=b)
    assert a.selected == b.selected == (4, 7, 8, -2)
    assert a.commands == b.commands and a.decisions == b.decisions
    assert balances(facade) == balances(generic)
    assert facade.nav == generic.nav == 997
    assert facade.native.position_lots.tolist() == generic.native.position_lots.tolist() == [3, -6]
    for name in ("report_ids", "report_times", "report_codes", "report_fill_delta_lots", "report_fee_counts"):
        np.testing.assert_array_equal(getattr(facade.native.order_execution, name),
            getattr(generic.native.order_execution, name))
