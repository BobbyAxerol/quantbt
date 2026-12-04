"""Long envelope on existing native request components, not a new engine."""
from dataclasses import replace
from decimal import Decimal, ROUND_FLOOR

from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_observations import FinancialObservationPlanV2
from quantbt.core.order_execution import OrderExecutionOpportunity
from quantbt.core.package_events import PackageRiskUpdate
from quantbt.core.package_execution import PackageExecutionBundle, PackageFinancial, PackagePlan
from quantbt.core.risk import RiskFrame

from .campaign164_calendar import DAY, SourceIndex, calendar
from .campaign164_facts import START, STOP, HOUR
from .pilot164_policy import LOT
from .pilot164_request import make_request, price, ticks, RULE_AGE, AGE


def make_long_request(facts, recipe, *, fee="0.0004", index=None, slots=None):
    index = SourceIndex(facts) if index is None else index
    slots = calendar() if slots is None else tuple(slots)
    if len(slots) != 103 or slots[0].entry != 1641171600000000000 or slots[-1].exit != 1703466000000000000:
        raise ValueError("exact registered 103-slot calendar required")
    # Reuse certified denomination, binding, fee and gross-risk definitions.
    template = make_request(facts, recipe, fee=fee)
    rows = index.rows
    fx = (price("1", START, age=RULE_AGE), price(rows[0][START][0], START))
    marks = (price(rows[1][START][0], START),)
    old_risk = template.order_bundle.initial_risk
    risk = replace(old_risk, frame=RiskFrame(START, 0, fx, marks),
        profiles=tuple(replace(p, effective_at=START, available_at=START) for p in old_risk.profiles))
    events, opportunities = [], []
    def event(kind, payload, at, **kw):
        identifier = len(events)+1
        events.append(CarryEvent(identifier, kind, tuple(payload), at, at, 1, identifier, received_at=at, **kw))
        return identifier
    for symbol, source in enumerate(rows):
        for opening, (_o, close) in source.items():
            at = opening+HOUR
            if START < at <= STOP:
                event("fx" if symbol == 0 else "mark", (1 if symbol == 0 else 0, AGE), at, reference=close)
    for at, rate in facts.funding:
        if START < at <= STOP:
            reference = rows[1].get(at//HOUR*HOUR-HOUR)
            if reference is None:
                raise ValueError("exact funding reference missing")
            identifier = event("funding_entitlement", (0, 0, 0), at, reference=reference[1])
            event("funding_payment", (identifier,), at, rate=rate)
    actions = sorted({s.entry for s in slots} | {s.exit for s in slots})
    risk_updates = []
    for at in actions:
        for symbol, source in enumerate(rows):
            if at not in source:
                raise ValueError("exact registered action open missing")
            opening = source[at][0]
            event("fx" if symbol == 0 else "mark", (1 if symbol == 0 else 0, AGE), at, reference=opening)
            lots = int((Decimal(2000)/(Decimal(opening)*LOT)).to_integral_value(rounding=ROUND_FLOOR))
            for side in (1, -1):
                identifier = 100_000+len(opportunities)
                opportunities.append(OrderExecutionOpportunity(event_id=identifier, source_id=2,
                    source_sequence=len(opportunities), economic_at=at, available_at=at, received_at=at,
                    liquidity_id=identifier, symbol=symbol, side=side, price_ticks=ticks(opening),
                    lots=lots, role="taker", maximum_age_ns=0))
        frame = RiskFrame(at, 0, (fx[0], price(rows[0][at][0], at)), (price(rows[1][at][0], at),))
        risk_updates.append(PackageRiskUpdate(event_id=800_001+len(risk_updates), source_id=4,
            source_sequence=len(risk_updates), economic_at=at, available_at=at, received_at=at,
            request=replace(risk, frame=frame)))
    package = None
    if recipe == "financed_carry":
        draw, repay = slots[0].entry, slots[-1].exit+1
        event("borrow_terms", (0, 0, 365*DAY, 0, 5000*100_000_000, 0, RULE_AGE), START,
            rate="0.05", law="nominal_apr")
        for at in range((draw//DAY+1)*DAY, repay, DAY):
            event("accrue", (0, 0, 0), at)
        def financial(identifier, kind, payload):
            return CarryEvent(identifier, kind, payload, 0, 0, 3, identifier, received_at=0)
        nodes = (PackageFinancial(node_id=1, event=financial(900_001, "borrow", (0, 0, 1000*100_000_000))),
            PackageFinancial(node_id=2, event=financial(900_002, "repay", (0, 0, 2000*100_000_000, 1, 1)),
                after=(1,), not_before=repay))
        plan = PackagePlan(package_id=1, profile_revision=1, account=0, starts_at=draw, deadline_at=repay+1,
            policy="sequential", nodes=nodes, maximum_steps=32, maximum_attempts=1)
        package = PackageExecutionBundle(plans=(plan,), risk_updates=tuple(risk_updates))
    events = tuple(replace(e, source_sequence=i+1) for i, e in enumerate(sorted(events, key=lambda e: (e.available_at, e.event_id))))
    profile = replace(template.order_bundle.profile, maximum_orders=512, maximum_reports_per_order=32)
    bundle = replace(template.order_bundle, profile=profile, opportunities=tuple(opportunities),
        initial_risk=risk, package_bundle=package, started_at=START, maximum_events=180_000,
        decision_times=tuple(sorted({s.decision for s in slots} | set(actions))))
    return replace(template, as_of=STOP, fx=fx, marks=marks, order_bundle=bundle,
        carry_bundle=CarryBundle(events=events, maximum_events=180_000),
        observation_plan=FinancialObservationPlanV2(opening_at=START, grid_times=tuple(range(START+DAY, STOP+1, DAY)),
            maximum_snapshots=200_000, maximum_cells=2_000_000, capture_events=True))
