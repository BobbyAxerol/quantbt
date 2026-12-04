"""Typed public hybrid inputs, not an observed venue or a second ledger."""
from dataclasses import dataclass,replace
from decimal import Decimal

from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import FinancialCurrency, FinancialInstrument, FinancialPrice, FinancialReplayRequest
from quantbt.core.order_execution import OrderExecutionBundle, OrderExecutionFee, OrderExecutionInstrument, OrderExecutionOpportunity, OrderExecutionProfile
from quantbt.core.order_risk_observations import OrderRiskObservationPlan
from quantbt.core.risk import CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest

from ._q121_carry_policy import DAY,HOUR

AGE = 8*HOUR  # Declared maximum source age, not a fabricated replacement fact.
RULE_AGE = 3650*DAY


@dataclass(frozen=True,slots=True)
class CarryFacts:
    """Exact source decimal text; bars are(open_ns,open,close), rates(at,rate)."""
    spot: tuple
    perpetual: tuple
    funding: tuple
    source_identity: str

    def __post_init__(self):
        if (type(self.source_identity) is not str or len(self.source_identity) != 64
                or any(c not in "0123456789abcdef" for c in self.source_identity)):
            raise ValueError("P-CARRY requires a source/prefix digest")
        for rows,prices in ((self.spot,True),(self.perpetual,True),(self.funding,False)):
            if type(rows) is not tuple or not rows:
                raise ValueError("P-CARRY facts must be nonempty immutable tuples")
            prior = None
            for row in rows:
                if type(row) is not tuple or len(row) != (3 if prices else 2):
                    raise ValueError("invalid P-CARRY fact shape")
                at = row[0]
                if type(at) is not int or (prices and at % HOUR) or (prior is not None and at <= prior):
                    raise ValueError("P-CARRY facts require increasing exact clocks; candles must be hourly")
                prior = at
                for text in row[1:]:
                    if type(text) is not str or not Decimal(text).is_finite() or (prices and Decimal(text) <= 0):
                        raise ValueError("finite exact source decimal text required")


def _price(text,at):
    return FinancialPrice(float(text),at,at,maximum_age_ns=AGE)


def _ticks(text):
    value = Decimal(text)*100
    if value != value.to_integral_value() or not 0 < value < 2**63:
        raise ValueError("P-CARRY source price is off declared0.01 tick grid")
    return int(value)


