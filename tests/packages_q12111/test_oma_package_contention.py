"""Literal shared-account controls on the existing public native package route."""

from dataclasses import replace

import pytest

from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.liquidity_execution import PACKAGE_SYNTHETIC_DEPTH_STP_CAPABILITY
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.package_execution import PackageExecutionBundle, PackagePlan, PackageResource, PackageTrade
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


def grouped_package(later_lots):
    from tests.q12116.test_oma_matching_constraints import grouped_book

    value = grouped_book("cancel_maker", "fok", later_lots=later_lots, control=True)
    maker, taker, control = value.order_bundle.scheduled_commands
    plan = PackagePlan(
        package_id=1, profile_revision=1, account=1, starts_at=3,
        deadline_at=90, policy="sequential",
        nodes=(PackageTrade(node_id=1, command=replace(taker.command, command_id=20_000, order_id=20_000)),),
    )
    return replace(value, order_bundle=replace(
        value.order_bundle, scheduled_commands=(maker, control),
        package_bundle=PackageExecutionBundle(plans=(plan,)),
    ))


@pytest.mark.parametrize("later_lots", [2, 3])
def test_package_fok_uses_grouped_stp_and_only_one_physical_liquidity_owner(later_lots):
    from tests.liquidity_q12109.test_public_depth import fills

    request = grouped_package(later_lots)
    envelope = FinancialExecutionRequestV1(financial=request)
    assert PACKAGE_SYNTHETIC_DEPTH_STP_CAPABILITY in envelope.handshake.required_capabilities
    result = run(request)
    actual = result.native.order_execution
    leg, = rows(actual.packages, "leg_values")
    wallets = balances(result)
    assert wallets[(0, 0)][:2] == (20_000, 0)
    if later_lots == 2:
        assert fills(result) == [(30, 100, 2), (30, 102, 2)]
        assert leg["actual_fill_lots"] == 0
        assert wallets[(0, 1)][:2] == (0, 2)
        assert wallets[(1, 0)][:2] == (20_000, 0)
        assert wallets[(2, 0)][:2] == (19_596, 0)
        assert "STP_CANCEL_MAKER" not in actual.report_reasons
    else:
        assert fills(result) == [(20_000, 100, 2), (20_000, 102, 3)]
        assert leg["actual_fill_lots"] == 5
        assert wallets[(0, 1)][:2] == (2, 0)
        assert wallets[(1, 0)][:2] == (19_494, 0)
        assert wallets[(2, 0)][:2] == (20_000, 0)
        assert "STP_CANCEL_MAKER" in actual.report_reasons
    assert all(wallets[(account, 0)][1] == 0 for account in (0, 1, 2))


def test_atomic_package_stp_refuses_before_resource_mutation_at_both_boundaries():
    from test_events_boundary import assert_raw_guard

    value = grouped_package(3)
    package = value.order_bundle.package_bundle
    plan, = package.plans
    atomic = replace(package, plans=(replace(plan, policy="sim_account_atomic"),))
    error = "synthetic depth STP cannot combine with atomic package matching"
    with pytest.raises(ValueError, match=error):
        replace(value.order_bundle, package_bundle=atomic)
    object.__setattr__(value.order_bundle, "package_bundle", atomic)
    assert_raw_guard(value, match=error)


@pytest.mark.parametrize("amend_latency,maker_hold", [(0, 2), (2, 0)])
def test_package_stp_sees_maker_amend_only_after_its_effective_clock(amend_latency, maker_hold):
    from tests.liquidity_q12109.test_public_depth import fills, place

    value = grouped_package(3)
    bundle = value.order_bundle
    original = bundle.package_bundle
    plan, = original.plans
    package = replace(original, plans=(replace(plan, starts_at=4),))
    maker, _ = bundle.scheduled_commands
    amendment = place(
        15, 3, action="amend", order_id=10, revision_id=2,
        demand_unit="lots", demand_count=2, price_ticks=103,
    )
    profile = replace(bundle.profile, amend_latency_ns=amend_latency)
    result = run(replace(value, order_bundle=replace(
        bundle, package_bundle=package, scheduled_commands=(maker, amendment),
        profile=profile,
    )))

    assert fills(result) == [(20_000, 100, 2), (20_000, 102, 3)]
    assert balances(result)[(0, 1)][:2] == (2 - maker_hold, maker_hold)
    assert balances(result)[(1, 0)][:2] == (19_494, 0)
    history = reports(result)
    closed = [row for row in history if row["reason"] == "STP_CANCEL_MAKER"]
    amended = [row for row in history if row["order_id"] == 10 and row["report_kind"] == 9]
    if amend_latency == 0:
        assert [row["economic_at"] for row in amended] == [3]
        assert not closed
    else:
        assert not amended
        assert [row["economic_at"] for row in closed] == [4]


def test_grouped_package_restores_pending_arrival_with_the_original_hold():
    from hashlib import sha256

    from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
    from quantbt.core.carry import CarryBundle
    from tests.accounting_q12104.test_oma_fixed_valuation import audited
    from tests.liquidity_q12109.test_public_depth import fills
    from tests.q12116.test_physical_action_durable_receipts import _advance

    value = grouped_package(3)
    bundle = value.order_bundle
    maker, _ = bundle.scheduled_commands
    profile = replace(bundle.profile, submit_latency_ns=1)
    full = replace(value, carry_bundle=CarryBundle(()), order_bundle=replace(bundle, profile=profile))
    prefix = replace(full, as_of=3, order_bundle=replace(full.order_bundle, scheduled_commands=(maker,)))
    root = FinancialExecutionRequestV1(financial=audited(prefix))
    appended = FinancialExecutionRequestV1(financial=audited(full))
    with NativeFinancialStreamSessionV2(root) as stream:
        _advance(stream)
        checkpoint = stream.checkpoint(caller_schema="oma.package-stp.v1", caller_state=b"held")

    restored, state = NativeFinancialStreamSessionV2.restore(
        root, checkpoint, expected_sha256=sha256(checkpoint).hexdigest(), caller_schema="oma.package-stp.v1",
    )
    with restored:
        assert state == b"held"
        restored.append(appended, expected_generation=0)
        _advance(restored)
        result = restored.result(finalize=True)
    direct = run(full)
    assert fills(result) == fills(direct) == [(20_000, 100, 2), (20_000, 102, 3)]
    assert balances(result) == balances(direct)
    assert balances(result)[(0, 1)][:2] == (2, 0)
    assert [row["economic_at"] for row in reports(result) if row["reason"] == "STP_CANCEL_MAKER"] == [4]
