"""Fixed cold requests; native remains the sole financial execution authority."""
from dataclasses import asdict, replace
import hashlib
import json

from quantbt.core.carry import CarryBundle
from quantbt.core import order_bar_controller as bar
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialPrice, FinancialReplayRequest,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionFee, OrderExecutionInstrument, OrderExecutionProfile,
)
from quantbt.core.order_risk_observations import OrderRiskObservationPlan
from quantbt.core.risk import (
    CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest,
)
from .apf166_funding import FundingQuote, JointCase, funding_events

HOUR, MS, COUNT = bar.HOUR_NS, 1_000_000, 100_000_000
NAMES = ("paid_open", "unpaid_open", "insufficient_open", "dual_touch",
         "partial_reversal", "residual_exit")


def _identity(eid, economic, delay=0):
    return dict(event_id=eid, source_id=16602, source_sequence=eid,
                economic_at=economic, available_at=economic + delay,
                received_at=economic + delay)


def build_request(name, *, retention="audit"):
    if name not in NAMES or retention not in ("score", "compact", "audit"):
        raise ValueError("fixed control name and retention required")
    payment = 0 if name == "unpaid_open" else 10_000 if name == "insufficient_open" else None
    case = JointCase("Pnew5", 0, FundingQuote("1.001", 0, 0, "a" * 64))
    events = list(funding_events(case, paid_output_count=payment))
    events.append(bar.configure_event(controller_id=1, budget_count=100 * COUNT,
        idbase=2_000_000, **_identity(101, 5 * MS)))

    def opening(eid, start, side, capacity):
        return bar.open_event(controller_id=1, bar_id=start, open_ticks=10_000,
            signal_side=side, dist_num=1 if side else 0,
            dist_den=10 if side else 1, finite_capacity_lots=capacity,
            **_identity(eid, start, 2 * MS))

    def interval(eid, start, adverse=False, capacity=1000):
        return bar.range_event(controller_id=1, bar_id=start, open_ticks=10_000,
            high_ticks=12_500 if adverse else 10_500,
            low_ticks=8_500 if adverse else 9_900, close_ticks=10_000,
            finite_capacity_lots=capacity, **_identity(eid, start + HOUR, MS))

    events.append(opening(102, HOUR, 1, 600 if name == "residual_exit" else 1000))
    if name in ("dual_touch", "partial_reversal", "residual_exit"):
        events.append(interval(103, HOUR, name != "partial_reversal",
                               200 if name == "residual_exit" else 1000))
    if name in ("partial_reversal", "residual_exit"):
        events.append(opening(104, 2 * HOUR, -1 if name == "partial_reversal" else 0,
                              20 if name == "partial_reversal" else 400))
    end = events[-1].received_at
    price = lambda value: FinancialPrice(value, 0, 0, maximum_age_ns=3 * HOUR)
    fx, marks = (price(1.001), price(2002.), price(1.)), (price(2000.), price(100.))
    risk = RiskRequest(frame=RiskFrame(0, 2, fx, marks), profiles=(RiskProfile(
        account=0, profile_id=1, revision=1, effective_at=0, available_at=0,
        maximum_age_ns=3 * HOUR, method="gross",
        collateral=tuple(CollateralSchedule(i, (CollateralTier(None, 1.),)) for i in range(3)),
        margin=MarginParameters(0.1, 0.005)),))
    fee = OrderExecutionFee(currency=2, basis="quote_notional", rate="0.0004", minimum_count=0)
    bindings = (
        OrderExecutionInstrument(symbol=0, definition_revision=1, kind="spot", base=1, quote=0,
            price_quantum="0.01", quantity_quantum="0.001", minimum_lots=1,
            maximum_lots=100_000, minimum_quote_notional_count=0, upper_price_ticks=250_000),
        OrderExecutionInstrument(symbol=1, definition_revision=1, kind="position", instrument=0,
            price_quantum="0.01", quantity_quantum="0.001", minimum_lots=1,
            maximum_lots=100_000, minimum_quote_notional_count=0, upper_price_ticks=250_000),
        OrderExecutionInstrument(symbol=2, definition_revision=1, kind="position", instrument=1,
            price_quantum="0.01", quantity_quantum="0.001", minimum_lots=1,
            maximum_lots=100_000, minimum_quote_notional_count=0, upper_price_ticks=12_500,
            maker_fees=(fee,), taker_fees=(fee,)),
    )
    orders = OrderExecutionBundle(profile=OrderExecutionProfile(revision=1, maximum_orders=16,
        maximum_reports_per_order=16, maximum_commands_per_callback=4, submit_latency_ns=0,
        cancel_latency_ns=0, amend_latency_ns=0, feedback_latency_ns=0), instruments=bindings,
        maximum_events=256, initial_risk=risk, risk_observation_plan=OrderRiskObservationPlan())
    request = FinancialReplayRequest(accounts=(0,), currencies=(FinancialCurrency("0.00000001"),) * 3,
        operations=(), as_of=end, reporting_currency=2, fx=fx, marks=marks,
        opening_balances=((0, 0, (20_000 * COUNT, 0, 0, 0, 0, 0, 0)),),
        instruments=(FinancialInstrument(0, "0.001"), FinancialInstrument(2, "0.001")),
        admission="model_proposal", retention=retention, maximum_operations=256,
        carry_bundle=CarryBundle(tuple(events), maximum_events=256), order_bundle=orders,
        observation_plan=FinancialObservationPlan(opening_at=0,
            grid_times=tuple(sorted({4 * MS, HOUR + 2 * MS, end})), maximum_snapshots=512))
    envelope = FinancialExecutionRequestV1(financial=request)
    envelope.validate_components()
    bar.validate_request(request)
    return envelope


def request_sha256(envelope):
    envelope.validate_components()
    return hashlib.sha256(json.dumps(asdict(envelope), sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def prefix_request(envelope, cutoff):
    request = envelope.financial
    events = tuple(row for row in request.carry_bundle.events if row.available_at <= cutoff)
    return FinancialExecutionRequestV1(financial=replace(request, as_of=cutoff,
        carry_bundle=replace(request.carry_bundle, events=events),
        observation_plan=replace(request.observation_plan,
            grid_times=tuple(t for t in request.observation_plan.grid_times if t <= cutoff))))


def mutation_pair():
    original = build_request("partial_reversal")
    request = original.financial
    last = request.carry_bundle.events[-1]
    payload = last.payload[:3] + (1,) + last.payload[4:]
    changed = replace(last, payload=payload)
    mutated = FinancialExecutionRequestV1(financial=replace(request,
        carry_bundle=replace(request.carry_bundle, events=request.carry_bundle.events[:-1] + (changed,))))
    bar.validate_request(mutated.financial)
    return original, mutated, 2 * HOUR + MS


def pilot_roster():
    """Exact proposals only; no execute/restore side effects or retry slots."""
    rows = {f"B{index:02d}": build_request(name) for index, name in enumerate(NAMES, 1)}
    rows["B07"] = build_request("paid_open", retention="compact")
    rows["B08"] = build_request("paid_open", retention="score")
    original, future, cutoff = mutation_pair()
    rows["B09"] = future
    rows["B10"], rows["B11"] = prefix_request(original, cutoff), prefix_request(future, cutoff)
    return rows
