"""Tiny immutable requests for actual FX/package qualification, not a ledger.

USD is currency 0 (cent counts), BASE/EUR is 1, SHARE/GBP is 2. Times are
literal nanoseconds. Observe-only hedge mandates have a declared large tolerance
so their actual Native/Client coordinators expose factor validity without
creating unrelated trades. No fixture constructs or executes a native account.
"""
from dataclasses import replace

from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice,
    FinancialReplayRequest,
)
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionInstrument,
    OrderExecutionProfile,
)
from quantbt.core.package_events import PackageRiskUpdate
from quantbt.core.package_execution import (
    PackageExecutionBundle, PackageHedge, PackagePlan, PackageTrade,
)
from quantbt.core.product_lifecycle import ProductFactor
from quantbt.core.risk import (
    CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile,
    RiskRequest,
)


AGE = 1_000
DEADLINE = 80


def price(value, at=0):
    return FinancialPrice(float(value), at, at, maximum_age_ns=AGE)


def fx_event(identifier, asset, sequence, at, received, *, value="100",
             reason=None, microstep=0):
    return CarryEvent(
        event_id=identifier, kind="fx" if reason is None else "fx_invalidate",
        payload=(asset, AGE if reason is None else reason),
        economic_at=at, available_at=at, received_at=received,
        source_id=7_000 + asset, source_sequence=sequence,
        reference=value if reason is None else "0", microstep=microstep,
    )


def share_ratio():
    return CarryEvent(
        event_id=9_001, kind="share_ratio", payload=(2, 1), rate="1.25",
        economic_at=1, available_at=1, received_at=1,
        source_id=7_100, source_sequence=0,
    )


def risk_request(fx, *, at=0, marks=(), risk_currency=0, revision=1):
    profile = RiskProfile(
        account=0, profile_id=71, revision=revision,
        effective_at=at, available_at=at, maximum_age_ns=AGE, method="gross",
        collateral=tuple(CollateralSchedule(i, (CollateralTier(None, 1.0),))
                         for i in range(3)),
        margin=MarginParameters(0.1, 0.05),
    )
    return RiskRequest(
        frame=RiskFrame(at, risk_currency, fx, marks), profiles=(profile,),
    )


def risk_packet(request, *, at=25, received=40):
    original = request.order_bundle.initial_risk
    updated = replace(
        original, frame=replace(original.frame, as_of=at),
        profiles=tuple(replace(p, revision=2, effective_at=at, available_at=at)
                       for p in original.profiles),
    )
    return PackageRiskUpdate(
        event_id=8_025, source_id=8_100, source_sequence=0,
        economic_at=at, available_at=at, received_at=received, request=updated,
    )


def observer_plan(identifier, locus, *, risk_currency=0, fx_axis=1,
                  mark_axis=None, instrument_count=0):
    command = OrderExecutionCommand(
        command_id=100_000 * identifier, order_id=100_000 * identifier,
        task_id=identifier, revision_id=1, action="place", account=0, symbol=0,
        side=1, style="limit", price_ticks=100, tif="gtc", demand_unit="lots",
        demand_count=1, reduce_only=False, post_only=False,
    )
    factor = ProductFactor(
        factor_id=identifier, unit="price", economic_at=0, available_at=0,
        maximum_age_ns=AGE,
        fx_d1=tuple(1.0 if i == fx_axis else 0.0 for i in range(3)),
        fx_d2=(0.0, 0.0, 0.0),
        mark_d1=tuple(1.0 if i == mark_axis else 0.0
                      for i in range(instrument_count)),
        mark_d2=(0.0,) * instrument_count,
    )
    return PackagePlan(
        package_id=identifier, profile_revision=1, account=0, starts_at=2,
        deadline_at=DEADLINE, policy="hedge_after_primary", locus=locus,
        nodes=(PackageTrade(node_id=1, command=command),),
        maximum_steps=8, maximum_attempts=1,
        hedge=PackageHedge(
            node_id=1, factor=factor, risk_currency=risk_currency, target=0.0,
            tolerance=1_000_000.0, exposure_per_lot=1.0, maximum_lots=1,
        ),
    )


def package_request(events, *, as_of, with_share=False, axes=(1,)):
    fx = (price(1), price(100), price(125))
    plans = tuple(
        observer_plan(2 * index + offset, locus, fx_axis=axis)
        for index, axis in enumerate(axes)
        for offset, locus in ((1, "native"), (2, "client"))
    )
    instrument = OrderExecutionInstrument(
        symbol=0, definition_revision=1, kind="spot", base=1, quote=0,
        price_quantum="1", quantity_quantum="1", minimum_lots=1,
        maximum_lots=2, minimum_quote_notional_count=0,
        lower_price_ticks=1, upper_price_ticks=200,
    )
    orders = OrderExecutionBundle(
        profile=OrderExecutionProfile(
            revision=1, maximum_orders=8, maximum_reports_per_order=8,
            maximum_commands_per_callback=8, submit_latency_ns=0,
            cancel_latency_ns=1, amend_latency_ns=0, feedback_latency_ns=0,
        ),
        instruments=(instrument,), initial_risk=risk_request(fx),
        package_bundle=PackageExecutionBundle(plans=plans),
    )
    balances = ((0, 0, (100_000, 0, 0, 0, 0, 0, 0)),
                (0, 1, (1, 0, 0, 0, 0, 0, 0)))
    if with_share:
        balances += ((0, 2, (1, 0, 0, 0, 0, 0, 0)),)
    return FinancialReplayRequest(
        accounts=(0,), currencies=(FinancialCurrency("0.01"),
                                   FinancialCurrency("1"), FinancialCurrency("1")),
        operations=(), as_of=as_of, reporting_currency=0, fx=fx,
        opening_balances=balances, retention="audit", admission="model_proposal",
        carry_bundle=CarryBundle(tuple(events), maximum_events=256),
        order_bundle=orders,
    )


