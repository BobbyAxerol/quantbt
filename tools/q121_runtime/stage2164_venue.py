"""Prefunded venue intents and cold admission; native owns all financial state."""
from dataclasses import asdict, dataclass, replace
from fractions import Fraction
from hashlib import sha256
import json

from quantbt.backends.financial_family_adapter import validate_family_request
from quantbt.contracts._shared import canonical_json
from quantbt.contracts.identity import AccountIdentityV1, AssetIdentityV1, InstrumentIdentityV1
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_family import (
    FamilyAccountBinding, FamilyAssetBinding, FamilyExecutionSpec, FamilyInstrumentBinding,
)
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import FinancialCurrency, FinancialPrice, FinancialReplayRequest
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionInstrument,
    OrderExecutionOpportunity, OrderExecutionProfile,
)
from quantbt.core.package_events import PackageRiskUpdate
from quantbt.core.package_execution import PackageExecutionBundle, PackagePlan, PackageTrade
from quantbt.core.risk import (
    CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest,
)

from .spot164_facts import DAY, HOUR, MS, START, Bar, DecisionView, SpotMarket, positive
from .spot164_request import AGE, Q, RULE_AGE, Definition

OPENING = START + MS
ENTRY = START + DAY
EXIT = START + 7 * DAY
END = EXIT + 4 * MS
TARGET_LOTS = 100
MAXIMUM_EVENTS = 10_000
VENUES = ("binance-price-modeled-execution", "okx-price-modeled-execution")
DEFINITIONS = (
    Definition(0, "ETHUSDT", 1, 0, "0.0001", "0.01"),
    Definition(1, "ETH-USDT", 1, 0, "0.0001", "0.01"),
)


@dataclass(frozen=True, slots=True)
class DailyBar:
    opened_at: int
    opening: str
    closing: str
    source_row: int
    row_hash: str

    def __post_init__(self):
        if type(self.opened_at) is not int or self.opened_at % DAY:
            raise ValueError("regular UTC-day source clock required")
        # Reuse decimal/hash validation, not an hourly interpretation of OKX.
        Bar(self.opened_at, self.opening, self.closing, self.source_row, self.row_hash)


