"""W01/W02 synthetic public packets, not observed data or an alternate ledger.

Money is in 0.01 currency counts, quantities in whole units/contracts, and the
tiny clock is nanoseconds. Borrow rates explicitly use a ten-nanosecond period.
"""
from dataclasses import replace

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialReplayRequest,
)
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionFee,
    OrderExecutionProfile, OrderExecutionScheduledCommand,
)
from quantbt.core.product_lifecycle import ProductBundle, ProductEvent, ProductProfile
from quantbt.core.risk import CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest

from .support import carry, command, opportunity, position, price, spot


PILOT_SCOPE = "SYNTHETIC_GENERIC_POLICY_PILOT_NOT_OBSERVED_OR_PRIVATE_ALPHA"
OPENING_STATE = "START_FLAT_BY_DESIGN"
CARRY_PILOTS = (
    ("cash_positive", False, "0.001", 99_200),
    ("financed_positive", True, "0.001", 98_800),
    ("financed_negative", True, "-0.001", 98_760),
    ("basis_no_funding", False, "0", 99_180),
)
CALENDAR_PILOTS = (
    ("fixing_not_published", 22, None, 100_000, 0),
    ("expiry_claim", 24, 1007.0, 100_000, 1_000),
    ("partial_payment", 26, 1007.0, 100_400, 600),
    ("paid_far_survives", 28, 1007.0, 101_000, 0),
)
STAT_PILOTS = (
    ("prefix_ratio_full_hedge", 6, (3, -6), 997.0),
    ("prefix_ratio_partial_hedge", 3, (3, -3), 1000.0),
)
BASKET_PILOTS = (
    ("cash_constrained", 15_000, False, 149.2, 2_880, 4_040, (4, 2, 0), 80),
    ("cancel_releases_only_leaves", 15_000, True, 149.2, 6_920, 0, (4, 2, 0), 80),
    ("funded_but_depth_partial", 30_000, False, 298.9, 14_850, 4_040, (4, 2, 1), 110),
)


def _scheduled(at, value, index):
    return OrderExecutionScheduledCommand(command=value, event_id=70_000 + index,
        source_id=70_000 + index, source_sequence=0, economic_at=at,
        available_at=at, received_at=at)


def _request(bindings, opportunities, scheduled=(), *, cash=100_000, currencies=1,
             instruments=(), marks=(), fx=None, as_of=50, retention="audit", **changes):
    profile = OrderExecutionProfile(revision=12, maximum_orders=32,
        maximum_reports_per_order=64, maximum_commands_per_callback=8,
        submit_latency_ns=0, cancel_latency_ns=2, amend_latency_ns=0,
        feedback_latency_ns=0)
    resolved_fx = tuple(price(1) for _ in range(currencies)) if fx is None else fx
    initial_risk = None
    if instruments:
        initial_risk = RiskRequest(RiskFrame(0, 0, resolved_fx, tuple(marks)),
            (RiskProfile(0, 12112, 1, 0, 0, 10_000, "gross",
                tuple(CollateralSchedule(i, (CollateralTier(None, 1.0),)) for i in range(currencies)),
                MarginParameters(0.1, 0.05)),))
    bundle = OrderExecutionBundle(profile=profile, instruments=tuple(bindings), initial_risk=initial_risk,
        opportunities=tuple(opportunities), scheduled_commands=tuple(
            _scheduled(at, value, index) for index, (at, value) in enumerate(scheduled)))
    return FinancialReplayRequest(accounts=(0,),
        currencies=tuple(FinancialCurrency("0.01") for _ in range(currencies)),
        operations=(), as_of=as_of, reporting_currency=0,
        fx=resolved_fx,
        instruments=tuple(instruments), marks=tuple(marks),
        opening_balances=((0, 0, (cash, 0, 0, 0, 0, 0, 0)),),
        admission="model_proposal", retention=retention, order_bundle=bundle, **changes)


