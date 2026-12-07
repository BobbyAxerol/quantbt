"""Bind the active maintenance sources to the existing BAR1M order agenda."""

from dataclasses import asdict, dataclass, replace
from decimal import Decimal

from ..contracts._shared import content_digest
from ..contracts.bar1m import Bar1MExecutableQuoteV1, MAX_BAR1M_EXTERNAL_ID
from ..contracts.data import _check
from ..contracts.point_risk import MINUTE_NS
from ..core.carry import CarryBundle, CarryEvent
from ..core.financial_hedge import ENTITLEMENT as HEDGE_ENTITLEMENT, MAINTENANCE as HEDGE_MAINTENANCE, hedge_setup
from ..core.financial_replay import FinancialPrice
from ..core.liquidity_execution import ModeledBarPathCrossMarketProfileV1, ModeledBarPathPooledMarketProfileV1
from ..core.order_contingent import validate_modeled_bar_path_protection
from ..core.order_maintenance import (
    BAR1M_DETECTION_KIND, bind_bar1m_delayed_checks, modeled_extra_collateral_wallets, owned_bar1m_positions,
    validate_owned_bar1m_funding,
)
from .bar1m_cross_margin import validate_bar1m_cross_margin
from .point_risk import (
    _BoundPoint, _merge_carry, bind_collateral_fx_observations, bind_point_observations, validate_isolated_point_policy,
)


CONTRACT = "bar1m_active_maintenance_v1"


@dataclass(frozen=True, slots=True)
class PreparedBar1MActiveRiskV1:
    point_source_fingerprint: str
    point_source_manifest_sha256: str
    point_source_rows_sha256: str
    risk_start_utc_ns: int
    risk_end_utc_ns: int
    maintenance_event_id: int
    executable_quotes: tuple[Bar1MExecutableQuoteV1, ...]
    point_events: tuple[_BoundPoint, ...]

    def metadata(self, horizon):
        """Keep future source values out of a partial public result."""
        return {
            "point_source_fingerprint": self.point_source_fingerprint,
            "point_source_manifest_sha256": self.point_source_manifest_sha256,
            "point_source_rows_sha256": self.point_source_rows_sha256,
            "risk_start_utc_ns": self.risk_start_utc_ns,
            "risk_end_utc_ns": self.risk_end_utc_ns,
            "maintenance_event_id": self.maintenance_event_id,
            "executable_quotes": tuple(asdict(quote) for quote in self.executable_quotes
                                       if quote.event.received_at <= horizon),
            "point_events": tuple(point.metadata() for point in self.point_events
                                  if point.admitted and point.event.received_at <= horizon),
        }


@dataclass(frozen=True, slots=True)
class PreparedBar1MRepeatedRiskV1(PreparedBar1MActiveRiskV1):
    declared_maintenance_event_ids: tuple[int, ...]

    def metadata(self, horizon):
        return dict(PreparedBar1MActiveRiskV1.metadata(self, horizon),
                    declared_maintenance_event_ids=self.declared_maintenance_event_ids)


@dataclass(frozen=True, slots=True)
class PreparedBar1MFundedRiskV1(PreparedBar1MRepeatedRiskV1):
    funding_sources: tuple[CarryEvent, ...]

    def metadata(self, horizon):
        return dict(PreparedBar1MRepeatedRiskV1.metadata(self, horizon),
                    **_funding_metadata(self.funding_sources, horizon))


def _funding_metadata(funding_sources, horizon):
    return dict(funding_booking_clock="SEALED_CLOSE", funded_episode_attribution="UNSUPPORTED",
                funding_sources=tuple(asdict(event) for event in funding_sources if event.received_at <= horizon))


@dataclass(frozen=True, slots=True)
class PreparedBar1MCrossMarketRiskV1(PreparedBar1MRepeatedRiskV1):
    hedge_point_source_fingerprint: str
    hedge_point_source_manifest_sha256: str
    hedge_point_source_rows_sha256: str

    def metadata(self, horizon):
        return dict(PreparedBar1MRepeatedRiskV1.metadata(self, horizon),
                    hedge_point_source_fingerprint=self.hedge_point_source_fingerprint,
                    hedge_point_source_manifest_sha256=self.hedge_point_source_manifest_sha256,
                    hedge_point_source_rows_sha256=self.hedge_point_source_rows_sha256)


