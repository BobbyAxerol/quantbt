"""Typed opt-in modeled OHLC controller contract; no default promotion.

USD settlement of an ETHUSDT-reference index point is a research instrument,
not an observed ETH/USD quote or a USD/USDT peg. This module creates immutable
CarryEvents and checks cold structure only. Native owns fills, protection,
generated identifiers, reservations and the one shared financial account.
"""
from __future__ import annotations

from decimal import Decimal

from .order_bar_audit import (BarControllerAuditBudgetV2, CAPABILITY as AUDIT_CAPABILITY,
                             CONFIGURE as CONFIGURE_V2)

from .carry import CarryBundle, CarryEvent
from .order_execution import (
    OrderExecutionBundle, OrderExecutionInstrument, OrderExecutionProfile,
    _decimal, _integer, _I64_MIN, _I64_MAX,
)

CAPABILITY = "financial_ohlc_controller_v1"
CONFIGURE = "ta_bar_configure_v1"
OPEN = "ta_bar_open_v1"
RANGE = "ta_bar_range_v1"
CONFIGURE_KINDS = frozenset((CONFIGURE, CONFIGURE_V2))
KINDS = CONFIGURE_KINDS | frozenset((OPEN, RANGE))
HOUR_NS = 3_600_000_000_000
OPEN_DELAY_NS = 2_000_000
RANGE_DELAY_NS = 1_000_000
ACCOUNT, SYMBOL, INSTRUMENT, USD_CURRENCY = 0, 2, 1, 2
PRICE_SEMANTICS = "MODELED_USD_SETTLED_ETHUSDT_REFERENCE_INDEX_POINT_NOT_OBSERVED_ETH_USD"

__all__ = ["CAPABILITY", "AUDIT_CAPABILITY", "CONFIGURE", "CONFIGURE_V2", "CONFIGURE_KINDS",
           "OPEN", "RANGE", "BarControllerAuditBudgetV2", "controller_event", "configure_event",
           "open_event", "range_event", "validate_request", "required_capabilities"]


def _count(value, name, minimum=0):
    _integer(value, name, minimum, _I64_MAX)


def _payload(kind, payload):
    if type(kind) is not str or kind not in KINDS:
        raise ValueError("unsupported TA bar controller event kind")
    if type(payload) is not tuple or len(payload) != (6 if kind == CONFIGURE else 7):
        raise ValueError("controller payload must be a versioned immutable integer tuple")
    for index, value in enumerate(payload):
        _integer(value, f"payload[{index}]", _I64_MIN, _I64_MAX)
    _count(payload[0], "controller_id", 1)
    if kind in CONFIGURE_KINDS:
        _, account, symbol, instrument, budget, idbase = payload[:6]
        if kind == CONFIGURE_V2:
            BarControllerAuditBudgetV2(payload[6])
        if (account, symbol, instrument) != (ACCOUNT, SYMBOL, INSTRUMENT):
            raise ValueError("controller v1 fixes Packet B account=0, symbol=2, instrument=1")
        _count(budget, "budget_count", 1)
        _count(idbase, "idbase", 1)
        return
    _count(payload[1], "bar_id")
    _count(payload[2], "open_ticks", 1)
    _count(payload[-1], "finite_capacity_lots")
    if kind == OPEN:
        if payload[3] not in (-1, 0, 1):
            raise ValueError("signal_side must be -1, 0 or 1")
        if payload[3] == 0:
            if payload[4:6] != (0, 1):
                raise ValueError("neutral signal requires unused distance (0, 1)")
        else:
            _count(payload[4], "dist_num", 1)
            _count(payload[5], "dist_den", 1)
    else:
        opening, high, low, closing = payload[2:6]
        for name, value in (("high_ticks", high), ("low_ticks", low), ("close_ticks", closing)):
            _count(value, name, 1)
        if not low <= min(opening, closing) <= max(opening, closing) <= high:
            raise ValueError("inconsistent OHLC tick bounds")