def carry_round_trip(*, financed=False, rate="0.001", as_of=50, retention="audit",
                     late_entitlement=False):
    """Buy spot2/short perp2 at100, exit both at105; four actual fee-bearing fills."""
    fee = (OrderExecutionFee(currency=0, basis="quote_notional", rate="0.01",
        minimum_count=0),)
    bindings = (spot(0, 1, 0, fees=fee, quantity_quantum="1"),
        position(1, 0, fees=fee))
    bindings = tuple(replace(row, upper_price_ticks=200) for row in bindings)
    orders = ((3, command(0, 0, 1, 2)), (4, command(1, 1, -1, 2)),
        (29, command(2, 0, -1, 2, price=105)),
        (29, command(3, 1, 1, 2, price=105, reduce_only=True)))
    events = (
        carry(20_010, "funding_estimate", (0, 0), 9, rate="0.9"),
        carry(20_011, "funding_entitlement", (0, 0, 10), 15, reference="100",
            available_at=18 if late_entitlement else 15, received_at=19),
        carry(20_012, "funding_payment", (20_011,), 20, rate=rate),
        carry(20_013, "fx", (1, 10_000), 30, reference="105"),
        carry(20_014, "mark", (0, 10_000), 30, reference="105"),
    )
    if financed:
        events += (carry(20_001, "borrow_terms", (0, 0, 10, 0, 10_000, 0, 10_000),
                       rate="0.01"),
            carry(20_002, "borrow", (0, 0, 10_000), 2),
            carry(20_003, "accrue", (0, 0, 0), 22),
            carry(20_004, "repay", (0, 0, 10_400, 1, 0), 42))
    value = _request(bindings, (opportunity(0, 0, 1, 5, 100, 2),
        opportunity(1, 1, -1, 6, 100, 2), opportunity(2, 0, -1, 30, 105, 2),
        opportunity(3, 1, 1, 31, 105, 2)), orders, currencies=2,
        instruments=(FinancialInstrument(0, "1"),), marks=(price(100),),
        fx=(price(1), price(100)), carry_bundle=CarryBundle(events=events),
        as_of=as_of, retention=retention)
    return replace(value, currencies=(FinancialCurrency("0.01", principal_limit=10_000),
        FinancialCurrency("0.01")))


def _product(identifier, kind, payload=(), at=0, **changes):
    values = dict(event_id=identifier, kind=kind, payload=tuple(payload),
        economic_at=at, available_at=at, received_at=at,
        source_id=identifier, source_sequence=0)
    values.update(changes)
    return ProductEvent(**values)


def late_after_exit(*, retention="audit", as_of=50):
    """Actual short2 at funding15, exits31, entitlement35, payment40."""
    value = carry_round_trip(retention=retention, as_of=as_of)
    events = tuple(replace(event, available_at=35, received_at=36) if event.kind == "funding_entitlement"
        else replace(event, economic_at=40, available_at=40, received_at=40) if event.kind == "funding_payment"
        else event for event in value.carry_bundle.events)
    return replace(value, carry_bundle=replace(value.carry_bundle, events=events))