@dataclass(frozen=True, slots=True)
class PreparedBar1MFundedCrossMarketRiskV1(PreparedBar1MCrossMarketRiskV1):
    funding_sources: tuple[CarryEvent, ...]

    def metadata(self, horizon):
        return dict(PreparedBar1MCrossMarketRiskV1.metadata(self, horizon),
                    **_funding_metadata(self.funding_sources, horizon))


@dataclass(frozen=True, slots=True)
class PreparedBar1MPooledMarketRiskV1(PreparedBar1MCrossMarketRiskV1):
    third_point_source: tuple[str, str, str] | None
    funding_sources: tuple[CarryEvent, ...]

    def metadata(self, horizon):
        metadata = PreparedBar1MCrossMarketRiskV1.metadata(self, horizon)
        if self.third_point_source is not None:
            fingerprint, manifest, rows = self.third_point_source
            metadata.update(third_point_source_fingerprint=fingerprint,
                            third_point_source_manifest_sha256=manifest, third_point_source_rows_sha256=rows)
        if self.funding_sources:
            metadata.update(_funding_metadata(self.funding_sources, horizon),
                            funding_ledger_attribution="NATIVE_ACCOUNT_INSTRUMENT_SETTLEMENT")
        return metadata


def validate_active_maintenance_scope(component, inputs):
    orders = component.order_bundle
    pool = getattr(inputs, "cross_margin_pool_id", None)
    cross = getattr(inputs, "cross_market", None)
    third = getattr(inputs, "third_market", None)
    traders = getattr(inputs, "trading_accounts", None)
    hedge = hedge_setup(component)
    carry = () if component.carry_bundle is None else component.carry_bundle.events
    _check(not hedge or (carry == hedge
                         and all(row.kind in (HEDGE_MAINTENANCE, BAR1M_DETECTION_KIND)
                                 for row in inputs.active_maintenance.checks)),
           "BAR1M_HEDGE_SCOPE", "maintenance",
           "bind the declared physical side of each mandate on its traded instrument")
    market_count = 1 + (cross is not None) + (third is not None)
    collateral_accounts = component.accounts[:1] if pool is None else component.accounts
    _check(len(component.instruments) == len(orders.instruments) == market_count
           and all(binding.kind == "position" and binding.instrument == index
                   for index, binding in enumerate(orders.instruments)) and orders.algorithm_bundle is not None
           and orders.profile.submit_latency_ns == 0 and orders.profile.report_mode == "incremental"
           and component.product_bundle is None and component.observation_plan is None
           and not (component.operations or component.opening_positions or component.opening_reservations
                    or component.opening_transfer_claims or orders.package_bundle or orders.business_response_plan
                    or (carry and not hedge)),
           "BAR1M_RISK_SCOPE", "financial_request",
           "active maintenance requires the declared modeled linear position owner with native protection and empty opening positions")
    product = component.instruments[0]
    settlements = {item.settlement for item in component.instruments}
    collateral_fx = getattr(inputs, "collateral_fx", None)
    extras = modeled_extra_collateral_wallets(component)
    declared = () if collateral_fx is None else ((collateral_fx.donor_account, collateral_fx.binding.native_id),)
    _check(len(settlements) == 1 + (cross is not None and cross.quote_asset_id is not None) + (third is not None)
           and (cross is None or cross.quote_asset_id != inputs.quote_asset_id)
           and len(component.currencies) == len(settlements) + 1 + len(declared) and extras == declared,
           "BAR1M_SETTLEMENT_SCOPE", "cross_market", "declare each settlement asset and its native FX binding")
    if collateral_fx is not None:
        donor, currency = declared[0]
        profiles = () if orders.initial_risk is None else orders.initial_risk.profiles
        _check(donor in component.accounts[1:] and currency != component.reporting_currency
               and currency < len(component.currencies)
               and any(account == donor and asset == currency and amounts[0] > 0
                       for account, asset, amounts in component.opening_balances)
               and any(profile.account == donor and any(schedule.currency == currency for schedule in profile.collateral)
                       for profile in profiles),
               "BAR1M_COLLATERAL_FX", "collateral_fx",
               "require funded donor custody and an explicit collateral schedule for that currency")
    _check(all(item.product == "linear" and item.price_domain == "positive"
               and Decimal(item.multiplier) == 1
               and Decimal(item.quantity_quantum) == Decimal(binding.quantity_quantum)
               for item, binding in zip(component.instruments, orders.instruments, strict=True))
           and all(0 <= currency < len(component.currencies) and currency != component.reporting_currency
                   for currency in settlements)
           and 0 <= component.reporting_currency < len(component.currencies)
           and all(account in collateral_accounts and (currency in settlements or (account, currency) in declared)
                   and len(amounts) == 7 and amounts[0] >= 0 and not any(amounts[1:])
                   for account, currency, amounts in component.opening_balances),
           "BAR1M_RISK_SCOPE", "financial_request",
           "expected a unit-multiplier linear instrument with free settlement cash and separate FX reporting")
    if pool is None:
        validate_isolated_point_policy(component)
    else:
        validate_bar1m_cross_margin(component, inputs.active_maintenance, cross, hedge=bool(hedge),
                                    additional_collateral=getattr(inputs, "additional_collateral_accounts", ()),
                                    owned_funding=traders is not None)
    point_inputs = inputs.active_maintenance.point_risk
    _check(point_inputs.clock_origin_ns == inputs.clock_origin_ns
           and all(binding.requirement.instrument_id == inputs.instrument_id for binding in point_inputs.bindings)
           and {binding.requirement.kind for binding in point_inputs.bindings} == {"mark", "fx"},
           "BAR1M_RISK_SCOPE", "point_risk", "point and trade instruments, origins and reporting FX must agree")