def _validate_event(event):
    if type(event) is not CarryEvent:
        raise TypeError("controller inputs must be exact CarryEvent records")
    _payload(event.kind, event.payload)
    for name in ("event_id", "source_id"):
        _count(getattr(event, name), name, 1)
    _count(event.source_sequence, "source_sequence")
    for name in ("economic_at", "available_at", "received_at"):
        _integer(getattr(event, name), name, _I64_MIN, _I64_MAX)
    if not event.economic_at <= event.available_at == event.received_at:
        raise ValueError("controller clocks require economic <= available == received")
    if event.kind in CONFIGURE_KINDS and event.economic_at != event.available_at:
        raise ValueError("configure clocks require economic == available == received")
    for name in ("microstep", "revision"):
        _count(getattr(event, name), name)
        if getattr(event, name) != 0:
            raise ValueError("controller v1 requires zero microstep and revision")
    if type(event.fees) is not tuple or event.fees or type(event.causes) is not tuple or event.causes:
        raise ValueError("controller events have no supplied fees or causal overrides")
    for name, literal in (("rate", "0"), ("reference", "0"), ("law", "per_period")):
        if type(getattr(event, name)) is not str or getattr(event, name) != literal:
            raise ValueError(f"unused controller {name} must be literal {literal!r}")
    if event.kind not in CONFIGURE_KINDS:
        delay = OPEN_DELAY_NS if event.kind == OPEN else RANGE_DELAY_NS
        if event.economic_at % HOUR_NS or event.available_at != event.economic_at + delay:
            raise ValueError("hourly UTC controller clocks require open +2ms / completed range +1ms")
        start = event.economic_at if event.kind == OPEN else event.economic_at - HOUR_NS
        if event.payload[1] != start:
            raise ValueError("bar_id must be the Unix-nanosecond bar start, not a row ordinal")


def controller_event(kind, payload, *, event_id, source_id, source_sequence,
                     economic_at, available_at, received_at):
    """Lower exact numeric inputs with all source/publication clocks explicit.

    Payloads are configure(controller, account, symbol, instrument, budget_count,
    idbase), open(controller, bar_start_ns, open_ticks, side, dist_num, dist_den, capacity),
    range(controller, bar_start_ns, open_ticks, high_ticks, low_ticks, close_ticks, capacity).
    Capacity zero is a finite no-liquidity observation. Native validates the
    distance against actual entry/protection; no levels are calculated here.
    A neutral signal uses exactly (dist_num, dist_den) = (0, 1).
    """
    event = CarryEvent(event_id=event_id, kind=kind, payload=payload,
        economic_at=economic_at, available_at=available_at, received_at=received_at,
        source_id=source_id, source_sequence=source_sequence)
    _validate_event(event)
    return event


def configure_event(*, controller_id, budget_count, idbase, account=ACCOUNT,
                    symbol=SYMBOL, instrument=INSTRUMENT, audit_budget=None, **identity):
    payload = (controller_id, account, symbol, instrument, budget_count, idbase)
    if audit_budget is None:
        return controller_event(CONFIGURE, payload, **identity)
    if (type(audit_budget) is not BarControllerAuditBudgetV2
            or type(audit_budget.schema_version) is not int or audit_budget.schema_version != 2):
        raise TypeError("audit_budget must be exact BarControllerAuditBudgetV2 or None")
    return controller_event(CONFIGURE_V2, payload + (audit_budget.maximum_rows,), **identity)


def open_event(*, controller_id, bar_id, open_ticks, signal_side, dist_num, dist_den,
               finite_capacity_lots, **identity):
    return controller_event(OPEN, (controller_id, bar_id, open_ticks, signal_side, dist_num, dist_den,
                                 finite_capacity_lots), **identity)