def calendar_expiry(*, as_of=28, roll=False, retention="audit", fixing="110"):
    """Actual near/far contracts; near cash claim never closes the far hedge."""
    profiles = (ProductProfile(0, "linear_future", 0, 0, 19, 20, 20, 20, 25),
        ProductProfile(1, "linear_future", 0, 0, 79, 80, 80, 80, 85))
    orders = [(2, command(0, 0, 1, 1, price=100)),
        (3, command(1, 1, -1, 1, price=105))]
    opportunities = [opportunity(0, 0, 1, 5, 100, 1), opportunity(1, 1, -1, 6, 105, 1)]
    marks = (price(110), price(108))
    if roll:
        profiles += (ProductProfile(2, "linear_future", 0, 0, 119, 120, 120, 120, 125),)
        orders += [(39, command(2, 1, 1, 1, price=108, reduce_only=True)),
            (40, command(3, 2, -1, 1, price=110))]
        opportunities += [opportunity(2, 1, 1, 40, 108, 1), opportunity(3, 2, -1, 41, 110, 1)]
        marks += (price(110),)
    events = tuple(_product(30_000 + i, "definition", profile=p)
        for i, p in enumerate(profiles)) + (
        _product(30_010, "fixing", (0, 20, 20, 1), 20, value=fixing,
            available_at=23, received_at=23),
        _product(30_011, "expiry", (0, 0, 30_010, 1), 20,
            available_at=23, received_at=23),
        _product(30_012, "payment", (30_011, 400), 25),
        _product(30_013, "payment", (30_011, 600), 27),
    )
    return _request(tuple(position(i, i) for i in range(len(profiles))), opportunities,
        orders, instruments=tuple(FinancialInstrument(0, "1") for _ in profiles),
        marks=marks, product_bundle=ProductBundle(events), as_of=as_of, retention=retention)


def stat_pair(*, hedge_capacity=6, retention="audit"):
    value = _request((position(0, 0), position(1, 1)),
        (opportunity(0, 0, 1, 10, 10, 3), opportunity(1, 1, -1, 12, 5, hedge_capacity)),
        instruments=(FinancialInstrument(0, "1"), FinancialInstrument(0, "1")),
        marks=(price(11), price(6)), as_of=35, retention=retention)
    return replace(value, order_bundle=replace(value.order_bundle, decision_times=(6, 8, 20, 35)))


class PrefixRatioPolicy:
    """Supplied prefix-fit vintages; no fitting, financial state or fills in Python."""

    def __init__(self, future_ratio=-9):
        # selection cutoff, fit-ready, activation, signed hedge/primary ratio.
        self.vintages = ((4, 7, 8, -2), (25, 28, 30, future_ratio))
        self.selected = None
        self.hedge_sent = False
        self.decisions, self.commands = [], []

    def on_order_event(self, context):
        now = context.received_at
        known = context.known_position_count(0, 0)
        self.decisions.append((now, known, self.selected))
        value = None
        if self.selected is None:
            eligible = [v for v in self.vintages if v[0] <= v[1] <= now and v[2] <= now]
            if eligible:
                self.selected = max(eligible, key=lambda row: row[2])
                value = command(0, 0, 1, 3, price=10)
        elif known is not None and known > 0 and not self.hedge_sent:
            value = command(1, 1, -1, known * -self.selected[3], price=5)
            self.hedge_sent = True
        if value is not None:
            self.commands.append((now, value))
            context.submit(value)


def partial_basket(*, cash=15_000, cancel=False, retention="audit", missing=False,
                   stale=False):
    """Priority A then B then C, with shared full-demand reserves and finite depth."""
    fee = (OrderExecutionFee(currency=0, basis="quote_notional", rate="0.01", minimum_count=0),)
    bindings = tuple(spot(i, i + 1, 0, fees=fee, quantity_quantum="1") for i in range(3))
    orders = [(2, command(0, 0, 1, 6, price=10)),
        (3, command(1, 1, 1, 3, price=20)), (4, command(2, 2, 1, 1, price=30))]
    liquidity = (opportunity(0, 0, 1, 10, 10, 4), opportunity(1, 1, 1, 11, 20, 2))
    if not missing:
        third = opportunity(2, 2, 1, 12, 30, 1)
        if stale:
            third = replace(third, economic_at=0, available_at=0, received_at=0, maximum_age_ns=0)
        liquidity += (third,)
    if cancel:
        orders += [(30, OrderExecutionCommand(command_id=800_000 + i,
            order_id=100_000 * (i + 1), action="cancel")) for i in range(2)]
    return _request(bindings, liquidity, orders, cash=cash, currencies=4,
        fx=(price(1), price(10), price(20), price(30)), retention=retention)