def _bind_mandate(component, mandate, points, quote_events, funding_by_minute, detection, collateral):
    orders = component.order_bundle
    at = mandate.available_at
    account, symbol, *_ = mandate.payload
    instrument = next((row for row in orders.instruments if row.symbol == symbol), None)
    _check(instrument is not None, "BAR1M_RISK_IDENTITY", "maintenance", "bind a traded market")
    bars = orders.liquidity_bundle.events
    joint = len(orders.instruments) > 1
    start = bars[0].bar_open_at
    bar = next((row for row in bars if row.symbol == symbol and row.bar_open_at < at < row.economic_at), None)
    _check(bar is not None and at <= component.as_of and mandate.microstep == 0,
           "BAR1M_RISK_MANDATE", "maintenance", "bind each maintenance action strictly inside a covered execution minute")
    _check(not joint or bar.bar_open_at > start, "BAR1M_CROSS_MARKET_SCOPE", "maintenance",
           "joint maintenance requires both position entries to precede the assessment minute")
    scopes = hedge_setup(component)
    profile = orders.liquidity_bundle.profile
    trader_accounts = ({row.payload[0] for row in scopes} if scopes else
                       set(getattr(profile, "trading_accounts", component.accounts[:1])))
    _check(account in trader_accounts
           and 0 < mandate.event_id <= MAX_BAR1M_EXTERNAL_ID and 0 < mandate.source_id <= MAX_BAR1M_EXTERNAL_ID
           and all(mandate.event_id != row.event_id and mandate.source_id != row.source_id
                   for row in orders.liquidity_bundle.events)
           and all(mandate.payload[2] not in range(task.template.order_id, task.template.order_id + task.maximum_actions + 1)
                   and mandate.payload[3] != task.template.task_id
                   and mandate.payload[4] not in range(task.command_id_base, task.command_id_base + task.maximum_actions + 1)
                   for task in orders.algorithm_bundle.tasks),
           "BAR1M_RISK_IDENTITY", "maintenance", "maintenance event and order identities must be owned and disjoint")
    for quote in quote_events:
        _check(quote.symbol == symbol
               and quote.event_id != mandate.event_id and quote.source_id != mandate.source_id
               and all(quote.event_id != row.event_id and quote.source_id != row.source_id
                       for row in orders.liquidity_bundle.events)
               and (instrument.lower_price_ticks is None or instrument.lower_price_ticks <= quote.price_ticks)
               and (instrument.upper_price_ticks is None or quote.price_ticks <= instrument.upper_price_ticks),
               "BAR1M_RISK_QUOTE", "executable_quotes", "expected an independent executable quote on the native grid")
        _check(bar.bar_open_at <= quote.economic_at and quote.received_at <= at
               and at - quote.economic_at <= quote.maximum_age_ns,
               "BAR1M_RISK_QUOTE_CLOCK", "executable_quotes", "quote must be received and current at the check in its minute")
    required = {("mark", 0): bar.bar_open_at, ("fx", component.instruments[0].settlement): bar.bar_open_at}
    if joint:
        required.update((("mark", index), start) for index in range(1, len(orders.instruments)))
        required[("mark", instrument.instrument)] = bar.bar_open_at
        required.update((("fx", item.settlement), bar.bar_open_at) for item in component.instruments[1:])
        required.update((("fx", currency), bar.bar_open_at) for _, currency in collateral)
    latest = {}
    for point in points:
        event = point.event
        key = event.kind, event.payload[0]
        if key in required and required[key] <= event.economic_at <= event.available_at <= at:
            prior = latest.get(key)
            if prior is None or (event.available_at, event.event_id) > (prior.available_at, prior.event_id):
                latest[key] = event
    expected_causes = {event.event_id for event in latest.values()}
    expected_causes.update(event.event_id for event in quote_events)
    expected_causes.update(payment.event_id for payment in funding_by_minute.get(bar.bar_open_at, ())
                           if payment.available_at <= at)
    if detection is not None:
        expected_causes.add(detection.event_id)
    _check(set(latest) == set(required)
           and set(mandate.causes) == expected_causes,
           "BAR1M_RISK_CAUSAL_ORDER", "maintenance.causes",
           "check must bind current points, any due in-minute funding payment and explicit quote")
    joint_detection = joint and mandate.kind == BAR1M_DETECTION_KIND
    _check(all((at if joint_detection or (joint and key[0] == "mark" and key[1] not in (0, instrument.instrument))
               else bar.economic_at)
               - event.economic_at <= event.payload[1] for key, event in latest.items()),
           "BAR1M_RISK_PRICE_COVERAGE", "maintenance.causes",
           "mark and FX must cover the required assessment or posting frontier")