def range_event(*, controller_id, bar_id, open_ticks, high_ticks, low_ticks, close_ticks,
                finite_capacity_lots, **identity):
    return controller_event(RANGE, (controller_id, bar_id, open_ticks, high_ticks, low_ticks, close_ticks,
                                  finite_capacity_lots), **identity)


def _unit(value, expected, name):
    _decimal(value, name, positive=True)
    if Decimal(value.strip().replace("_", "")) != Decimal(expected):
        raise ValueError("controller modeled unit mismatch: " + name)


def _binding(request):
    from .financial_replay import FinancialCurrency, FinancialInstrument, FinancialPrice
    from .order_risk_observations import OrderRiskObservationPlan
    from .risk import RiskFrame, RiskProfile, RiskRequest

    if request.admission != "model_proposal" or type(request.admission) is not str:
        raise ValueError("controller requires ordinary modeled order admission")
    if request.product_bundle is not None:
        raise ValueError("controller v1 does not support product-managed requests")
    if (type(request.accounts) is not tuple or any(type(a) is not int for a in request.accounts)
            or ACCOUNT not in request.accounts):
        raise ValueError("controller account must be declared")
    if type(request.currencies) is not tuple or len(request.currencies) <= USD_CURRENCY:
        raise ValueError("Packet B modeled USD currency 2 must be declared")
    currency = request.currencies[USD_CURRENCY]
    if type(currency) is not FinancialCurrency or currency.rounding != "half_even":
        raise ValueError("controller requires declared half-even modeled USD units")
    _unit(currency.quantum, "0.00000001", "USD currency quantum")
    for row in request.currencies:
        if type(row) is not FinancialCurrency:
            raise TypeError("controller requires typed financial currencies")
        _count(row.principal_limit, "principal_limit")
        if row.principal_limit != 0:
            raise ValueError("controller requires no-borrow currency limits")
    if type(request.opening_balances) is not tuple or type(request.opening_positions) is not tuple:
        raise TypeError("controller opening state must be immutable")
    for row in request.opening_balances:
        if type(row) is not tuple or len(row) != 3 or type(row[2]) is not tuple or len(row[2]) != 7:
            raise ValueError("invalid opening balance schema")
        for count in row[2][3:5]:
            _count(count, "opening principal/interest")
            if count != 0:
                raise ValueError("controller cannot start with principal or interest debt")
    for row in request.opening_positions:
        if type(row) is not tuple or len(row) != 5:
            raise ValueError("invalid opening position schema")
        if row[:2] == (ACCOUNT, INSTRUMENT):
            _integer(row[2], "opening TA lots", _I64_MIN, _I64_MAX)
            if row[2] != 0:
                raise ValueError("controller TA instrument must initially be flat")
    if type(request.instruments) is not tuple or len(request.instruments) <= INSTRUMENT:
        raise ValueError("controller financial instrument 1 must be declared")
    instrument = request.instruments[INSTRUMENT]
    if (type(instrument) is not FinancialInstrument or type(instrument.settlement) is not int
            or instrument.settlement != USD_CURRENCY or instrument.product != "linear"
            or instrument.price_domain != "positive"):
        raise ValueError("controller requires a positive linear instrument settled in modeled USD currency 2")
    _unit(instrument.quantity_quantum, "0.001", "financial quantity quantum")
    _unit(instrument.multiplier, "1", "linear multiplier")
    orders = request.order_bundle
    if type(orders) is not OrderExecutionBundle or type(orders.profile) is not OrderExecutionProfile:
        raise TypeError("controller requires the ordinary typed order bundle/profile")
    if type(orders.schema_version) is not int or orders.schema_version != 1:
        raise ValueError("controller requires order schema version 1")
    _integer(orders.started_at, "order started_at", _I64_MIN, _I64_MAX)
    risk = orders.initial_risk
    if type(risk) is not RiskRequest or type(risk.frame) is not RiskFrame:
        raise TypeError("controller requires typed initial native gross risk")
    if type(risk.schema_version) is not int or risk.schema_version != 1:
        raise ValueError("controller requires initial risk schema version 1")
    _integer(risk.frame.as_of, "initial risk as_of", _I64_MIN, _I64_MAX)
    if risk.frame.as_of != orders.started_at:
        raise ValueError("initial risk frontier must equal order setup")
    if (type(risk.profiles) is not tuple or not risk.profiles
            or any(type(row) is not RiskProfile or type(row.method) is not str or row.method != "gross"
                for row in risk.profiles)
            or not any(row.account == ACCOUNT for row in risk.profiles)):
        raise ValueError("controller requires initial gross risk for its account")
    plan = orders.risk_observation_plan
    if type(plan) is not OrderRiskObservationPlan:
        raise TypeError("controller requires exact OrderRiskObservationPlan")
    if (type(plan.schema_version) is not int or plan.schema_version != 1
            or type(plan.source) is not str or plan.source != "committed_carry_prices_v1"):
        raise ValueError("controller requires committed carry price observations v1")
    plan.validate_bundle(orders)
    if (type(risk.frame.marks) is not tuple or len(risk.frame.marks) <= INSTRUMENT
            or type(risk.frame.marks[INSTRUMENT]) is not FinancialPrice):
        raise ValueError("controller requires initial TA mark age policy")
    _count(risk.frame.marks[INSTRUMENT].maximum_age_ns, "initial TA mark maximum_age_ns", 1)
    for name in ("submit_latency_ns", "cancel_latency_ns", "amend_latency_ns", "feedback_latency_ns"):
        _count(getattr(orders.profile, name), name)
        if getattr(orders.profile, name) != 0:
            raise ValueError("controller v1 requires zero-latency ordinary orders")
    if type(orders.recorded_reports) is not tuple or orders.recorded_reports:
        raise ValueError("controller cannot mix recorded reports")
    if any(getattr(orders, name) is not None for name in (
            "liquidity_bundle", "algorithm_bundle", "package_bundle", "business_response_plan")):
        raise ValueError("controller cannot mix liquidity/algorithm/package/recorded-response modes")
    if type(orders.instruments) is not tuple or any(type(row) is not OrderExecutionInstrument for row in orders.instruments):
        raise TypeError("controller requires immutable typed order instrument definitions")
    matches = [row for row in orders.instruments if row.symbol == SYMBOL or row.instrument == INSTRUMENT]
    if (len(matches) != 1 or matches[0].symbol != SYMBOL or matches[0].instrument != INSTRUMENT
            or matches[0].kind != "position" or matches[0].base is not None or matches[0].quote is not None):
        raise ValueError("controller requires one exclusive symbol 2 / instrument 1 position binding")
    _count(matches[0].symbol, "order symbol")
    _count(matches[0].instrument, "order instrument")
    _unit(matches[0].price_quantum, "0.01", "order price quantum")
    _unit(matches[0].quantity_quantum, "0.001", "order quantity quantum")
    for row in orders.scheduled_commands:
        if row.command.action == "place" and row.command.symbol == SYMBOL:
            raise ValueError("controller symbol is exclusive; no externally scheduled entry")
    if any(row.symbol == SYMBOL for row in orders.opportunities):
        raise ValueError("controller symbol cannot mix ordinary price opportunities")
    if any(row.binding.symbol == SYMBOL or row.binding.instrument == INSTRUMENT for row in orders.definition_events):
        raise ValueError("controller definition is fixed for the admitted run")
    for operation in request.operations:
        if operation.kind == "position_fill" and len(operation.payload) >= 2 and operation.payload[1] == INSTRUMENT:
            raise ValueError("controller instrument cannot mix supplied position fills")
    return orders