@dataclass(frozen=True, slots=True, init=False)
class DailyMarket:
    """Selected confirmed UTC rows; source confirmation/custody is loader-owned."""
    rows: tuple
    pins: tuple
    identity: str

    def __init__(self, rows, pins=()):
        rows = tuple(rows)
        if any(type(row) is not DailyBar for row in rows):
            raise TypeError("immutable DailyBar records required")
        if tuple(row.opened_at for row in rows) != tuple(range(START - DAY, EXIT + DAY, DAY)):
            raise ValueError("exact nine chronological UTC rows January 2-10 required")
        pins = tuple(sorted(tuple(pin) for pin in pins))
        object.__setattr__(self, "rows", rows)
        object.__setattr__(self, "pins", pins)
        encoded = json.dumps(dict(rows=[asdict(row) for row in rows], pins=pins),
            sort_keys=True, separators=(",", ":"))
        object.__setattr__(self, "identity", sha256(encoded.encode()).hexdigest())

    def bar(self, opened_at):
        if type(opened_at) is not int:
            raise ValueError("exact UTC daily source clock required")
        for row in self.rows:
            if row.opened_at == opened_at:
                return row
        raise ValueError("exact daily source row missing; no substitution")

    def view(self, cutoff):
        if type(cutoff) is not int or cutoff % DAY != MS:
            raise ValueError("decision clock must be UTC day plus one ms")
        row = self.bar(cutoff // DAY * DAY - DAY)
        view = DecisionView(cutoff, row.opened_at + DAY + MS,
            (("OKX:ETH-USDT", row.opened_at, row.closing, row.source_row, row.row_hash),))
        encoded = json.dumps(asdict(view), sort_keys=True, separators=(",", ":")).encode()
        return view, sha256(encoded).hexdigest()


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _ceil(value):
    return -(-value.numerator // value.denominator)


@dataclass(frozen=True, slots=True)
class VenueExitSetup:
    bindings: tuple
    entry_sides: tuple
    decision_at: int = EXIT + MS
    opening_eth_count: int = Q
    maximum_lots: int = TARGET_LOTS
    maximum_quote_count: int = 2_000 * Q
    exit_task_id_base: int = 1_000_000

    def __post_init__(self):
        _require(type(self.bindings) is tuple and len(self.bindings) == 2
            and all(type(binding) is OrderExecutionInstrument for binding in self.bindings),
            "immutable venue exit bindings required")
        _require(type(self.entry_sides) is tuple and all(type(side) is int for side in self.entry_sides)
            and self.entry_sides in ((1, -1), (-1, 1), (0, 0)),
            "fixed prefix entry directions required")
        _require(all(type(value) is int for value in (self.decision_at, self.opening_eth_count,
            self.maximum_lots, self.maximum_quote_count, self.exit_task_id_base))
            and self.decision_at == EXIT + MS and self.opening_eth_count == Q
            and self.maximum_lots == TARGET_LOTS and self.maximum_quote_count == 2_000 * Q
            and self.exit_task_id_base == 1_000_000,
            "fixed venue exit clock/inventory/lot/budget bounds required")
        for account, binding in enumerate(self.bindings):
            _require(binding.symbol == account and binding.kind == "spot"
                and binding.base == 1 and binding.quote == 0
                and binding.quantity_quantum == "0.0001" and binding.price_quantum == "0.01"
                and type(binding.upper_price_ticks) is int and binding.upper_price_ticks > 0,
                "venue exit units/account binding changed")
            _require(len(binding.maker_fees) == len(binding.taker_fees) == 1 and all(
                fee.currency == 0 and fee.basis == "quote_notional" and fee.rate == "0.0004"
                and fee.minimum_count == 0 for fee in binding.maker_fees + binding.taker_fees),
                "venue exit requires declared local quote fee")


def _quote_headroom(binding, lots, side):
    principal = (Fraction(lots) * Fraction(binding.quantity_quantum)
        * binding.upper_price_ticks * Fraction(binding.price_quantum) * Q)
    fee = _ceil(principal * Fraction("0.0004"))
    return (_ceil(principal) if side == 1 else 0) + fee


class VenueExitPolicy:
    """One received-wallet decision; no fill estimates or shadow account state."""

    def __init__(self, setup):
        if type(setup) is not VenueExitSetup:
            raise TypeError("immutable VenueExitSetup required")
        self.setup = setup
        self.issued = False

    @staticmethod
    def _local(context, account, currency):
        values = tuple(context.known_balance_count(account, currency, bucket) for bucket in (0, 1))
        _require(all(type(value) is int and value >= 0 for value in values),
            "received local balance unavailable; no zero substitution")
        _require(values[1] == 0, "reserved balance at exit; IOC entry must be terminal")
        return values

    def on_order_event(self, context):
        if self.issued:
            return ()
        at = context.received_at
        _require(type(at) is int, "exact received venue decision clock required")
        if at < self.setup.decision_at:
            return ()
        _require(at == self.setup.decision_at, "missed explicit venue exit decision; no backdating")
        inventories = tuple(self._local(context, account, 1) for account in (0, 1))
        cash = tuple(self._local(context, account, 0) for account in (0, 1))
        commands = []
        for account, (binding, entry_side, inventory) in enumerate(zip(
                self.setup.bindings, self.setup.entry_sides, inventories, strict=True)):
            delta = sum(inventory) - self.setup.opening_eth_count
            _require(delta == 0 or delta * entry_side > 0, "received ETH delta conflicts with prefix entry")
            if delta == 0:
                continue
            side = -1 if delta > 0 else 1
            counts_per_lot = Fraction(binding.quantity_quantum) * Q
            _require(counts_per_lot.denominator == 1, "exact ETH lot/count conversion required")
            lots = min(abs(delta) // int(counts_per_lot), self.setup.maximum_lots)
            available, _reserved = cash[account]
            budget = min(available, self.setup.maximum_quote_count)
            low, high = 0, lots
            while low < high:
                middle = (low + high + 1) // 2
                if _quote_headroom(binding, middle, side) <= budget:
                    low = middle
                else:
                    high = middle - 1
            if low:
                commands.append(replace(_command(self.setup.exit_task_id_base + account, account, side), demand_count=low))
        self.issued = True
        return tuple(commands)


@dataclass(frozen=True, slots=True)
class VenuePilot:
    family: str
    scenario: str
    request: FinancialReplayRequest
    spec: FamilyExecutionSpec
    decisions: tuple
    policy_setup: VenueExitSetup

    @property
    def input_mode(self):
        return "strategy"

    def new_strategy(self):
        return VenueExitPolicy(self.policy_setup)


def _prefix(market, daily):
    _require(type(market) is SpotMarket and type(daily) is DailyMarket, "immutable source markets required")
    decisions = (market.view(OPENING, ("ETHUSDT",)), daily.view(OPENING))
    closes = tuple(Fraction(view.prices[0][2]) for view, _ in decisions)
    sides = (0, 0) if closes[0] == closes[1] else ((1, -1) if closes[0] < closes[1] else (-1, 1))
    bindings = tuple(replace(definition.binding(), definition_revision=1212164,
        upper_price_ticks=_ceil(close * Fraction(5, 4) / Fraction(definition.tick)))
        for definition, close in zip(DEFINITIONS, closes, strict=True))
    return decisions, sides, bindings


def _fx(market, at):
    boundary = at // HOUR * HOUR
    row = market.bar("ETHUSDT", boundary - HOUR)
    return (FinancialPrice(1., START - DAY, START - DAY, maximum_age_ns=RULE_AGE),
        FinancialPrice(float(positive(row.closing)), row.opened_at + HOUR,
            row.opened_at + HOUR + MS, maximum_age_ns=AGE))


def _risk(market, at):
    return RiskRequest(RiskFrame(at, 0, _fx(market, at)), tuple(
        RiskProfile(account, 1212164 + account, 1, START, START, RULE_AGE, "gross",
            tuple(CollateralSchedule(currency, (CollateralTier(None, 1.),)) for currency in (0, 1)),
            MarginParameters(1., .05)) for account in (0, 1)))


def _spec(request):
    domains = ("orders", "carry", "joint_risk", "prefunded_partitions", "packages")
    return FamilyExecutionSpec(family="cross_exchange",
        assets=(FamilyAssetBinding(currency=0, identity=AssetIdentityV1("tether", "asset-identity", "USDT")),
            FamilyAssetBinding(currency=1, identity=AssetIdentityV1("ethereum", "asset-identity", "ETH"))),
        accounts=tuple(FamilyAccountBinding(account=i,
            identity=AccountIdentityV1(venue, "research-model", "stage2", "prefunded"))
            for i, venue in enumerate(VENUES)),
        instruments=tuple(FamilyInstrumentBinding(definition=binding, accounts=(i,),
            alias=DEFINITIONS[i].name, identity=InstrumentIdentityV1(venue, "research-model", DEFINITIONS[i].name))
            for i, (venue, binding) in enumerate(zip(VENUES, request.order_bundle.instruments, strict=True))),
        domain_requirements=domains, profile_scope="generic_modeled")


def _command(identifier, account, side):
    return OrderExecutionCommand(command_id=identifier * 256, order_id=identifier * 256,
        task_id=identifier, revision_id=1, action="place", account=account, symbol=account,
        side=side, style="market", tif="ioc", demand_unit="lots", demand_count=TARGET_LOTS,
        reduce_only=False, post_only=False)


def make_venue_pilot(market, daily, scenario="base"):
    """Native entry plans plus a received-actual-inventory exit strategy."""
    if scenario not in ("base", "adverse"):
        raise ValueError("fixed base/adverse venue cases only")
    decisions, sides, bindings = _prefix(market, daily)
    # The existing package contract rejects empty plans. Never manufacture a
    # dormant trade or bypass that validator to represent an inactive family.
    _require(sides != (0, 0), "UNSUPPORTED_EMPTY_VENUE_PACKAGE: tie abstains; native package plans must be nonempty")
    mark = Fraction(market.bar("ETHUSDT", START - HOUR).closing)
    cash = (Fraction(10_000) - mark) * Q
    _require(cash.denominator == 1 and cash > 0, "positive exact local opening cash required")
    balances = tuple((account, currency, (count, 0, 0, 0, 0, 0, 0))
        for account in (0, 1) for currency, count in ((0, int(cash)), (1, Q)))
    plans, opportunities = [], []
    for account, side in enumerate(sides):
        if not side:
            continue
        entry_id = account * 2 + 1
        nodes = (PackageTrade(node_id=entry_id, command=_command(entry_id, account, side),
                    not_before=ENTRY + 2 * MS),)
        plans.append(PackagePlan(package_id=account + 1, profile_revision=1212164, account=account,
            starts_at=ENTRY + 2 * MS, deadline_at=ENTRY + 3 * MS, policy="sequential",
            nodes=nodes, maximum_steps=16, maximum_attempts=1))
        for at, direction, identifier in ((ENTRY, side, 10_000 + account), (EXIT, -side, 20_000 + account)):
            if scenario == "adverse" and account == 1 and at == ENTRY:
                continue
            row = market.bar("ETHUSDT", at) if account == 0 else daily.bar(at)
            opportunities.append(OrderExecutionOpportunity(event_id=identifier, source_id=2 + account,
                source_sequence=identifier, economic_at=at, available_at=at, received_at=at + 2 * MS,
                liquidity_id=identifier, symbol=account, side=direction,
                price_ticks=DEFINITIONS[account].ticks(row.opening),
                lots=25 if scenario == "adverse" and at == EXIT else TARGET_LOTS,
                role="taker", maximum_age_ns=2 * MS))
    updates = tuple(PackageRiskUpdate(event_id=80_000 + i, source_id=4, source_sequence=i + 1,
        economic_at=at + MS, available_at=at + MS, received_at=at + MS,
        request=_risk(market, at + MS)) for i, at in enumerate((ENTRY, EXIT)))
    packages = PackageExecutionBundle(plans=tuple(plans), risk_updates=updates)
    events = tuple(CarryEvent(i + 1, "fx", (1, AGE), at, at + MS, 1, i + 1,
        reference=market.bar("ETHUSDT", at - HOUR).closing, received_at=at + MS)
        for i, at in enumerate(range(START + HOUR, EXIT + HOUR, HOUR)))
    bundle = OrderExecutionBundle(profile=OrderExecutionProfile(revision=1212164,
        maximum_orders=16, maximum_reports_per_order=32, maximum_commands_per_callback=8,
        submit_latency_ns=0, cancel_latency_ns=0, amend_latency_ns=0, feedback_latency_ns=0),
        instruments=bindings, opportunities=tuple(opportunities), package_bundle=packages,
        initial_risk=_risk(market, OPENING), decision_times=(OPENING, EXIT + MS), started_at=OPENING,
        maximum_events=MAXIMUM_EVENTS)
    request = FinancialReplayRequest(accounts=(0, 1),
        currencies=(FinancialCurrency("0.00000001"), FinancialCurrency("0.00000001")),
        operations=(), as_of=END, reporting_currency=0, fx=_fx(market, OPENING),
        opening_balances=balances, admission="model_proposal", retention="audit", order_bundle=bundle,
        carry_bundle=CarryBundle(events, maximum_events=MAXIMUM_EVENTS),
        observation_plan=FinancialObservationPlan(opening_at=OPENING,
            grid_times=tuple(range(ENTRY, EXIT + DAY, DAY)) + (END,), capture_events=True,
            maximum_snapshots=12_000))
    return VenuePilot("cross_exchange", scenario, request, _spec(request), decisions, VenueExitSetup(bindings, sides))


def inspect_venue(market, daily, pilot):
    """Pure structural/unit/prefix/feasibility admission, never financial execution.

    Returns BLOCKED with reasons for a changed or infeasible contract. Bounds
    are conditional on the native cumulative event ceiling, not runtime receipts.
    """
    result = dict(family=pilot.family, scenario=pilot.scenario, status="BLOCKED", reasons=[],
        request_sha256=None, request_bytes=None, spec_sha256=None, binding_status=None,
        required_capabilities=(), carry_events=0, opportunities=0, package_plans=0, trade_nodes=0,
        risk_updates=0, grid_rows=0, conditional_snapshots_bound=None, conditional_cells_bound=None,
        conditional_history_numeric_bytes_bound=None, opening_nav=None, feasibility=[], source_identities={},
        input_mode="strategy", policy_setup_sha256=None, dynamic_exit_max_commands=2,
        reversal_policy="RECEIVED_LOCAL_ETH_DELTA_FEE_BOUNDED_NO_BORROW",
        financial_accounting="NATIVE_PILOT_NOT_RUN", complete_clock_capacity="NATIVE_PILOT_NOT_RUN")
    try:
        request = pilot.request
        envelope = FinancialExecutionRequestV1(financial=request)
        envelope.validate_components()
        metadata = validate_family_request(pilot.spec, request, facade="arbitrage", arb_type="cross_exchange",
            input_mode="strategy")
        expected = make_venue_pilot(market, daily, pilot.scenario)
        bundle, plan = request.order_bundle, request.observation_plan
        plan.validate_horizon(request.as_of)
        _require(pilot.family == "cross_exchange" and pilot.decisions == expected.decisions,
            "completed prefix decisions changed")
        _require(type(pilot) is VenuePilot and pilot.policy_setup == expected.policy_setup
            and pilot.input_mode == "strategy", "received-inventory exit policy setup changed")
        _require(pilot.spec == expected.spec, "venue identity/account scope/requirements/bands changed")
        _require(request.accounts == (0, 1) and request.currencies == expected.request.currencies,
            "two separate no-credit currency wallets required")
        _require(not request.instruments and not request.operations and not request.opening_positions
            and not request.opening_reservations and not request.opening_transfer_claims
            and request.product_bundle is None and request.risk_request is None and not request.marks,
            "prefunded spot only; no transfers, borrowing, derivative or implicit financial actions")
        _require(request.opening_balances == expected.request.opening_balances,
            "local opening cash/inventory changed; other venue cash is not available")
        _require(request.fx == expected.request.fx and bundle.initial_risk == expected.request.order_bundle.initial_risk,
            "common available Binance opening FX and account-local risk required")
        _require(request.as_of == END and request.retention == "audit" and request.admission == "model_proposal"
            and request.reporting_currency == 0 and plan == expected.request.observation_plan,
            "complete opening/event/grid/closing audit horizon changed")
        _require(bundle == expected.request.order_bundle, "order/fee/source/capacity/resource/risk/event contract changed")
        _require(request.carry_bundle == expected.request.carry_bundle,
            "common hourly completed Binance FX source clocks changed")
        _require(request == expected.request, "unregistered financial request override")
        for view, _ in pilot.decisions:
            _require(view.available_at <= view.cutoff == OPENING, "future decision input")
        for account, binding in enumerate(bundle.instruments):
            definition = DEFINITIONS[account]
            # No rounding of source prices into the declared grids, including
            # supplied daily rows that are not selected execution opportunities.
            rows = tuple(market.rows["ETHUSDT"].values()) if account == 0 else daily.rows
            for row in rows:
                definition.ticks(row.opening)
                definition.ticks(row.closing)
            for quote in bundle.opportunities:
                if quote.symbol == account:
                    _require(binding.lower_price_ticks <= quote.price_ticks <= binding.upper_price_ticks,
                        "source quote outside frozen prefix band")
            fees = binding.maker_fees + binding.taker_fees
            _require(all(fee.currency == 0 and fee.basis == "quote_notional"
                and fee.rate == "0.0004" and fee.minimum_count == 0 for fee in fees),
                "explicit local quote-paid fees required")
        packages = bundle.package_bundle
        trades = () if packages is None else tuple(node for p in packages.plans for node in p.nodes)
        local_cash = {a: buckets[0] for a, c, buckets in request.opening_balances if c == 0}
        feasibility = []
        for package in (() if packages is None else packages.plans):
            _require(len(package.nodes) == 1, "entry-only single-account package required")
            root = package.nodes[0]
            binding = bundle.instruments[package.account]
            _require(root.command.account == package.account and root.resource is None,
                "native entry must use its local prefunded wallet")
            cost = _quote_headroom(binding, TARGET_LOTS, 1)
            _require(root.command.side == -1 or local_cash[package.account] >= cost,
                "insufficient local fee-inclusive cash at frozen band")
            feasibility.append(dict(account=package.account, root_side=root.command.side,
                local_cash_count=local_cash[package.account], band_buy_cost_count=cost,
                reverse_source="RECEIVED_LOCAL_ETH_DELTA", exit_quote_cap_count=2_000 * Q))
        updates = () if packages is None else packages.risk_updates
        for risk in (bundle.initial_risk, *(u.request for u in updates)):
            _require(tuple(p.account for p in risk.profiles) == (0, 1) and risk.planner is None,
                "explicit separate account risk profiles required")
            for fx in risk.frame.fx:
                _require(fx.economic_at <= fx.available_at <= risk.frame.as_of
                    and risk.frame.as_of - fx.economic_at <= fx.maximum_age_ns, "future or stale risk FX")
        snapshots = bundle.maximum_events + len(plan.grid_times) + 2
        accounts, currencies = 2, 2
        cells = snapshots * (accounts + accounts * currencies + currencies)
        history = snapshots * (106 + 13 * accounts + 64 * accounts * currencies + 48 * currencies) + 32
        _require(snapshots <= plan.maximum_snapshots and cells <= 1_000_000,
            "full two-account output bound exceeds V1")
        encoded = canonical_json(request).encode()
        _require(len(encoded) <= 256 * 1024, "full request exceeds bounded input manifest")
        result.update(status="PASS_VENUE_PURE_NOT_EXECUTED", request_sha256=sha256(encoded).hexdigest(),
            request_bytes=len(encoded), spec_sha256=pilot.spec.fingerprint,
            binding_status=metadata["family_binding_status"], required_capabilities=envelope.handshake.required_capabilities,
            carry_events=len(request.carry_bundle.events), opportunities=len(bundle.opportunities),
            package_plans=0 if packages is None else len(packages.plans), trade_nodes=len(trades),
            risk_updates=len(updates), grid_rows=len(plan.grid_times), conditional_snapshots_bound=snapshots,
            conditional_cells_bound=cells, conditional_history_numeric_bytes_bound=history,
            opening_nav="20000", feasibility=feasibility,
            source_identities=dict(binance=market.identity, okx=daily.identity),
            policy_setup_sha256=sha256(canonical_json(pilot.policy_setup).encode()).hexdigest())
    except (ValueError, TypeError, AttributeError, KeyError) as error:
        result["reasons"].append(str(error))
    return result
