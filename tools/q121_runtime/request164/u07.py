"""Working-order/profile forks on real typed inputs; no simulated fills."""
from dataclasses import replace

from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionFee
from quantbt.core.order_execution_rules import (
    OrderExecutionFeeProfile, OrderExecutionFeeSchedule, OrderExecutionFeeTier,
)
from quantbt.core.package_execution import PackageExecutionBundle, PackagePlan, PackageTrade
from quantbt.core.package_events import PackageRiskUpdate

from .cases import PreparedCase, expected
from .common import command, frontier, opportunity, orders, request, risk, scheduled


def fee_profile(*, available=6):
    fees = (OrderExecutionFee(currency=0, basis="native_per_lot", rate="2", minimum_count=0),)
    return OrderExecutionFeeProfile(account=0, currency=0, opening_volume_count=0, schedules=(
        OrderExecutionFeeSchedule(revision=2, effective_at=6, available_at=available,
            tiers=(OrderExecutionFeeTier(minimum_committed_count=0, maker_fees=fees, taker_fees=fees),)),))


def working_request(at=8, *, amend_total=3, fee_only=False, future=False, invalid=None):
    initial = risk(100)
    if invalid is not None:
        p = initial.profiles[0]
        if invalid == "stale":
            initial = replace(initial, profiles=(replace(p, maximum_age_ns=0),))
        elif invalid == "future":
            initial = replace(initial, profiles=(replace(p, available_at=2),))
        elif invalid == "missing":
            initial = replace(initial, profiles=())
        elif invalid == "venue-exact":
            initial = replace(initial, profiles=(replace(p, method="venue_exact"),))
        else:
            raise ValueError("unsupported bounded risk negative")
    changed = risk(100, im=.1 if fee_only else .12, at=12 if future else 6, revision=2)
    update = PackageRiskUpdate(event_id=701, source_id=701, source_sequence=0,
        economic_at=6, available_at=12 if future else 6, received_at=12 if future else 6,
        request=changed)
    # X is an actual attempted trade. W stays ordinary so TOTAL amendments are
    # legal; an external amend of a package-owned namespace is source-rejected.
    x = PackagePlan(package_id=1, profile_revision=1, account=0, starts_at=2, deadline_at=90,
        policy="concurrent", maximum_attempts=1,
        nodes=(PackageTrade(node_id=1, command=command(200000, 1)),))
    amend = OrderExecutionCommand(command_id=10001, action="amend", order_id=10000,
                                 revision_id=2, demand_unit="lots", demand_count=amend_total)
    bundle = orders(initial, fee="1",
        commands=(scheduled(command(10000, 2), 1, 710), scheduled(amend, 3, 711)),
        opportunities=(opportunity(5, 712), opportunity(7, 713)),
        package=PackageExecutionBundle(plans=(x,), risk_updates=(update,)),
        fee_profiles=(fee_profile(available=12 if future else 6),))
    final = changed if at >= changed.profiles[0].available_at else initial
    return request(bundle, cash=2500, mark=100, at=at, final_risk=frontier(final, at))


def cases():
    rows = (
        ("working-w", 1, {}, dict(position_lots=0, available_counts=2300, reserve_counts=200,
            paid_fees_counts=0, working_total=2, projected_nav="23", projected_im="20", projected_mm="10")),
        ("joint-x-rejected", 2, {}, dict(position_lots=0, available_counts=2300, reserve_counts=200,
            paid_fees_counts=0, working_total=2, joint_nav="22", joint_im="30", joint_mm="15",
            im_deficit="8", x_admission="REJECT", preserve_w=True)),
        ("amend-three-rejected", 4, {}, dict(position_lots=0, available_counts=2300, reserve_counts=200,
            working_total=2, working_revision=1, amend_admission="REJECT", preserve_w=True)),
        ("amend-one-resized", 4, {"amend_total": 1}, dict(position_lots=0, available_counts=2400,
            reserve_counts=100, working_total=1, working_revision=2, amend_admission="RESIZE")),
        ("one-fill", 5, {}, dict(position_lots=1, available_counts=2300, reserve_counts=100,
            paid_fees_counts=100, fills=1, nav="24", im="10", mm="5")),
        ("profile-no-fee-post", 6, {}, dict(position_lots=1, available_counts=2300, reserve_counts=100,
            paid_fees_counts=100, fills=1, nav="24", im="12", mm="5", activation_fee_counts=0)),
        ("main-cancel-remainder", 8, {}, dict(position_lots=1, available_counts=2400, reserve_counts=0,
            paid_fees_counts=100, fills=1, nav="24", im="12", mm="5",
            prospective_nav="22", prospective_im="24", im_deficit="2", remainder="CANCELED_BEFORE_FILL")),
        ("fee-only-fill", 8, {"fee_only": True}, dict(position_lots=2, available_counts=2200,
            reserve_counts=0, paid_fees_counts=300, fills=2, nav="22", im="20", mm="10")),
        ("future-update-not-active", 8, {"future": True}, dict(position_lots=2, available_counts=2300,
            reserve_counts=0, paid_fees_counts=200, fills=2, nav="23", im="20", mm="10",
            future_effective_update_used=False)),
    )
    out = [PreparedCase("U07-" + key, "U07", working_request(at, **kw),
        expected(state | dict(package_x_is_real_attempt=True, no_empty_package=True)),
        ("docs/upgrades/q121-16-4/SUPPLEMENT_CONTRACTS.md#u07---independent-admission-reservations-and-profile-changes",
         "rust/crates/quantbt-engine/src/account/carry/orders/risk/policy.rs",
         "NONEMPTY_X_PACKAGE_ORDINARY_W"))
        for key, at, kw, state in rows]
    for negative in ("stale", "future", "missing", "venue-exact"):
        out.append(PreparedCase("U07-unavailable-" + negative, "U07", working_request(1, invalid=negative),
            expected(dict(position_lots=0, fills=0, available_counts=2500, reserve_counts=0,
                          admission="REJECT_UNAVAILABLE_NOT_ZERO_MARGIN", unavailable=True)),
            ("docs/upgrades/q121-16-4/SUPPLEMENT_CONTRACTS.md#u07---independent-admission-reservations-and-profile-changes",
             "rust/crates/quantbt-engine/src/account/carry/orders/risk_tests.rs"),
            expected_outcome="RISK_UNAVAILABLE"))
    return tuple(out)