def validate_request(request) -> bool:
    """Return the capability need, preserving non-controller legacy requests.

    A configured-only prefix or final open without a completed range is valid.
    Bars otherwise form a continuous hourly tape in publication order. Other
    carry/funding events are neither retimed, sorted nor financially inspected.
    Native must still reject unsupported wheels and validate execution ownership.
    """
    bundle = getattr(request, "carry_bundle", None)
    if bundle is None:
        return False
    if type(bundle.events) not in (tuple, list):
        raise TypeError("reiterable carry events required for controller discovery")
    events = []
    for event in bundle.events:
        if type(getattr(event, "kind", None)) is not str:
            raise TypeError("carry kind must be an exact string")
        if event.kind.startswith("ta_bar"):
            _validate_event(event)
            events.append(event)
    if not events:
        return False
    from .financial_replay import FinancialReplayRequest

    if type(request) is not FinancialReplayRequest or type(bundle) is not CarryBundle or type(bundle.events) is not tuple:
        raise TypeError("controller requests require exact immutable financial/carry records")
    if type(request.schema_version) is not int or request.schema_version != 1 or type(bundle.schema_version) is not int or bundle.schema_version != 1:
        raise ValueError("controller requires financial/carry schema version 1")
    _count(bundle.maximum_events, "maximum_events", 1)
    if len(bundle.events) > bundle.maximum_events:
        raise ValueError("carry events exceed the declared bound")
    _integer(request.as_of, "as_of", _I64_MIN, _I64_MAX)
    orders = _binding(request)
    if events[0].kind not in CONFIGURE_KINDS or sum(event.kind in CONFIGURE_KINDS for event in events) != 1:
        raise ValueError("exactly one configure must precede all controller bars")
    config = events[0]
    if orders.started_at >= config.available_at:
        raise ValueError("controller configuration must be strictly after order setup")
    feature_ids, feature_sources = set(), set()
    for event in events:
        identity = (event.source_id, event.source_sequence)
        if event.event_id in feature_ids or identity in feature_sources:
            raise ValueError("controller event/source identities must be unique")
        feature_ids.add(event.event_id)
        feature_sources.add(identity)
    for event in bundle.events:
        if not event.kind.startswith("ta_bar") and (event.event_id in feature_ids
                or (event.source_id, event.source_sequence) in feature_sources):
            raise ValueError("controller event/source identity collides with ordinary carry input")
    previous, pending, last_at, sequences = None, None, config.received_at, {}
    for event in events:
        if event.available_at > request.as_of:
            raise ValueError("controller publication exceeds request as_of")
        prior_sequence = sequences.get(event.source_id)
        if prior_sequence is not None and event.source_sequence <= prior_sequence:
            raise ValueError("controller source sequence must increase in publication order")
        sequences[event.source_id] = event.source_sequence
        if event is config:
            continue
        if event.payload[0] != config.payload[0] or event.received_at <= last_at:
            raise ValueError("controller identity and strict publication order required")
        last_at = event.received_at
        if event.kind == OPEN:
            if pending is not None:
                raise ValueError("previous open requires its completed range before the next open")
            if config.received_at >= event.available_at or config.economic_at > event.economic_at:
                raise ValueError("configuration must be known before the first permitted open")
            if previous is not None and (event.payload[1] != previous.payload[1] + HOUR_NS
                    or event.economic_at != previous.economic_at + HOUR_NS):
                raise ValueError("bar IDs and hourly economic intervals must be continuous and non-overlapping")
            previous = pending = event
        else:
            if (pending is None or event.payload[1] != pending.payload[1]
                    or event.payload[2] != pending.payload[2]
                    or event.economic_at != pending.economic_at + HOUR_NS):
                raise ValueError("range must match its open identity, ticks and one-hour interval")
            pending = None
    return True


def required_capabilities(request):
    if not validate_request(request):
        return ()
    extended = any(event.kind == CONFIGURE_V2 for event in request.carry_bundle.events)
    return (CAPABILITY, AUDIT_CAPABILITY) if extended else (CAPABILITY,)
