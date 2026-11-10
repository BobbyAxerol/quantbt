"""Sealed T58 admission and T64 declared partial-recovery requests."""
from dataclasses import replace

from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.package_execution import PackageExecutionBundle, PackagePlan, PackageTrade
from quantbt.core.package_events import PackageRiskUpdate
from quantbt.core.product_lifecycle import ProductBundle, ProductEvent, ProductProfile
from quantbt.core.risk import RiskScenario

from .cases import PreparedCase, expected
from .common import command, frontier, opportunity, orders, price, request, risk, scheduled


def option_cases():
    initial = risk(10, im=1., mm=.5, method="scenario")
    initial = replace(initial, scenarios=(RiskScenario(1, replace(initial.frame, marks=(price(30),)), (1.,)),))
    definition = ProductEvent(400, "definition", (), 0, 0, 400, 0,
        profile=ProductProfile(0, "premium_call", 0, 0, 90, 100, 100, 100, 110, strike="100"), received_at=0)
    bundle = orders(initial, commands=(scheduled(command(10000, 1, side=-1, price_ticks=10), 1, 401),),
                    opportunities=(opportunity(2, 402, side=-1, price_ticks=10),))
    output = []
    for cash in (19, 20):
        accepted = cash == 20
        value = request(bundle, cash=cash * 100, mark=10, at=3, product=ProductBundle((definition,)),
                        final_risk=frontier(initial, 3))
        output.append(PreparedCase("U04-cash-" + str(cash), "U04", value,
            expected(dict(opening_position_lots=0, order_at=1, opportunity_at=2,
                projected_nav=str(cash), projected_im="20", projected_mm="10",
                im_deficit="0" if accepted else "1", admission="ADMIT" if accepted else "REJECT",
                cash_counts=3000 if accepted else 1900, position_lots=-1 if accepted else 0,
                fills=1 if accepted else 0, reserve_counts=0, nav=str(cash),
                option_liability="10" if accepted else "0", fees_counts=0,
                rejected_mutation="MUST_PRESERVE_FINANCIAL_AND_ORDER_STATE" if not accepted else None)),
            ("docs/upgrades/q121-16-4/SUPPLEMENT_CONTRACTS.md#u04---short-option-admission-not-opening-holdings",
             "T58", "EUROPEAN_DIRECT_CASH_PRE_EXPIRY")))
    return tuple(output)


def recovery_request(at=20, *, delayed=False, later_mark="valid"):
    initial = risk(10)
    shock = risk(10, im=.5, mm=.4, at=5, revision=2)
    if delayed:
        shock = risk(10, im=.5, mm=.4, at=25, revision=2)
    observation = PackageRiskUpdate(event_id=500, source_id=500, source_sequence=0,
        economic_at=5, available_at=25 if delayed else 5, received_at=28 if delayed else 8,
        request=shock)
    close = command(100000, 2, price_ticks=10, reduce_only=True)
    plan = PackagePlan(package_id=1, profile_revision=1, account=0, starts_at=2, deadline_at=90,
        policy="concurrent", recovery_policy="unwind", risk_recovery=True, maximum_attempts=1,
        nodes=(PackageTrade(node_id=1, command=close, recovery=True),))
    updates = (observation,)
    carry = None
    final = initial if at < (25 if delayed else 5) else shock
    if not delayed:
        # Matching risk and valuation observations are explicit, not a silent terminal refresh.
        late = risk(15, im=.5, mm=.4, at=20, revision=3)
        mark = price(15, 20)
        if later_mark == "missing":
            mark = None
        elif later_mark == "stale":
            mark = price(15, 11, age=0)
        late = replace(late, frame=replace(late.frame, marks=(mark,)))
        updates += (PackageRiskUpdate(event_id=502, source_id=502, source_sequence=0,
            economic_at=20, available_at=20, received_at=20, request=late),)
        if later_mark == "valid":
            carry = CarryBundle((CarryEvent(501, "mark", (0, 100), 20, 20, 501, 0,
                                           reference="15", received_at=20),))
        elif later_mark == "stale":
            carry = CarryBundle((CarryEvent(501, "mark", (0, 0), 11, 11, 501, 0,
                                           reference="15", received_at=11),))
        if at >= 20:
            final = late
    bundle = orders(initial, fee="0.25", package=PackageExecutionBundle(plans=(plan,), risk_updates=updates),
                    opportunities=(opportunity(10, 503, price_ticks=10, lots=1),))
    return request(bundle, cash=700, principal=200, mark=10, at=at, opening_lots=-2, carry=carry,
                   final_risk=frontier(final, at))


def recovery_cases():
    rows = (
        ("prefix-before-receipt", 7, {}, dict(position_lots=-2, fills=0, commands=0,
            cash_counts=700, reserve_counts=0, principal_counts=200, paid_fee_counts=0)),
        ("accepted-before-fill", 9, {}, dict(position_lots=-2, fills=0, cash_counts=650,
            reserve_counts=50, principal_counts=200, nav="5", im="10", mm="8")),
        ("partial-one-lot", 10, {}, dict(position_lots=-1, fills=1, cash_counts=650,
            reserve_counts=25, principal_counts=200, paid_fee_counts=25, nav="4.75", im="5", mm="4",
            im_deficit="0.25", mm_deficit="0")),
        ("late-mark-deficit", 20, {}, dict(position_lots=-1, fills=1, cash_counts=650,
            reserve_counts=25, principal_counts=200, paid_fee_counts=25, upl="-5", nav="-0.25",
            im="7.5", mm="6", im_deficit="7.75", mm_deficit="6.25",
            risk_status="BankruptOrUnresolvedDeficit")),
        ("future-shock-prefix", 10, {"delayed": True}, dict(position_lots=-2, fills=0, commands=0,
            cash_counts=700, reserve_counts=0, principal_counts=200, paid_fee_counts=0, nav="5")),
        ("missing-risk-mark", 20, {"later_mark": "missing"}, dict(risk_status="UNAVAILABLE",
            risk_im=None, risk_mm=None, risk_zero_substitution=False,
            missing_scope="RISK_FRAME_ONLY_PHYSICAL_MARK_RETAINED_NOT_ZERO")),
        ("stale-risk-mark", 20, {"later_mark": "stale"}, dict(risk_status="UNAVAILABLE",
            risk_im=None, risk_mm=None, risk_zero_substitution=False,
            financial_valuation_status="INVALID_STALE_MARK_NOT_ZERO")),
    )
    return tuple(PreparedCase("U05-" + key, "U05", recovery_request(at, **kw),
        expected(state | dict(order_lots=2, maximum_actual_fill_lots=1,
                              no_forced_close_or_repayment=True, package_deadline=90)),
        ("docs/upgrades/q121-16-4/SUPPLEMENT_CONTRACTS.md#u05---actual-partial-recovery-and-remaining-deficit",
         "T64", "DECLARED_RECOVERY_NOT_VENUE_LIQUIDATION"),
        expected_outcome="RISK_UNAVAILABLE" if "risk_status" in state and state["risk_status"] == "UNAVAILABLE" else "COMPLETE")
        for key, at, kw, state in rows)


def cases():
    return option_cases() + recovery_cases()