def positive_then_revoke(as_of, *, revoke_received=30, packet_received=None):
    events = (
        fx_event(10_010, 1, 1, 10, 50),
        fx_event(10_020, 1, 2, 20, revoke_received, reason=5),
    )
    request = package_request(events, as_of=as_of)
    if packet_received is not None:
        bundle = request.order_bundle.package_bundle
        request = replace(request, order_bundle=replace(
            request.order_bundle, package_bundle=replace(
                bundle, risk_updates=(risk_packet(request, received=packet_received),)),
        ))
    return request


def restore_before_old_missing(as_of):
    return package_request((
        fx_event(10_020, 1, 1, 20, 50, reason=5),
        fx_event(10_030, 1, 2, 30, 35, value="101"),
    ), as_of=as_of)


def unchanged_restore(as_of):
    # The final two quotes have identical value AND price metadata. Only source
    # sequence/receipt advance; a value-change-only delta omits both FX axes.
    return package_request((
        share_ratio(),
        fx_event(10_009, 1, 1, 9, 40, reason=5),
        fx_event(10_010, 1, 2, 10, 50),
        fx_event(10_011, 1, 3, 10, 20),
    ), as_of=as_of, with_share=True, axes=(1, 2))


def direct_share_tombstone(as_of):
    return package_request((
        share_ratio(),
        fx_event(12_020, 2, 1, 20, 30, reason=5),
        fx_event(10_030, 1, 1, 30, 35, value="101"),
        fx_event(12_050, 2, 2, 50, 55, value="126.25"),
    ), as_of=as_of, with_share=True, axes=(2,))


def cross_numeraire(as_of):
    # Display USD; EUR/USD=.8, GBP/USD=1.5. Two unit linear positions with
    # entry10/mark20 contribute USD10 + GBP10; their mark sensitivities are
    # USD/EUR=1.25 and GBP/EUR=1.875. Held GBP1 makes its haircut observable.
    request = package_request((
        fx_event(10_010, 1, 1, 10, 50, value="0.8"),
        fx_event(10_020, 1, 2, 20, 30, reason=5),
        fx_event(10_040, 1, 3, 40, 45, value="0.5"),
    ), as_of=as_of)
    display = (price(1), price(0.8), price(1.5))
    marks = (price(20), price(20))
    initial = risk_request(
        (price(1.25), price(1), price(1.875)), marks=marks, risk_currency=1,
    )
    plans = tuple(
        observer_plan(2 * axis + offset, locus, risk_currency=1, fx_axis=None,
                      mark_axis=axis, instrument_count=2)
        for axis in (0, 1) for offset, locus in ((1, "native"), (2, "client"))
    )
    request = replace(
        request, fx=display,
        opening_balances=((0, 0, (100_000, 0, 0, 0, 0, 0, 0)),
                          (0, 2, (1, 0, 0, 0, 0, 0, 0))),
        instruments=(FinancialInstrument(0, "1"), FinancialInstrument(2, "1")),
        opening_positions=((0, 0, 1, 10.0, 0), (0, 1, 1, 10.0, 0)), marks=marks,
        haircuts=(1.0, 0.7, 0.8),
        order_bundle=replace(
            request.order_bundle, initial_risk=initial,
            package_bundle=PackageExecutionBundle(plans=plans),
        ),
    )
    packet = risk_packet(request, received=35)
    return replace(request, order_bundle=replace(
        request.order_bundle, package_bundle=replace(
            request.order_bundle.package_bundle, risk_updates=(packet,)),
    ))


def scheduling_rollback(as_of):
    # The revoke itself is admissible at microstep64. Its same-time Native
    # package wake needs65, above the public CarryBundle bound: fail mid-event,
    # after a prior independent capital posting has genuinely committed.
    request = package_request((
        fx_event(10_010, 1, 1, 10, 10),
        fx_event(10_020, 1, 2, 20, 30, reason=5, microstep=64),
    ), as_of=as_of)
    withdrawal = FinancialOperation(
        operation_id=500, source_event_id=500, kind="capital",
        payload=(0, -1, 0, 700), economic_at=5, available_at=5,
    )
    return replace(request, operations=(withdrawal,))
