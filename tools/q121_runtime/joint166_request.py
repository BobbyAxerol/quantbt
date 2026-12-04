"""Source-only composition of the five Packet B single-account requests.

The caller supplies qualified carry facts, TA inputs and USDT-per-USD prices.
This module neither authenticates market data nor executes account arithmetic.
Supported finite order ceilings are uniform across all five pilot arms, not
economic parameters or long-run admission. Native capacity guards remain
authoritative. A measured pilot and actual full-tape forecast are required
before the unchanged 730D target can launch; no account reset, shortened
horizon, removed event or omitted audit is authorized by this builder.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import math

from quantbt.core import order_bar_controller as bar
from quantbt.core.carry import CarryEvent
from quantbt.core.financial_observations import FinancialObservationPlanV2
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialPrice, FinancialReplayRequest,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import (
    OrderExecutionFee, OrderExecutionInstrument, _event, _integer,
)
from quantbt.core.risk import CollateralTier

from .apf166_funding import CASES, JointCase, funding_events

__all__ = ["JointSourceCounts", "build_joint_request", "source_preflight"]

USD, TA_SYMBOL, TA_INSTRUMENT, TA_ID_BASE = 2, 2, 1, 2_000_000
CONFIGURE_V2 = bar.CONFIGURE_V2
MAXIMUM_ORDERS, MAXIMUM_REPORTS_PER_ORDER = 4096, 128
MAXIMUM_EVENTS, MAXIMUM_OPERATIONS = 750_000, 262_144
MAXIMUM_SNAPSHOTS, MAXIMUM_CELLS = 200_000, 2_000_000
FX_MAXIMUM_AGE_NS = 2 * bar.HOUR_NS
CAPACITY_REASON = ("Uniform supported pilot storage caps; native guards remain authoritative; "
                   "measured pilot/full-tape forecast required before unchanged 730D launch")
# The order-enabled native transport reserves setup/generated event IDs and
# order financial reservation IDs separately (order_request/guards.rs).
_EXTERNAL_EVENT_HIGH, _RESERVATION_HIGH = (1 << 56) - 1, (1 << 61) - 1
_OPENING = ((0, 0, (20_000 * 10**8, 0, 0, 0, 0, 0, 0)),)
_CARRY_KINDS = frozenset(("fx", "fx_invalidate", "mark", "funding_estimate",
                          "funding_entitlement", "funding_payment", "funding_correction"))
_DEBT_OPERATIONS = frozenset(("borrow", "repay", "accrue_interest", "capitalize_interest",
                              "pay_interest", "accrue_payable", "settle_payable", "capital"))


@dataclass(frozen=True, slots=True)
class JointSourceCounts:
    """Input census and declared ceilings, not measured work or output bounds."""

    base_carry_events: int
    conversion_events: int
    usd_fx_events: int
    ta_configurations: int
    ta_opens: int
    ta_ranges: int
    carry_events: int
    combined_input_events: int
    financial_operations: int
    order_opportunities: int
    scheduled_commands: int
    decision_times: int
    fee_profiles: int
    definition_events: int
    observation_grid_points: int
    controller_audit_rows_upper: int
    controller_audit_capacity: int
    maximum_orders: int = MAXIMUM_ORDERS
    maximum_reports_per_order: int = MAXIMUM_REPORTS_PER_ORDER
    maximum_reports_total: int = MAXIMUM_ORDERS * MAXIMUM_REPORTS_PER_ORDER
    maximum_events: int = MAXIMUM_EVENTS
    maximum_operations: int = MAXIMUM_OPERATIONS
    maximum_snapshots: int = MAXIMUM_SNAPSHOTS
    maximum_cells: int = MAXIMUM_CELLS
    capacity_reason: str = CAPACITY_REASON


def _positive_text(value: str, name: str) -> Decimal:
    if type(value) is not str or not 0 < len(value) <= 128:
        raise ValueError(name + " requires bounded exact decimal text")
    try:
        number = Decimal(value)
    except InvalidOperation as error:
        raise ValueError(name + " requires a positive finite decimal") from error
    if not number.is_finite() or number <= 0 or abs(number.as_tuple().exponent) > 128:
        raise ValueError(name + " requires a positive finite decimal")
    return number


def _initial_price(value: FinancialPrice, opening: int, name: str) -> None:
    if type(value) is not FinancialPrice or type(value.value) not in (int, float):
        raise TypeError(name + " requires an exact typed FinancialPrice")
    if not math.isfinite(value.value) or value.value <= 0:
        raise ValueError(name + " must be positive and finite")
    for field in ("economic_at", "available_at", "revision", "maximum_age_ns"):
        if type(getattr(value, field)) is not int:
            raise TypeError(name + " requires exact integer clocks/revision/age")
    _integer(value.revision, name + ".revision")
    if (not -(2**63) <= value.economic_at <= value.available_at <= opening < 2**63
            or not 0 < value.maximum_age_ns < 2**63
            or opening - value.economic_at > value.maximum_age_ns):
        raise ValueError(name + " is future, stale or has invalid clocks/age")


def _validate_operations(operations: tuple, depth: int = 0) -> None:
    if depth > 1:
        raise ValueError("nested financial correction is unsupported by native transport")
    for operation in operations:
        payload, kind = operation.payload, operation.kind
        for field in ("operation_id", "source_event_id", "causation_id"):
            value = getattr(operation, field)
            if value is not None:
                _integer(value, field, high=_EXTERNAL_EVENT_HIGH)
        for fee in operation.fees:
            _integer(fee[2], "financial fee source_id", high=(1 << 63) - 1)
        if operation.reservation_id is not None:
            _integer(operation.reservation_id, "reservation_id", high=_RESERVATION_HIGH)
        if kind in ("reserve", "release") and payload:
            index = 1 if kind == "reserve" else 0
            if len(payload) > index:
                _integer(payload[index], "reservation_id", high=_RESERVATION_HIGH)
        if kind == "correction" and payload:
            _integer(payload[0], "correction target", high=_EXTERNAL_EVENT_HIGH)
        if operation.kind in _DEBT_OPERATIONS:
            raise ValueError("joint account forbids debt, borrowing or external capital operations")
        if any(row[0] not in (0, 1) for row in (*operation.fees, *operation.resources)):
            raise ValueError("base operation crosses the original carry currencies")
        if kind in ("accrue_receivable", "settle_receivable", "lock", "unlock",
                    "funding_cashflow", "income_cashflow"):
            valid = len(payload) == 3 and payload[0] == 0 and payload[1] in (0, 1)
        elif kind == "position_fill":
            valid = len(payload) == 3 and payload[:2] == (0, 0)
        elif kind == "spot_fill":
            valid = len(payload) == 4 and payload[:3] == (0, 1, 0)
        elif kind == "fee":
            valid = payload == (0,)
        elif kind == "reserve":
            valid = len(payload) == 4 and payload[0] == 0
        elif kind in ("release", "correction"):
            valid = len(payload) == 1
        else:
            valid = False
        if not valid:
            raise ValueError("base operation crosses carry account/currency/instrument scope")
        if operation.replacement is not None:
            _validate_operations((operation.replacement,), depth + 1)


def _validate_base(carry: FinancialReplayRequest, case: JointCase) -> None:
    if type(carry) is not FinancialReplayRequest or type(case) is not JointCase:
        raise TypeError("exact FinancialReplayRequest and JointCase required")
    if type(case.name) is not str or case.name not in CASES:
        raise ValueError("unsupported joint arm")
    case.__post_init__()
    case.quote.__post_init__()
    FinancialExecutionRequestV1(financial=carry).validate_components()
    if (carry.accounts != (0,) or carry.reporting_currency != 0
            or carry.opening_balances != _OPENING or carry.opening_positions
            or carry.opening_reservations or carry.opening_transfer_claims):
        raise ValueError("joint opening must be one 20000USDT/zeroUSD account without debt or claims")
    if carry.admission != "model_proposal" or carry.retention not in ("score", "compact", "audit"):
        raise ValueError("ordinary modeled admission and explicit retention required")
    if carry.product_bundle is not None or carry.risk_request is not None:
        raise ValueError("joint builder does not support product modes or final risk requests")
    if (len(carry.currencies) != 2 or len(carry.fx) != 2 or len(carry.marks) != 1
            or len(carry.instruments) != 1):
        raise ValueError("base must bind USDT0/ETH1 and only the USDT-settled instrument0")
    for currency in carry.currencies:
        if (currency.rounding != "half_even" or currency.principal_limit != 0
                or _positive_text(currency.quantum, "base currency quantum") != Decimal("1e-8")):
            raise ValueError("base currencies require 1e-8 units, half-even and no borrow")
    instrument = carry.instruments[0]
    if (instrument.settlement != 0 or instrument.product != "linear" or instrument.price_domain != "positive"
            or _positive_text(instrument.quantity_quantum, "carry quantity") != Decimal(".001")
            or _positive_text(instrument.multiplier, "carry multiplier") != 1):
        raise ValueError("base carry instrument must retain its USDT linear .001/multiplier1 units")
    orders, observation, bundle = carry.order_bundle, carry.observation_plan, carry.carry_bundle
    if orders is None or observation is None or bundle is None:
        raise ValueError("qualified carry orders, observations and carry events required")
    if orders.started_at != case.opening_at_ns or observation.opening_at != case.opening_at_ns:
        raise ValueError("carry and joint case opening clocks differ")
    observation.validate_horizon(carry.as_of)
    if orders.recorded_reports or any(getattr(orders, name) is not None for name in (
            "liquidity_bundle", "algorithm_bundle", "package_bundle", "business_response_plan")):
        raise ValueError("joint builder requires ordinary carry orders, not alternate execution modes")
    bindings = orders.instruments
    if (len(bindings) != 2 or (bindings[0].symbol, bindings[0].kind, bindings[0].base,
            bindings[0].quote, bindings[0].instrument) != (0, "spot", 1, 0, None)
            or (bindings[1].symbol, bindings[1].kind, bindings[1].instrument) != (1, "position", 0)):
        raise ValueError("exclusive base carry bindings must be spot0 and perp1/instrument0")
    for binding in bindings:
        if (_positive_text(binding.price_quantum, "carry price grid") != Decimal(".01")
                or _positive_text(binding.quantity_quantum, "carry lot grid") != Decimal(".001")
                or any(fee.currency not in (0, 1) for fee in (*binding.maker_fees, *binding.taker_fees))):
            raise ValueError("carry order units/fees must retain the original currency scope")
    if any(row.symbol not in (0, 1) for row in orders.opportunities):
        raise ValueError("base liquidity crosses carry ownership")
    if any(row.command.action == "place" and (row.command.account != 0 or row.command.symbol not in (0, 1))
           for row in orders.scheduled_commands):
        raise ValueError("base command crosses carry ownership")
    if any(row.binding.symbol not in (0, 1) or row.binding.instrument not in (None, 0)
           for row in orders.definition_events):
        raise ValueError("base definition crosses carry ownership")
    if any(row.currency not in (0, 1) or row.account != 0 for row in orders.fee_profiles):
        raise ValueError("base fee profile crosses carry currencies/account")
    if any(event.kind not in _CARRY_KINDS for event in bundle.events):
        raise ValueError("base carry contains a non-funding, non-price lifecycle or existing controller")
    for event in bundle.events:
        if (any(fee[0] not in (0, 1) for fee in event.fees)
                or event.kind in ("fx", "fx_invalidate") and event.payload[:1] not in ((0,), (1,))
                or event.kind == "mark" and event.payload[:1] != (0,)
                or event.kind in ("funding_estimate", "funding_entitlement") and event.payload[:2] != (0, 0)):
            raise ValueError("base carry event crosses original account/currency/instrument scope")
    _validate_operations(carry.operations)
    if carry.fx[0] is None or carry.fx[0].value != 1:
        raise ValueError("base risk/reporting numeraire must be USDT, not a USD peg")
    _validate_risk(carry)


def _validate_risk(carry: FinancialReplayRequest) -> None:
    orders, risk = carry.order_bundle, carry.order_bundle.initial_risk
    if risk is None or orders.risk_observation_plan is None:
        raise ValueError("joint builder requires committed-price gross initial risk")
    orders.risk_observation_plan.validate_bundle(orders)
    if (risk.frame.risk_currency != 0 or risk.frame.as_of != orders.started_at
            or risk.frame.fx != carry.fx or risk.frame.marks != carry.marks
            or len(risk.profiles) != 1 or risk.profiles[0].account != 0
            or risk.profiles[0].method != "gross"):
        raise ValueError("initial risk must preserve the one-account USDT gross frame")
    schedules = risk.profiles[0].collateral
    if len(schedules) != 2 or {row.currency for row in schedules} != {0, 1}:
        raise ValueError("base collateral must declare only USDT0/ETH1 once each")
    if any(getattr(orders.profile, name) for name in (
            "submit_latency_ns", "cancel_latency_ns", "amend_latency_ns", "feedback_latency_ns")):
        raise ValueError("joint native controller requires zero-latency ordinary orders")
    for name in ("haircuts", "locked_collateral"):
        if len(getattr(carry, name)) not in (0, 2):
            raise ValueError("base " + name + " must be absent or cover exactly USDT0/ETH1")


def _validate_added(carry, case, ta_events, initial_ta_mark, initial_usd_fx, usd_fx_events):
    if type(ta_events) is not tuple or type(usd_fx_events) is not tuple:
        raise TypeError("TA and USD FX inputs must be immutable tuples")
    _initial_price(initial_ta_mark, case.opening_at_ns, "initial TA index mark")
    _initial_price(initial_usd_fx, case.opening_at_ns, "initial USDT-per-USD FX")
    quote = case.quote
    _positive_text(quote.usd_per_usdt, "funding quote")
    # Only check the caller's declared direction. Never create an FX price or
    # executable conversion from a reporting price, and never refresh its clock.
    if (initial_usd_fx.value != float(1 / Fraction(quote.usd_per_usdt))
            or (initial_usd_fx.economic_at, initial_usd_fx.available_at)
            != (quote.economic_at_ns, quote.available_at_ns)
            or initial_usd_fx.maximum_age_ns > FX_MAXIMUM_AGE_NS):
        raise ValueError("caller FX must be USDT per USD with the qualified quote clocks/age")
    for event in usd_fx_events:
        if (type(event) is not CarryEvent or event.kind != "fx" or type(event.payload) is not tuple
                or len(event.payload) != 2 or type(event.payload[0]) is not int or event.payload[0] != USD
                or type(event.payload[1]) is not int or not 0 < event.payload[1] <= FX_MAXIMUM_AGE_NS):
            raise ValueError("USD FX events must explicitly price currency2 in USDT per USD")
        _positive_text(event.reference, "USD FX reference")
        if (type(event.rate) is not str or event.rate != "0" or event.law != "per_period"
                or type(event.fees) is not tuple or event.fees or type(event.causes) is not tuple
                or any(type(cause) is not int for cause in event.causes)):
            raise ValueError("USD FX observations cannot create cash, rates or fees")
    configs = [event for event in ta_events if type(event) is CarryEvent
               and event.kind in (bar.CONFIGURE, CONFIGURE_V2)]
    if not case.entry_caps["ta_usd"]:
        if ta_events:
            raise ValueError("P0/Pcash must not contain TA policy or controller events")
        return 0
    if not ta_events or len(configs) != 1 or ta_events[0] is not configs[0]:
        raise ValueError("Pnew requires exactly one leading native TA configure event")
    config = configs[0]
    capacity = 16_384
    for event in ta_events:
        bar._validate_event(event)
        if event.kind == CONFIGURE_V2:
            capacity = event.payload[6]
    if (config.payload[1:6] != (0, TA_SYMBOL, TA_INSTRUMENT,
            case.entry_caps["ta_usd"] * 10**8, TA_ID_BASE)
            or config.available_at <= case.opening_at_ns + 4_000_000):
        raise ValueError("native TA account/symbol/budget/namespace or post-payment setup mismatch")
    return capacity


def _merge_inputs(carry, added):
    """Reject aliases before appending; scheduler ordering remains native-owned."""
    orders, event_ids, sources = carry.order_bundle, set(), set()
    all_events = (*carry.carry_bundle.events, *orders.scheduled_commands,
                  *orders.opportunities, *orders.definition_events, *added)
    for event in all_events:
        # Same external event/source/sequence/clock/microstep contract as the
        # typed order inputs, including event zero and source IDs below 2^63.
        _event(event)
        if type(event) is CarryEvent:
            _integer(event.revision, "carry revision", high=(1 << 32) - 1)
            for cause in event.causes:
                _integer(cause, "carry cause", high=_EXTERNAL_EVENT_HIGH)
            for fee in event.fees:
                _integer(fee[2], "carry fee source_id", high=(1 << 63) - 1)
        if event.received_at > carry.as_of:
            raise ValueError("merged event has invalid/future clocks")
        if event.available_at < orders.started_at:
            raise ValueError("merged event publication precedes account setup")
        if event.microstep > min(orders.max_microstep, carry.carry_bundle.max_microstep):
            raise ValueError("merged event exceeds native combined max_microstep")
        source = (event.source_id, event.source_sequence)
        if event.event_id in event_ids or source in sources:
            raise ValueError("event ID or source identity collision before joint merge")
        event_ids.add(event.event_id)
        sources.add(source)
    operation_ids = set()
    for operation in carry.operations:
        if operation.operation_id in event_ids or operation.operation_id in operation_ids:
            raise ValueError("financial operation ID collides with merged event identity")
        operation_ids.add(operation.operation_id)
    added_ids = {event.event_id for event in added}
    if any(operation.source_event_id in added_ids for operation in carry.operations):
        raise ValueError("base financial source identity collides with added event")
    for row in orders.scheduled_commands:
        if any(value is not None and TA_ID_BASE <= value < TA_ID_BASE + MAXIMUM_ORDERS
               for value in (row.command.command_id, row.command.order_id)):
            raise ValueError("base command collides with exclusive native TA namespace")
        if row.command.action == "place" and any(
                event.kind in (bar.CONFIGURE, CONFIGURE_V2) and row.command.task_id == event.payload[0]
                for event in added):
            raise ValueError("base command task collides with native TA controller identity")
    if any(TA_ID_BASE <= row.liquidity_id < TA_ID_BASE + MAXIMUM_ORDERS for row in orders.opportunities):
        raise ValueError("base liquidity ID collides with exclusive native TA namespace")
    return (*carry.carry_bundle.events, *added)


def _prepare(carry, case, ta_events, initial_ta_mark, initial_usd_fx, usd_fx_events):
    _validate_base(carry, case)
    audit_capacity = _validate_added(carry, case, ta_events, initial_ta_mark, initial_usd_fx, usd_fx_events)
    conversion = funding_events(case)
    events = _merge_inputs(carry, (*conversion, *usd_fx_events, *ta_events))
    opens = sum(row.kind == bar.OPEN for row in ta_events)
    ranges = sum(row.kind == bar.RANGE for row in ta_events)
    orders = carry.order_bundle
    # Exact initial input count for this supported profile, including setup,
    # committed-risk setup and fee-profile setup nodes. Generated work is not
    # inferred here; native still enforces the total event/operation capacities.
    order_inputs = (2 + len(orders.opportunities) + len(orders.scheduled_commands)
                    + len(orders.decision_times) + len(orders.fee_profiles) + len(orders.definition_events))
    combined_inputs = len(events) + len(carry.operations) + order_inputs
    counts = JointSourceCounts(len(carry.carry_bundle.events), len(conversion), len(usd_fx_events),
        int(bool(ta_events)), opens, ranges, len(events), combined_inputs, len(carry.operations),
        len(carry.order_bundle.opportunities), len(carry.order_bundle.scheduled_commands),
        len(carry.order_bundle.decision_times), len(carry.order_bundle.fee_profiles),
        len(carry.order_bundle.definition_events), len(carry.observation_plan.grid_times),
        5 * opens + 2 * ranges, audit_capacity)
    if combined_inputs > MAXIMUM_EVENTS or len(carry.operations) > MAXIMUM_OPERATIONS:
        raise ValueError("joint inputs exceed the uniform finite event/operation capacity")
    if counts.controller_audit_rows_upper > audit_capacity:
        raise ValueError("controller audit storage cannot cover the source row upper bound")
    FinancialObservationPlanV2(opening_at=case.opening_at_ns,
        grid_times=carry.observation_plan.grid_times, capture_events=True).validate_horizon(carry.as_of)
    return events, counts


def source_preflight(carry: FinancialReplayRequest, case: JointCase, *, ta_events: tuple[CarryEvent, ...],
                     initial_ta_mark: FinancialPrice, initial_usd_fx: FinancialPrice,
                     usd_fx_events: tuple[CarryEvent, ...]) -> JointSourceCounts:
    """Validate the compositional scope and expose counts before runtime admission.

    The uniform 4096-order/128-report caps are supported pilot ceilings, not
    proof that the full 730D tape fits. Measure the pilot and forecast actual
    orders, reports, generated events, observations and full output before a
    long launch. Native limits remain authoritative; no automatic growth or
    account reset is permitted. V2 still requires exact-wheel qualification.
    """
    return _prepare(carry, case, ta_events, initial_ta_mark, initial_usd_fx, usd_fx_events)[1]


def build_joint_request(carry: FinancialReplayRequest, case: JointCase, *, ta_events: tuple[CarryEvent, ...],
                        initial_ta_mark: FinancialPrice, initial_usd_fx: FinancialPrice,
                        usd_fx_events: tuple[CarryEvent, ...]) -> FinancialExecutionRequestV1:
    """Append typed inputs only; all fills, money, funding and risk stay native.

    Configure V1/V2 inputs are preserved exactly. The supported order storage
    caps are uniform across pilot arms. They do not prove full-tape capacity;
    measured pilot/730D forecast and native guards remain mandatory. No account,
    policy, archive, optimizer or provider is invoked or reset.
    """
    events, _ = _prepare(carry, case, ta_events, initial_ta_mark, initial_usd_fx, usd_fx_events)
    orders, risk = carry.order_bundle, carry.order_bundle.initial_risk
    profile = risk.profiles[0]
    usdt_schedule = next(row for row in profile.collateral if row.currency == 0)
    extended_risk = replace(risk, frame=replace(risk.frame,
        fx=(*risk.frame.fx, initial_usd_fx), marks=(*risk.frame.marks, initial_ta_mark)),
        profiles=(replace(profile, collateral=(*profile.collateral,
            replace(usdt_schedule, currency=USD, tiers=(CollateralTier(None, 1.0),)))),))
    fee = OrderExecutionFee(currency=USD, basis="quote_notional", rate="0.0004", minimum_count=0)
    ta_binding = OrderExecutionInstrument(symbol=TA_SYMBOL, instrument=TA_INSTRUMENT,
        definition_revision=121166, kind="position", price_quantum="0.01", quantity_quantum="0.001",
        minimum_lots=1, maximum_lots=1_000_000, minimum_quote_notional_count=0,
        lower_price_ticks=1, maker_fees=(fee,), taker_fees=(fee,))
    # Use the existing typed capacity contract, not a speculative expansion.
    execution_profile = replace(orders.profile, maximum_orders=MAXIMUM_ORDERS,
                                maximum_reports_per_order=MAXIMUM_REPORTS_PER_ORDER)
    financial = replace(carry, currencies=(*carry.currencies, FinancialCurrency("0.00000001")),
        fx=(*carry.fx, initial_usd_fx), marks=(*carry.marks, initial_ta_mark),
        instruments=(*carry.instruments, FinancialInstrument(USD, "0.001", "1")),
        haircuts=(*carry.haircuts, 1.0) if carry.haircuts else (),
        locked_collateral=(*carry.locked_collateral, False) if carry.locked_collateral else (),
        order_bundle=replace(orders, profile=execution_profile, initial_risk=extended_risk,
            instruments=(*orders.instruments, ta_binding), maximum_events=MAXIMUM_EVENTS),
        carry_bundle=replace(carry.carry_bundle, events=events, maximum_events=MAXIMUM_EVENTS),
        maximum_operations=MAXIMUM_OPERATIONS,
        observation_plan=FinancialObservationPlanV2(opening_at=carry.observation_plan.opening_at,
            grid_times=carry.observation_plan.grid_times, capture_events=True,
            maximum_snapshots=MAXIMUM_SNAPSHOTS, maximum_cells=MAXIMUM_CELLS))
    envelope = FinancialExecutionRequestV1(financial=financial)
    envelope.validate_components()
    return envelope
