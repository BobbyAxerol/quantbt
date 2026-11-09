"""Prefix-frozen spot-pair intents; existing native authority owns every amount."""
from dataclasses import dataclass, replace
from fractions import Fraction
from hashlib import sha256

from quantbt.contracts._shared import canonical_json
from quantbt.contracts.identity import AccountIdentityV1, AssetIdentityV1, InstrumentIdentityV1
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_family import FamilyAccountBinding, FamilyAssetBinding, FamilyExecutionSpec, FamilyInstrumentBinding
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import FinancialCurrency, FinancialPrice, FinancialReplayRequest
from quantbt.core.order_execution import OrderExecutionBundle, OrderExecutionProfile
from quantbt.core.package_events import PackageRiskUpdate
from quantbt.core.package_execution import PackageExecutionBundle, PackageFinancial, PackagePlan, PackageResource, PackageTrade

from .spot164_facts import START, ENTRY, EXIT, HOUR, DAY, MS
from .spot164_policy import command, opportunity
from .spot164_request import Definition, AGE, RULE_AGE, Q, risk_at

END = EXIT+5*MS
NAMES = ("USDT", "ETH", "BTC")
DEFINITIONS = (Definition(0, "ETHUSDT", 1, 0, "0.0001", "0.01"),
               Definition(1, "BTCUSDT", 2, 0, "0.000001", "0.01"))


