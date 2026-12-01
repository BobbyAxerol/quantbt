"""Literal shared-account controls on the existing public native package route."""

from dataclasses import replace

from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.package_execution import PackagePlan, PackageResource, PackageTrade
from tests.algorithms_q12110.test_q12110_public import reports
from test_public_packages import balances, command, instrument, opportunity, request, rows, run


def test_three_same_clock_packages_share_only_twenty_thousand_quote_counts():
    plans = tuple(
        PackagePlan(
            package_id=index + 1, account=0, profile_revision=1, starts_at=2,
            deadline_at=90, policy="concurrent",
            nodes=(PackageTrade(node_id=1, command=command(index, 0, 1, 5_000, price=2)),),
        )
        for index in range(3)
    )
    value = request(
        plans, (instrument(0, 1, 0),), (opportunity(0, 0, 1, 5, 2, 15_000),),
        balances=((0, 0, (20_000, 0, 0, 0, 0, 0, 0)),),
    )

    # Before the match, the first two submissions hold all quote; the
    # third has no claim on its own separate copy of physical buying power.
    before_match = run(replace(value, as_of=4))
    assert balances(before_match)[(0, 0)] == (0, 20_000, 0, 0, 0, 0, 0)
    assert before_match.native.order_execution.original_fill_count == 0
    assert [row["order_id"] for row in reports(before_match)
            if row["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"] == [300_000]

    result = run(value)
    output = result.native.order_execution.packages
    assert result.native.order_execution.original_fill_count == 2
    assert balances(result).get((0, 0), (0,) * 7) == (0,) * 7
    assert balances(result)[(0, 1)] == (10_000, 0, 0, 0, 0, 0, 0)
    identities = [row["package_id"] for row in rows(output, "leg_ids")]
    got = dict(zip(identities, rows(output, "leg_values"), strict=True))
    assert [got[i]["actual_fill_lots"] for i in (1, 2, 3)] == [5_000, 5_000, 0]
    assert all(row["working_count"] == 0 for row in got.values())


def test_triangle_uses_one_point_998_net_and_keeps_currency_dust():
    # Currency counts are 1e-4. Leg 1 sells 1 A for 2 B and pays .002 B.
    # Leg 2 can only sell 1.99 B, so .008 B remains after A -> B -> C -> A.
    fees = (OrderExecutionFee(currency=1, rate="0.001", basis="quote_notional", minimum_count=0),)
    instruments = (
        instrument(0, 0, 1, fees),
        replace(instrument(1, 1, 2), quantity_quantum="0.01"),
        instrument(2, 0, 2),
    )
    plan = PackagePlan(
        package_id=1, profile_revision=1, account=0, starts_at=2, deadline_at=90,
        policy="sequential", sweep_currency=0,
        nodes=(
            PackageTrade(node_id=1, command=command(0, 0, -1, 10_000, price=2)),
            PackageTrade(
                node_id=2, command=command(1, 1, -1, 200, price=3), after=(1,),
                resource=PackageResource(from_node=1, account=0, currency=1, maximum_count=20_000),
            ),
            PackageTrade(
                node_id=3, command=command(2, 2, 1, 60_000, unit="quote_notional", price=6), after=(2,),
                resource=PackageResource(from_node=2, account=0, currency=2, maximum_count=60_000),
            ),
        ),
    )
    value = request(
        (plan,), instruments,
        (opportunity(0, 0, -1, 5, 2, 10_000),
         opportunity(1, 1, -1, 15, 3, 200),
         opportunity(2, 2, 1, 25, 6, 10_000)),
        balances=((0, 0, (10_000, 0, 0, 0, 0, 0, 0)),), feedback=2,
    )
    first = run(replace(value, as_of=6))
    assert balances(first)[(0, 1)] == (19_980, 0, 0, 0, 0, 0, 0)

    result = run(value)
    output = result.native.order_execution.packages
    legs = rows(output, "leg_values")
    assert result.native.order_execution.original_fill_count == 3
    assert [row["actual_fill_lots"] for row in legs] == [10_000, 199, 9_950]
    assert balances(result)[(0, 0)] == (9_950, 0, 0, 0, 0, 0, 0)
    assert balances(result)[(0, 1)] == (80, 0, 0, 0, 0, 0, 0)
    assert balances(result).get((0, 2), (0,) * 7) == (0,) * 7


def test_modeled_spread_matches_six_to_three_and_retains_parent_remainder():
    from test_public_atomic import assert_account, atomic_request

    value = atomic_request(
        policy="modeled_native_spread", target=5, capacity=3, net_limit=12,
        net_price=12,
    )
    old = value.order_bundle.package_bundle
    plan = old.plans[0]
    short, = plan.nodes[1:]
    smaller_short = replace(short, command=replace(short.command, demand_count=1))
    plan = replace(plan, nodes=(plan.nodes[0], smaller_short))
    quote, = old.quotes
    packages = replace(old, plans=(plan,), quotes=(replace(quote, ratios=(2, -1)),))
    result = run(replace(value, order_bundle=replace(value.order_bundle, package_bundle=packages)))

    output = result.native.order_execution.packages
    parent, = rows(output, "package_values")
    assert parent["target_units"] == 5 and parent["actual_matched_units"] == 3
    assert parent["known_matched_units"] == 3
    assert [row["actual_fill_lots"] for row in rows(output, "leg_values")] == [6, 3]
    assert not rows(output, "package_flags")[0]["quantity_complete"]
    match, = rows(output, "match_values")
    assert match["actual_units"] == 3
    assert_account(result, 999_964, 6, 97)
