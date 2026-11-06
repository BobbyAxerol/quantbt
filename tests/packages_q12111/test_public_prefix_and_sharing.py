"""Package-level capacity, information frontier and mandate-revision controls."""
from dataclasses import replace

import pytest

from quantbt.core.package_events import PackageHedgeUpdate
from quantbt.core.package_execution import PackageExecutionBundle, PackagePlan, PackageTrade
from test_public_hedge import hedge_request
from test_public_packages import balances, command, instrument, opportunity, request, rows, run


def test_independent_packages_share_one_cash_and_liquidity_authority():
    first = PackagePlan(package_id=1, profile_revision=1, account=0, starts_at=2,
        deadline_at=90, policy="concurrent", nodes=(PackageTrade(node_id=1,
            command=command(0, 0, 1, 10_000, price=2)),))
    second_command = replace(command(1, 0, 1, 10_000, price=2),
        command_id=900_000, order_id=900_000)
    second = replace(first, package_id=2, nodes=(PackageTrade(node_id=1,
        command=second_command),))
    result = run(request((first, second), (instrument(0, 1, 0),),
        (opportunity(0, 0, 1, 5, 2, 10_000),)))
    assert result.native.order_execution.original_fill_count == 1
    assert balances(result)[(0, 0)][0] == 980_000
    assert balances(result)[(0, 1)][0] == 10_000
    actual = rows(result.native.order_execution.packages, "leg_values")
    assert sorted(row["actual_fill_lots"] for row in actual) == [0, 10_000]


def update_request(*, target, received=50, as_of=23):
    value = hedge_request()
    bundle = value.order_bundle.package_bundle
    mandate = replace(bundle.plans[0].hedge, target=target)
    update = PackageHedgeUpdate(event_id=950_000, source_id=950_000,
        source_sequence=0, economic_at=19, available_at=19, received_at=received,
        package_id=1, revision=2, hedge=mandate)
    return replace(value, as_of=as_of, order_bundle=replace(value.order_bundle,
        package_bundle=replace(bundle, hedge_updates=(update,))))


def test_unreceived_future_hedge_mandate_cannot_change_client_prefix():
    original = run(update_request(target=1))
    mutated = run(update_request(target=20))
    assert balances(original) == balances(mutated)
    for name in ("leg_values", "package_ids", "package_values", "package_risk"):
        assert rows(original.native.order_execution.packages, name) == rows(
            mutated.native.order_execution.packages, name)
    assert original.summary()["packages"] == mutated.summary()["packages"]
    assert original.summary()["packages"]["packages"][0]["hedge_mandate"]["target"] == 0


def test_received_mandate_revision_keeps_actual_fills_and_original_primary_demand():
    result = run(update_request(target=1, received=32, as_of=100))
    output = result.native.order_execution.packages
    legs = rows(output, "leg_values")
    assert legs[0]["requested_count"] == 100_000
    assert legs[0]["actual_fill_lots"] == 30_000
    assert legs[1]["actual_fill_lots"] == 30_000
    package = result.summary()["packages"]["packages"][0]
    assert package["profile_revision"] == 2
    assert package["hedge_mandate"]["target"] == 1
    assert package["risk"]["actual_residual"] == pytest.approx(-1)
    assert not package["quantity_complete"]
    assert not package["lifecycle_complete"]
