"""Common spot-native request components; no endpoint or native import."""
from dataclasses import dataclass, replace
from decimal import Decimal
from fractions import Fraction

from quantbt.contracts.identity import AccountIdentityV1, AssetIdentityV1, InstrumentIdentityV1
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_family import FamilyAccountBinding, FamilyAssetBinding, FamilyExecutionSpec, FamilyInstrumentBinding
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import FinancialCurrency, FinancialPrice, FinancialReplayRequest
from quantbt.core.order_execution import OrderExecutionBundle, OrderExecutionFee, OrderExecutionInstrument, OrderExecutionProfile
from quantbt.core.risk import CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest

from .spot164_facts import START, EXIT, END, HOUR, DAY, MS, positive

Q, AGE = 100_000_000, 2*HOUR
RULE_AGE = 3650*DAY


@dataclass(frozen=True, slots=True)
class Definition:
    symbol: int
    name: str
    base: int
    quote: int
    quantity: str
    tick: str

    def ticks(self, text):
        value = Fraction(positive(text))/Fraction(self.tick)
        if value.denominator != 1:
            raise ValueError("source price is off declared tick grid")
        return value.numerator

    def capacity(self, text, quote_price="1", *, fraction="1"):
        scale = Decimal(fraction)
        if not scale.is_finite() or not 0 < scale <= 1:
            raise ValueError("explicit capacity fraction in (0,1] required")
        # Declared finite modeled depth, never the unfinished candle volume.
        count = Fraction(2000)*Fraction(scale)/(Fraction(positive(text))*Fraction(positive(quote_price))*Fraction(self.quantity))
        return count.numerator//count.denominator

    def binding(self):
        fees = (OrderExecutionFee(currency=self.quote, basis="quote_notional", rate="0.0004", minimum_count=0),)
        return OrderExecutionInstrument(symbol=self.symbol, definition_revision=1211641, kind="spot",
            base=self.base, quote=self.quote, quantity_quantum=self.quantity, price_quantum=self.tick,
            minimum_lots=1, maximum_lots=1_000_000_000, minimum_quote_notional_count=0,
            lower_price_ticks=1, upper_price_ticks=1_000_000_000_000, maker_fees=fees, taker_fees=fees)


def definitions(family):
    if family == "index_basket":
        return ("USDT", "ETH", "BTC", "SOL"), (
            Definition(0,"ETHUSDT",1,0,"0.0001","0.01"),
            Definition(1,"BTCUSDT",2,0,"0.000001","0.01"),
            Definition(2,"SOLUSDT",3,0,"0.001","0.0001"))
    if family == "triangular":
        return ("USDT", "BTC", "ETH"), (
            Definition(0,"BTCUSDT",1,0,"0.000001","0.01"),
            Definition(1,"ETHBTC",2,1,"0.0001","0.00000001"),
            Definition(2,"ETHUSDT",2,0,"0.0001","0.01"))
    raise ValueError("Stage1 admits basket and triangle only")


def price(text, at, *, age=AGE):
    return FinancialPrice(float(positive(text)),at,at,maximum_age_ns=age)


def fx_at(market, currencies, at, *, completed=False):
    values = [price("1",START,age=RULE_AGE)]
    for asset in currencies[1:]:
        bar = market.bar(asset+"USDT",at-HOUR if completed else at)
        values.append(price(bar.closing if completed else bar.opening,at))
    return tuple(values)


def risk_at(market, currencies, at, *, price_at=None):
    when = at if price_at is None else price_at
    frame = RiskFrame(at,0,fx_at(market,currencies,when),())
    profile = RiskProfile(0,1211641,1,START,START,RULE_AGE,"gross",
        tuple(CollateralSchedule(i,(CollateralTier(None,1.),)) for i in range(len(currencies))),MarginParameters(1.,.05))
    return RiskRequest(frame,(profile,))


def family_spec(request, family):
    names, specs = definitions(family)
    venue, entity = "binance-price-modeled-execution", "research-model"
    return FamilyExecutionSpec(family=family,
        assets=tuple(FamilyAssetBinding(currency=i,identity=AssetIdentityV1(
            {"USDT":"tether","BTC":"bitcoin","ETH":"ethereum","SOL":"solana"}[name],"asset-identity",name))
            for i,name in enumerate(names)),
        accounts=(FamilyAccountBinding(account=0,identity=AccountIdentityV1(venue,entity,"stage1","shared")),),
        instruments=tuple(FamilyInstrumentBinding(definition=b,accounts=(0,),alias=s.name,
            identity=InstrumentIdentityV1(venue,entity,s.name)) for b,s in zip(request.order_bundle.instruments,specs,strict=True)),
        domain_requirements=("orders","carry","packages"),profile_scope="generic_modeled")


def request(market, family, opportunities, packages, *, decisions=()):
    currencies, specs = definitions(family)
    events = []
    def event(currency, text, economic, available):
        identifier = len(events)+1
        events.append(CarryEvent(identifier,"fx",(currency,AGE),economic,available,1,identifier,
            reference=text,received_at=available))
    action_sources = sorted({o.economic_at for o in opportunities})
    for currency, asset in enumerate(currencies[1:],1):
        for at in range(START+HOUR,EXIT+HOUR,HOUR):
            if at not in action_sources:
                event(currency,market.bar(asset+"USDT",at-HOUR).closing,at,at+MS)
    # One current-open valuation per frontier replaces its lagged close;
    # repeated orders/legs do not repack or refresh the same price witness.
    for source_at in action_sources:
        for currency, asset in enumerate(currencies[1:],1):
            event(currency,market.bar(asset+"USDT",source_at).opening,source_at,source_at)
    events = tuple(replace(e,source_sequence=i+1) for i,e in enumerate(sorted(events,key=lambda e:(e.available_at,e.event_id))))
    profile = OrderExecutionProfile(revision=1211641,maximum_orders=128,maximum_reports_per_order=32,
        maximum_commands_per_callback=16,submit_latency_ns=0,cancel_latency_ns=0,amend_latency_ns=0,feedback_latency_ns=0)
    bundle = OrderExecutionBundle(profile=profile,instruments=tuple(s.binding() for s in specs),
        opportunities=tuple(opportunities),package_bundle=packages,initial_risk=risk_at(market,currencies,START),
        decision_times=tuple(decisions),started_at=START,maximum_events=10_000)
    return FinancialReplayRequest(accounts=(0,),currencies=tuple(FinancialCurrency("0.00000001") for _ in currencies),
        operations=(),as_of=END,reporting_currency=0,fx=fx_at(market,currencies,START),
        opening_balances=((0,0,(20_000*Q,0,0,0,0,0,0)),),admission="model_proposal",retention="audit",
        order_bundle=bundle,carry_bundle=CarryBundle(events,maximum_events=10_000),
        observation_plan=FinancialObservationPlan(opening_at=START,grid_times=tuple(range(START+DAY,EXIT,DAY))+(END,),
            capture_events=True,maximum_snapshots=12_000))