def _bind_funding(component, pairs):
    if not pairs:
        return (), {}
    events = component.order_bundle.liquidity_bundle.events
    profile = component.order_bundle.liquidity_bundle.profile
    first_open = events[0].bar_open_at
    opens = {row.bar_open_at: row.economic_at for row in events}
    by_minute = {}
    paid_sides = set()
    hedge = bool(hedge_setup(component))
    owned = (type(profile) is ModeledBarPathPooledMarketProfileV1
             or hedge and isinstance(profile, ModeledBarPathCrossMarketProfileV1))
    sources = []
    corrections = []
    for pair in pairs:
        entitlement, payment = pair.entitlement, pair.payment
        open_at = first_open + (entitlement.economic_at - first_open) // MINUTE_NS * MINUTE_NS
        close_at = opens.get(open_at)
        sided = entitlement.kind == HEDGE_ENTITLEMENT
        side = entitlement.payload[2] if sided else 0
        _check(hedge == sided and (owned or entitlement.payload[:2] == (component.accounts[0], 0))
               and close_at is not None and open_at < entitlement.economic_at < payment.available_at < close_at
               and payment.available_at <= component.as_of and (owned or (open_at, side) not in paid_sides),
               "BAR1M_FUNDING_CLOCK", "funding",
               "bind at most one pair per declared position inside each execution minute")
        paid_sides.add((open_at, side))
        by_minute.setdefault(open_at, []).append(payment)
        sources.extend((entitlement, payment))
        previous_open = open_at
        for correction in getattr(pair, "corrections", ()):
            at = correction.available_at
            correction_open = first_open + (at - first_open) // MINUTE_NS * MINUTE_NS
            correction_close = opens.get(correction_open)
            _check(correction_close is not None and previous_open < correction_open < at < correction_close
                   and at <= component.as_of,
                   "BAR1M_FUNDING_CLOCK", "corrections",
                   "bind each correction strictly inside a later execution minute")
            by_minute.setdefault(correction_open, []).append(correction)
            corrections.append(correction)
            previous_open = correction_open
    if owned:
        validate_owned_bar1m_funding(component, tuple(sources), owned_bar1m_positions(component))
    sources.extend(corrections)
    _check(len({(event.source_id, event.source_sequence) for event in sources}) == len(sources),
           "BAR1M_FUNDING_SOURCE", "funding", "funding source rows must have distinct identities")
    return tuple(sources), by_minute