def ceil(value):
    return -(-value.numerator//value.denominator)


@dataclass(frozen=True, slots=True)
class PairExitSetup:
    short_symbol: int
    short_currency: int
    quantity_count_per_lot: int
    maximum_buyback_lots: int
    decision_at: int = EXIT+MS
    buyback_budget_count: int = 2000*Q

    def __post_init__(self):
        if type(self.short_symbol) is not int or self.short_symbol not in (0, 1):
            raise ValueError("registered short symbol required")
        definition = DEFINITIONS[self.short_symbol]
        if type(self.short_currency) is not int or self.short_currency != definition.base:
            raise ValueError("short currency must match spot binding")
        for name in ("quantity_count_per_lot", "maximum_buyback_lots", "decision_at", "buyback_budget_count"):
            if type(getattr(self, name)) is not int or getattr(self, name) <= 0:
                raise ValueError("positive integer exit bound required: "+name)
        if self.quantity_count_per_lot != int(Fraction(definition.quantity)*Q):
            raise ValueError("exit lot must match currency quantum")


class PairExitPolicy:
    """One per-run decision from received balances, no future prices or debt."""
    def __init__(self, setup):
        self.setup = setup
        self.issued = False

    def on_order_event(self, context):
        at = context.received_at
        if self.issued or at < self.setup.decision_at:
            return ()
        if at != self.setup.decision_at:
            raise ValueError("missed explicit pair exit decision; no backdating")
        values = tuple(context.known_balance_count(0, self.setup.short_currency, bucket) for bucket in (0, 1, 3, 4))
        if any(type(v) is not int or v < 0 for v in values):
            raise ValueError("received principal/interest/inventory unavailable; no zero substitution")
        available, reserved, principal, interest = values
        if reserved:
            raise ValueError("entry reservation still pending; no duplicate buyback")
        shortage = max(0, principal+interest-available)
        lots = min(ceil(Fraction(shortage, self.setup.quantity_count_per_lot)), self.setup.maximum_buyback_lots)
        commands = () if lots == 0 else (command(1_000_000, DEFINITIONS[self.setup.short_symbol], 1, lots),)
        self.issued = True
        return commands


@dataclass(frozen=True, slots=True)
class PairPilot:
    family: str
    scenario: str
    request: FinancialReplayRequest
    spec: FamilyExecutionSpec
    decisions: tuple
    policy_setup: PairExitSetup | None
    prefix_returns: tuple
    principal_count: int
    capacity_count: int

    def new_strategy(self):
        return None if self.policy_setup is None else PairExitPolicy(self.policy_setup)


def family_spec(bindings):
    venue, entity = "binance-price-modeled-execution", "research-model"
    return FamilyExecutionSpec(family="stat_arb_pair",
        assets=tuple(FamilyAssetBinding(currency=i, identity=AssetIdentityV1(
            {"USDT": "tether", "ETH": "ethereum", "BTC": "bitcoin"}[n], "asset-identity", n)) for i,n in enumerate(NAMES)),
        accounts=(FamilyAccountBinding(account=0, identity=AccountIdentityV1(venue, entity, "stage2-pair", "shared")),),
        instruments=tuple(FamilyInstrumentBinding(definition=b, accounts=(0,), alias=d.name,
            identity=InstrumentIdentityV1(venue, entity, d.name)) for b,d in zip(bindings, DEFINITIONS, strict=True)),
        domain_requirements=("orders", "carry", "packages"), profile_scope="generic_modeled")


def _fx(market, at, *, opening=False):
    if opening:
        return (FinancialPrice(1., START, START, maximum_age_ns=RULE_AGE),)+tuple(
            FinancialPrice(float(market.bar(d.name, START-HOUR).closing), START, START+MS, maximum_age_ns=AGE)
            for d in DEFINITIONS)
    return (FinancialPrice(1., START, START, maximum_age_ns=RULE_AGE),)+tuple(
        FinancialPrice(float(market.bar(d.name, at).opening), at, at, maximum_age_ns=AGE) for d in DEFINITIONS)


def _risk(market, at, *, source_at=None, opening=False):
    when = START-HOUR if opening else (source_at if source_at is not None else at)
    original = risk_at(market, NAMES, when)
    return replace(original, frame=replace(original.frame, as_of=at,
        fx=_fx(market, START, opening=True) if opening else _fx(market, source_at if source_at is not None else at)))


def make_pair_pilot(market, scenario="base"):
    if scenario not in ("base", "adverse"):
        raise ValueError("only registered pair base/adverse scenarios")
    names = tuple(d.name for d in DEFINITIONS)
    finish, _ = market.view(START+MS, names)
    begin, _ = market.view(START-DAY+MS, names)
    # Both endpoints are consumed by the 24h predictor. Its identity must bind
    # the complete permitted input, not just the terminal valuation prices.
    view = replace(finish, prices=begin.prices+finish.prices)
    fingerprint = sha256(canonical_json(view).encode()).hexdigest()
    returns = tuple(Fraction(last[2])/Fraction(first[2])-1
                    for first,last in zip(begin.prices,finish.prices,strict=True))
    tied = returns[0] == returns[1]
    short = None if tied else int(returns[1] > returns[0])
    if tied:
        raise ValueError("PAIR_TIE_ABSTAIN: no financial request or synthetic activity created")
    long = None if short is None else 1-short
    bindings = tuple(replace(d.binding(), upper_price_ticks=ceil(
        Fraction(market.bar(d.name, START-HOUR).closing)*5/(4*Fraction(d.tick)))) for d in DEFINITIONS)
    principal, capacity, setup, plans, quotes = 0, 0, None, (), []
    if short is not None:
        definition = DEFINITIONS[short]
        reference = Fraction(market.bar(definition.name, START-HOUR).closing)
        lots = int(Fraction(1000)/(reference*Fraction(definition.quantity)))
        principal = int(lots*Fraction(definition.quantity)*Q)
        capacity = int(Fraction(2000)*Q/reference)
        if principal <= 0 or principal > capacity:
            raise ValueError("prefix base loan is below grid or above finite capacity")
        binding = bindings[short]
        gross = Fraction(binding.quantity_quantum)*Fraction(binding.price_quantum)*binding.upper_price_ticks*Q
        per_lot_bound = ceil(gross)+ceil(gross*Fraction(1,2500))
        setup = PairExitSetup(short, definition.base, int(Fraction(definition.quantity)*Q),
            min(binding.maximum_lots, 2000*Q//per_lot_bound))
        if setup.maximum_buyback_lots < binding.minimum_lots:
            raise ValueError("finite buyback budget cannot admit minimum lot including fee")
        def financial(node, kind, payload, at, after=()):
            return PackageFinancial(node_id=node, event=CarryEvent(50_000+node, kind, payload, START, START,
                50, node, received_at=START), after=after, not_before=at)
        borrow = financial(1, "borrow", (0, definition.base, principal), ENTRY)
        sale = PackageTrade(node_id=2, command=command(2, definition, -1, lots), after=(1,), not_before=ENTRY+MS,
            resource=PackageResource(from_node=1, account=0, currency=definition.base, maximum_count=principal))
        repayment = financial(3, "repay", (0, definition.base, capacity, 1, 1), EXIT+3*MS, after=(1,))
        long_d = DEFINITIONS[long]
        buy = PackageTrade(node_id=11, command=command(11, long_d, 1, 1000*Q, unit="quote_notional"), not_before=ENTRY)
        sell = PackageTrade(node_id=12, command=command(12, long_d, -1, long_d.binding().maximum_lots),
            after=(11,), not_before=EXIT,
            resource=PackageResource(from_node=11, account=0, currency=long_d.base, maximum_count=1_000_000*Q))
        plans = (PackagePlan(package_id=1, profile_revision=1, account=0, starts_at=ENTRY, deadline_at=END,
                    policy="concurrent", nodes=(borrow, sale, repayment), maximum_steps=32, maximum_attempts=1),
                 PackagePlan(package_id=2, profile_revision=1, account=0, starts_at=ENTRY, deadline_at=END,
                    policy="concurrent", nodes=(buy, sell), maximum_steps=32, maximum_attempts=1))
        quotes.append(opportunity(10_001, long_d, 1, ENTRY, ENTRY, market, NAMES))
        quotes.append(opportunity(10_002, definition, -1, ENTRY, ENTRY+MS, market, NAMES,
                                  fraction="0.25" if scenario=="adverse" else "1"))
        quotes.append(opportunity(20_001, long_d, -1, EXIT, EXIT, market, NAMES))
        if scenario=="base":
            quotes.append(opportunity(20_002, definition, 1, EXIT, EXIT+2*MS, market, NAMES))
    events = []
    def event(kind, payload, at, *, available=None, rate="0", reference="0", law="per_period"):
        identifier = len(events)+1
        events.append(CarryEvent(identifier, kind, payload, at, at if available is None else available,
            1, identifier, rate=rate, reference=reference, law=law, received_at=at if available is None else available))
    if short is not None:
        event("borrow_terms", (0, DEFINITIONS[short].base, 365*DAY, 0, capacity, 0, RULE_AGE),
              START+MS, rate="0.05", law="nominal_apr")
        for at in range(ENTRY+DAY, EXIT+1, DAY):
            event("accrue", (0, DEFINITIONS[short].base, 0), at)
    for d in DEFINITIONS:
        for at in range(START+HOUR, EXIT+HOUR, HOUR):
            if at in (ENTRY, EXIT):
                event("fx", (d.base, AGE), at, reference=market.bar(d.name, at).opening)
            else:
                event("fx", (d.base, AGE), at, available=at+MS, reference=market.bar(d.name, at-HOUR).closing)
    events = tuple(replace(e, source_sequence=i+1) for i,e in enumerate(sorted(events,key=lambda e:(e.available_at,e.event_id))))
    updates = tuple(PackageRiskUpdate(event_id=80_000+i, source_id=3, source_sequence=i,
        economic_at=at, available_at=at, received_at=at, request=_risk(market, at, source_at=source))
        for i,(at,source) in enumerate(((ENTRY,ENTRY),(ENTRY+MS,ENTRY),(EXIT,EXIT),(EXIT+MS,EXIT),(EXIT+2*MS,EXIT))))
    initial = _risk(market, START+MS, opening=True)
    profile = OrderExecutionProfile(revision=1211642, maximum_orders=128, maximum_reports_per_order=32,
        maximum_commands_per_callback=16, submit_latency_ns=0, cancel_latency_ns=0,
        amend_latency_ns=0, feedback_latency_ns=0)
    bundle = OrderExecutionBundle(profile=profile, instruments=bindings, opportunities=tuple(quotes),
        package_bundle=PackageExecutionBundle(plans=plans, risk_updates=updates), initial_risk=initial,
        decision_times=(START+MS, EXIT+MS), started_at=START+MS, maximum_events=10_000)
    request = FinancialReplayRequest(accounts=(0,), currencies=tuple(FinancialCurrency("0.00000001",
        principal_limit=capacity if short is not None and i==DEFINITIONS[short].base else 0) for i in range(3)),
        operations=(), as_of=END, reporting_currency=0, fx=initial.frame.fx,
        opening_balances=((0,0,(20_000*Q,0,0,0,0,0,0)),), admission="model_proposal", retention="audit",
        carry_bundle=CarryBundle(events, maximum_events=10_000), order_bundle=bundle,
        observation_plan=FinancialObservationPlan(opening_at=START+MS,
            grid_times=tuple(range(START+DAY, EXIT, DAY))+(END,), capture_events=True, maximum_snapshots=12_000))
    return PairPilot("stat_arb_pair", scenario, request, family_spec(bindings), ((view,fingerprint),), setup,
        tuple((v.numerator,v.denominator) for v in returns), principal, capacity)