def make_request(facts, value):
    start,end = value.period.opening_at_ns,value.period.closing_at_ns
    spot,perp = {r[0]:r[1:] for r in facts.spot},{r[0]:r[1:] for r in facts.perpetual}
    if start not in spot or start not in perp:
        raise ValueError("P-CARRY opening source price missing; no guessed valuation")
    fx = (FinancialPrice(1.,start,start,maximum_age_ns=RULE_AGE),_price(spot[start][0],start))
    marks = (_price(perp[start][0],start),)
    profile = OrderExecutionProfile(revision=121163,maximum_orders=4096,maximum_reports_per_order=128,
        maximum_commands_per_callback=4,submit_latency_ns=0,cancel_latency_ns=0,
        amend_latency_ns=0,feedback_latency_ns=0)
    fee = (OrderExecutionFee(currency=0,basis="quote_notional",rate="0.0004",minimum_count=0),)
    common = dict(definition_revision=1,price_quantum="0.01",quantity_quantum="0.001",
        minimum_lots=1,maximum_lots=1_000_000,minimum_quote_notional_count=0,
        lower_price_ticks=1,upper_price_ticks=10_000_000,
        taker_fees=fee,maker_fees=fee)
    bindings = (OrderExecutionInstrument(symbol=0,kind="spot",base=1,quote=0,**common),
        OrderExecutionInstrument(symbol=1,kind="position",instrument=0,**common))
    risk = RiskRequest(frame=RiskFrame(start,0,fx,marks),profiles=(RiskProfile(0,121163,1,start,start,
        RULE_AGE,"gross",tuple(CollateralSchedule(c,(CollateralTier(None,1.),)) for c in (0,1)),
        MarginParameters(1.,.005)),))
    events,opportunities = [],[]
    def event(kind,payload,at,**fields):
        identifier = len(events)+1
        events.append(CarryEvent(identifier,kind,payload,at,at,1,identifier,received_at=at,**fields))
        return identifier
    funding = {at:rate for at,rate in facts.funding if start < at <= end}
    source_slots = {at//(8*HOUR)*(8*HOUR) for at,_rate in facts.funding}
    if not set(range(start+8*HOUR,end+1,8*HOUR)).issubset(source_slots):
        raise ValueError("P-CARRY requires every modeled8h funding boundary, including closing")
    # Every actually available spot close refreshes FX. Missing hours create no
    # observation; the native age rule remains authoritative. Daily checkpoints
    # below additionally require their actual source close, not a stale proxy.
    for source_at,(_opening,closing) in spot.items():
        at = source_at+HOUR
        if start < at <= end:
            event("fx",(1,AGE),at,reference=closing)
    instants = sorted(set(value.period.daily_grid) | {at//HOUR*HOUR for at in funding})
    for at in instants:
        if at-HOUR not in perp:
            raise ValueError("P-CARRY required perpetual close missing")
        event("mark",(0,AGE),at,reference=perp[at-HOUR][1])
        if at in value.period.daily_grid and at-HOUR not in spot:
            raise ValueError("P-CARRY required daily spot close missing; no stale daily proxy")
    for at,rate in funding.items():
        source_at = at//HOUR*HOUR-HOUR
        if source_at not in perp:
            raise ValueError("P-CARRY funding reference requires a previously closed source candle")
        identifier = event("funding_entitlement",(0,0,0),at,reference=perp[source_at][1])
        event("funding_payment",(identifier,),at,rate=rate)
    actions = tuple(at for at in range(start+HOUR,end,DAY) if any(
        p.period.first_action_at_ns <= at < p.period.closing_at_ns for p in value.policies))
    for at in actions:
        # Fresh native marks at order admission; opening-price facts contain no
        # future high/low/close. Missing spot creates no spot fill opportunity.
        for symbol,rows in ((0,spot),(1,perp)):
            if at not in rows:
                continue
            event("fx" if symbol == 0 else "mark",(1 if symbol == 0 else 0,AGE),at,reference=rows[at][0])
            for side in (1,-1):
                identifier = 100_000+len(opportunities)
                opportunities.append(OrderExecutionOpportunity(event_id=identifier,source_id=2,
                    source_sequence=len(opportunities),economic_at=at,available_at=at,received_at=at,
                    liquidity_id=identifier,symbol=symbol,side=side,price_ticks=_ticks(rows[at][0]),
                    lots=1_000_000,role="taker",maximum_age_ns=0))
    events = tuple(replace(row,source_sequence=i+1) for i,row in enumerate(
        sorted(events,key=lambda row:(row.available_at,row.event_id))))
    bundle = OrderExecutionBundle(profile=profile,instruments=bindings,started_at=start,
        opportunities=tuple(opportunities),decision_times=actions,initial_risk=risk,
        risk_observation_plan=OrderRiskObservationPlan(),
        maximum_events=100_000)
    return FinancialReplayRequest(accounts=(0,),currencies=(FinancialCurrency("0.00000001"),)*2,
        operations=(),as_of=end,reporting_currency=0,fx=fx,marks=marks,
        instruments=(FinancialInstrument(0,"0.001"),),
        opening_balances=((0,0,(20_000*100_000_000,0,0,0,0,0,0)),),
        admission="model_proposal",retention=value.retention,order_bundle=bundle,
        carry_bundle=CarryBundle(events,maximum_events=100_000),
        observation_plan=FinancialObservationPlan(opening_at=start,grid_times=value.period.daily_grid,
            capture_events=True))