def _bind_collateral_opening_fx(component, inputs, points):
    currency = inputs.binding.native_id
    event = points[0].event
    orders = component.order_bundle
    opened = orders.liquidity_bundle.profile.execution_open_at
    entry, = orders.scheduled_commands
    _check(event.economic_at <= event.available_at < entry.available_at <= opened
           and opened + MINUTE_NS - event.economic_at <= event.payload[1]
           and all(point.event.economic_at >= opened for point in points[1:]),
           "BAR1M_COLLATERAL_FX_CLOCK", "collateral_fx",
           "one bootstrap must be available before hedge admission and valid through the first seal")
    seed = FinancialPrice(float(event.reference), event.economic_at, event.available_at, 0, event.payload[1])

    def bind(fx):
        _check(len(fx) == len(component.currencies)
               and (fx[currency] is None or fx[currency] == seed),
               "BAR1M_COLLATERAL_FX_AUTHORITY", "collateral_fx",
               "opening FX must be empty or agree exactly with the qualified bootstrap")
        return (*fx[:currency], seed, *fx[currency + 1:])

    initial = orders.initial_risk
    terminal = component.risk_request
    return replace(component, fx=bind(component.fx),
        order_bundle=replace(orders, initial_risk=replace(initial, frame=replace(initial.frame, fx=bind(initial.frame.fx)))),
        risk_request=replace(terminal, frame=replace(terminal.frame, fx=bind(terminal.frame.fx))))


