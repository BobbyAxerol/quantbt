"""Which package comes first at one start clock follows package_id, not the plans tuple.

The engine already ranks every later wake by package_id. Each expected amount is
worked out by hand: opening quote 1000000, whole lots, no fees.
"""

from dataclasses import replace
from hashlib import sha256
from itertools import permutations

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.package_execution import PackageExecutionBundle, PackagePlan, PackageTrade
from tests.accounting_q12104.test_oma_fixed_valuation import audited
from tests.packages_q12111.test_package_cash_budget import (
    apply_budgets, budget, filled_package_lots, market_request, rejections,
)
from tests.packages_q12111.test_public_packages import balances, command, instrument, opportunity, request, run
from tests.q12116.test_physical_action_durable_receipts import _advance


def reorder(value, order):
    package = value.order_bundle.package_bundle
    plans = tuple(package.plans[index] for index in order)
    return replace(value, order_bundle=replace(value.order_bundle, package_bundle=replace(package, plans=plans)))


def fok(lots, depth, *, starts=(10, 10), policy="concurrent", opening=1_000_000):
    """Independent one-leg packages; each buys its whole size at 2 or nothing."""
    plans = tuple(
        PackagePlan(package_id=i + 1, account=0, profile_revision=1, starts_at=at, deadline_at=90, policy=policy,
                    nodes=(PackageTrade(node_id=1, command=command(i, 0, 1, size, price=2, tif="fok")),))
        for i, (size, at) in enumerate(zip(lots, starts, strict=True)))
    return request(plans, (instrument(0, 1, 0),), (opportunity(0, 0, 1, 5, 2, depth),),
                   balances=((0, 0, (opening, 0, 0, 0, 0, 0, 0)),))


@pytest.mark.parametrize("order", tuple(permutations(range(3))))
def test_shared_depth_goes_to_the_lower_package_id(order):
    # Depth 5: package 1 takes 3, package 2 needs 4 and gets none, package 3 takes the last 2.
    result = run(reorder(fok((3, 4, 2), 5, starts=(10, 10, 10)), order))
    assert filled_package_lots(result) == {1: 3, 2: 0, 3: 2}
    assert balances(result)[(0, 0)][:2] == (1_000_000 - 5 * 2, 0)
    assert balances(result)[(0, 1)][0] == 5


@pytest.mark.parametrize("policy", ("concurrent", "sequential", "sim_account_atomic"))
@pytest.mark.parametrize("order", ((0, 1), (1, 0)), ids=("sorted", "reversed"))
def test_every_policy_uses_the_same_priority(policy, order):
    result = run(reorder(fok((3, 2), 4, policy=policy), order))
    assert filled_package_lots(result) == {1: 3, 2: 0}
    assert balances(result)[(0, 0)][0] == 1_000_000 - 6


@pytest.mark.parametrize("order", ((0, 1), (1, 0)), ids=("sorted", "reversed"))
def test_shared_cash_goes_to_the_lower_package_id(order):
    # 9 quote units pay for package 1 (3 lots, 6) and leave 3, not the 4 that package 2 needs.
    result = run(reorder(fok((3, 2), 100, opening=9), order))
    assert filled_package_lots(result) == {1: 3, 2: 0}
    assert balances(result)[(0, 0)][:2] == (3, 0)


@pytest.mark.parametrize("order", tuple(permutations(range(3))))
def test_internal_budget_admission_does_not_depend_on_the_tuple(order):
    raw = market_request((15_000, 15_000, 10_000), (opportunity(0, 0, 1, 5, 2, 40_000),))
    result = run(reorder(apply_budgets(raw, budget(7, 50_000, (1, 2, 3))), order))
    assert rejections(result) == {200_000: "PACKAGE_INTERNAL_CASH_LIMIT"}
    assert filled_package_lots(result) == {1: 15_000, 2: 0, 3: 10_000}
    assert balances(result)[(0, 0)][:2] == (50_000, 0)


@pytest.mark.parametrize("order", ((0, 1), (1, 0)), ids=("sorted", "reversed"))
def test_atomic_two_leg_packages_keep_whole_ratios_and_priority(order):
    # Buy spot at 10, sell the other instrument at 8; only 3 lots of the second book exist.
    def plan(package_id, lots):
        base = 2 * (package_id - 1)
        return PackagePlan(package_id=package_id, account=0, profile_revision=1, starts_at=10, deadline_at=90,
                           policy="sim_account_atomic", nodes=(
                               PackageTrade(node_id=1, command=command(base, 0, 1, lots, price=10, tif="fok")),
                               PackageTrade(node_id=2, command=command(base + 1, 1, -1, lots, price=8, tif="fok"))))
    value = request((plan(1, 2), plan(2, 3)), (instrument(0, 1, 0), instrument(1, 2, 0)),
                    (opportunity(0, 0, 1, 5, 10, 100), opportunity(1, 1, -1, 5, 8, 3)),
                    balances=((0, 0, (1_000_000, 0, 0, 0, 0, 0, 0)), (0, 2, (100, 0, 0, 0, 0, 0, 0))))
    actual = balances(run(reorder(value, order)))
    assert {key: actual[key][0] for key in ((0, 0), (0, 1), (0, 2))} == {
        (0, 0): 1_000_000 - 20 + 16, (0, 1): 2, (0, 2): 98}


@pytest.mark.parametrize("order", ((0, 1), (1, 0)), ids=("sorted", "reversed"))
def test_an_earlier_start_still_precedes_a_lower_id(order):
    result = run(reorder(fok((3, 2), 4, starts=(11, 10)), order))
    assert filled_package_lots(result) == {1: 0, 2: 2}
    assert balances(result)[(0, 0)][0] == 1_000_000 - 4


@pytest.mark.parametrize("cut", (10, 11))
def test_restored_run_keeps_the_same_priority(cut):
    value = replace(reorder(fok((3, 2), 4), (1, 0)), carry_bundle=CarryBundle(()))
    orders = value.order_bundle
    prefix = replace(value, as_of=cut, order_bundle=replace(
        orders, opportunities=tuple(row for row in orders.opportunities if row.available_at <= cut)))
    root, full = (FinancialExecutionRequestV1(financial=audited(row)) for row in (prefix, value))
    with NativeFinancialStreamSessionV2(root) as stream:
        _advance(stream)
        checkpoint = stream.checkpoint(caller_schema="package.order.v1", caller_state=b"order")
    restored, _ = NativeFinancialStreamSessionV2.restore(
        root, checkpoint, expected_sha256=sha256(checkpoint).hexdigest(), caller_schema="package.order.v1")
    with restored:
        restored.append(full, expected_generation=0)
        _advance(restored)
        result = restored.result(finalize=True)
    assert filled_package_lots(result) == {1: 3, 2: 0}
    assert balances(result)[(0, 0)][0] == 1_000_000 - 6


def test_the_supplied_tuple_itself_is_left_as_given():
    value = reorder(fok((3, 2), 4), (1, 0))
    assert isinstance(value.order_bundle.package_bundle, PackageExecutionBundle)
    assert [plan.package_id for plan in value.order_bundle.package_bundle.plans] == [2, 1]