def bind_active_maintenance(component, inputs):
    """Project checked maintenance frontiers using native source identities."""
    active = inputs.active_maintenance
    orders = component.order_bundle
    profile = orders.liquidity_bundle.profile
    validate_modeled_bar_path_protection(orders, component.accounts[:1],
                                        execution_end_at=profile.execution_end_at, active_maintenance=True,
                                        physical_hedge=bool(hedge_setup(component)))
    checks = active.checks
    funding_events, funding_by_minute = _bind_funding(component, active.funding_pairs)
    quotes = {quote.event.event_id: quote.event for quote in active.executable_quotes}
    carry_sources = hedge_setup(component) + checks + funding_events
    _check(len(quotes) == len(active.executable_quotes)
           and len({quote.liquidity_id for quote in quotes.values()}) == len(quotes)
           and len({quote.source_record_id for quote in active.executable_quotes}) == len(quotes)
           and len({row.event_id for row in carry_sources}) == len(carry_sources)
           and not quotes.keys() & {row.event_id for row in carry_sources},
           "BAR1M_RISK_IDENTITY", "maintenance", "mandates and executable quotes require distinct event identities")
    setups = hedge_setup(component)
    cross = inputs.cross_market
    third = getattr(inputs, "third_market", None)
    delayed = bind_bar1m_delayed_checks(checks, quotes.values(), execution_open_at=profile.execution_open_at,
                                       execution_end_at=profile.execution_end_at, as_of=component.as_of,
                                       allow_later_minute=bool(setups), allow_multiple=cross is not None or len(setups) == 2)
    priority = getattr(active, "pooled_priority", None)
    rank = {} if priority is None else {
        event_id: index for index, event_id in enumerate(priority.arrival_event_ids, 1)
    }
    _check(not rank or (inputs.cross_margin_pool_id is not None
           and (cross is not None or len(setups) == 2)
           and rank.keys() == delayed.keys()
           and all(row.kind == BAR1M_DETECTION_KIND for row in delayed.values())),
           "BAR1M_RISK_PRIORITY", "pooled_priority", "rank the explicitly linked arrivals of a supported pool")
    _check(all(left.available_at != right.available_at
               or left.event_id in rank and right.event_id in rank
               for left, right in zip(checks, checks[1:])),
           "BAR1M_RISK_PRIORITY", "maintenance", "only ranked arrivals may share a decision clock")
    if setups:
        sides = {(scope.payload[0], scope.payload[1], order): side for scope in setups
                 for order, side in zip(scope.payload[2::2], scope.payload[3::2], strict=True)}
        _check(all(row.payload[:3] in sides for row in checks)
               and all(sides[detection.payload[:3]] == sides[arrival.payload[:3]] == arrival.payload[7]
                       for arrival in checks if arrival.event_id in delayed
                       for detection in (delayed[arrival.event_id],)),
               "BAR1M_HEDGE_SCOPE", "maintenance", "detection and IOC must target the same bound side")
    _check(not delayed or len(component.accounts) == 1 or (
               (cross is not None or setups) and checks[0].kind == BAR1M_DETECTION_KIND),
           "BAR1M_RISK_DELAY", "maintenance", "shared gross risk requires explicit cross-minute links")
    witness, rows_sha256, points = bind_point_observations(active.point_risk, component)
    if cross is not None:
        hedge_witness, hedge_rows_sha256, hedge_points = bind_point_observations(cross.mark_points, component, mark_target=1)
        _check(not ({point.event.source_id for point in points} & {point.event.source_id for point in hedge_points}),
               "BAR1M_RISK_IDENTITY", "cross_market.mark_points", "bind independent source identities per market")
        points += hedge_points
    third_source = None
    if third is not None:
        third_witness, third_rows, third_points = bind_point_observations(third.mark_points, component, mark_target=2)
        _check(not ({point.event.source_id for point in points} & {point.event.source_id for point in third_points}),
               "BAR1M_RISK_IDENTITY", "third_market.mark_points", "bind independent source identities per market")
        points += third_points
        third_source = content_digest(third_witness), third_witness.manifest_sha256, third_rows
    collateral = ()
    collateral_fx = getattr(inputs, "collateral_fx", None)
    if collateral_fx is not None:
        collateral_points = bind_collateral_fx_observations(collateral_fx, component)
        _check(collateral_fx.binding.source_id not in {point.event.source_id for point in points},
               "BAR1M_RISK_IDENTITY", "collateral_fx", "collateral FX must have its own source identity")
        component = _bind_collateral_opening_fx(component, collateral_fx, collateral_points)
        orders = component.order_bundle
        points += collateral_points
        collateral = modeled_extra_collateral_wallets(component)
    _check(all(point.event.event_id <= MAX_BAR1M_EXTERNAL_ID and point.event.source_id <= MAX_BAR1M_EXTERNAL_ID
               for point in points), "BAR1M_RISK_IDENTITY", "point_risk", "point identity exceeds the native order namespace")
    bound_quotes = {}
    for mandate in checks:
        quote_ids = quotes.keys() & set(mandate.causes)
        _check(len(quote_ids) <= 1 and all(
            quote_id not in bound_quotes
            or (mandate.event_id in rank and bound_quotes[quote_id].event_id in rank
                and mandate.available_at == bound_quotes[quote_id].available_at)
            for quote_id in quote_ids),
               "BAR1M_RISK_QUOTE", "executable_quotes", "a quote can fund at most one maintenance mandate")
        _bind_mandate(component, mandate, points, tuple(quotes[quote_id] for quote_id in quote_ids),
                      funding_by_minute, delayed.get(mandate.event_id), collateral)
        bound_quotes.update((quote_id, mandate) for quote_id in quote_ids)
    _check(bound_quotes.keys() == quotes.keys(), "BAR1M_RISK_CAUSAL_ORDER", "maintenance.causes",
           "each explicit quote must bind one maintenance mandate")
    if rank:
        # Preserve the authored priority in the existing causal tape.
        carry_sources = tuple(replace(row, microstep=rank[row.event_id])
                              if row.event_id in rank else row for row in carry_sources)
    carry = component.carry_bundle if component.carry_bundle is not None else CarryBundle(())
    component = replace(component, order_bundle=replace(orders, opportunities=tuple(quotes.values())),
                        carry_bundle=replace(carry, events=carry_sources))
    interval = active.point_risk.risk_interval
    evidence_args = (content_digest(witness), witness.manifest_sha256, rows_sha256,
                     interval.start_ns, interval.end_ns, checks[0].event_id, active.executable_quotes, points)
    declared = tuple(mandate.event_id for mandate in checks)
    if cross is not None:
        cross_args = (*evidence_args, declared, content_digest(hedge_witness),
                      hedge_witness.manifest_sha256, hedge_rows_sha256)
        if type(profile) is ModeledBarPathPooledMarketProfileV1:
            evidence = PreparedBar1MPooledMarketRiskV1(*cross_args, third_source, funding_events)
        else:
            evidence = (PreparedBar1MFundedCrossMarketRiskV1(*cross_args, funding_events) if funding_events
                        else PreparedBar1MCrossMarketRiskV1(*cross_args))
    elif funding_events:
        evidence = PreparedBar1MFundedRiskV1(*evidence_args, declared, funding_events)
    elif len(checks) == 1:
        evidence = PreparedBar1MActiveRiskV1(*evidence_args)
    else:
        evidence = PreparedBar1MRepeatedRiskV1(*evidence_args, declared)
    return replace(component, carry_bundle=_merge_carry(component, points)), evidence
