"""Bind the active maintenance sources to the existing BAR1M order agenda."""

from dataclasses import asdict, dataclass, replace
from decimal import Decimal

from ..contracts._shared import content_digest
from ..contracts.bar1m import Bar1MExecutableQuoteV1, MAX_BAR1M_EXTERNAL_ID
from ..contracts.data import _check
from ..core.carry import CarryBundle, CarryEvent
from ..core.order_contingent import validate_modeled_bar_path_protection
from .point_risk import _BoundPoint, _merge_carry, bind_point_observations, validate_isolated_point_policy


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
    funding_sources: tuple[CarryEvent, CarryEvent]

    def metadata(self, horizon):
        return dict(PreparedBar1MRepeatedRiskV1.metadata(self, horizon),
                    funding_booking_clock="SEALED_CLOSE",
                    funded_episode_attribution="UNSUPPORTED",
                    funding_sources=tuple(asdict(event) for event in self.funding_sources
                                          if event.received_at <= horizon))


def validate_active_maintenance_scope(component, inputs):
    orders = component.order_bundle
    _check(len(component.instruments) == 1 and orders.instruments[0].kind == "position"
           and orders.instruments[0].instrument == 0 and orders.algorithm_bundle is not None
           and orders.profile.submit_latency_ns == 0 and orders.profile.report_mode == "incremental"
           and component.product_bundle is None and component.observation_plan is None
           and not (component.operations or component.opening_positions or component.opening_reservations
                    or component.opening_transfer_claims or orders.package_bundle or orders.business_response_plan
                    or (component.carry_bundle is not None and component.carry_bundle.events)),
           "BAR1M_RISK_SCOPE", "financial_request",
           "active maintenance requires one modeled linear position owner with native protection and an empty opening position")
    product, = component.instruments
    instrument, = orders.instruments
    _check(product.product == "linear" and product.price_domain == "positive"
           and Decimal(product.multiplier) == 1
           and Decimal(product.quantity_quantum) == Decimal(instrument.quantity_quantum)
           and 0 <= product.settlement < len(component.currencies)
           and 0 <= component.reporting_currency < len(component.currencies)
           and product.settlement != component.reporting_currency
           and all(account == component.accounts[0] and currency == product.settlement
                   and len(amounts) == 7 and amounts[0] >= 0 and not any(amounts[1:])
                   for account, currency, amounts in component.opening_balances),
           "BAR1M_RISK_SCOPE", "financial_request",
           "expected a unit-multiplier linear instrument with free settlement cash and separate FX reporting")
    validate_isolated_point_policy(component)
    point_inputs = inputs.active_maintenance.point_risk
    _check(point_inputs.clock_origin_ns == inputs.clock_origin_ns
           and all(binding.requirement.instrument_id == inputs.instrument_id for binding in point_inputs.bindings)
           and {binding.requirement.kind for binding in point_inputs.bindings} == {"mark", "fx"},
           "BAR1M_RISK_SCOPE", "point_risk", "point and trade instruments, origins and reporting FX must agree")


def _bind_mandate(component, mandate, points, quote_events, funding):
    orders = component.order_bundle
    at = mandate.available_at
    bar = next((row for row in orders.liquidity_bundle.events if row.bar_open_at < at < row.economic_at), None)
    _check(bar is not None and at <= component.as_of and mandate.microstep == 0,
           "BAR1M_RISK_MANDATE", "maintenance", "bind each maintenance action strictly inside a covered execution minute")
    instrument, = orders.instruments
    account, symbol, *_ = mandate.payload
    task, = orders.algorithm_bundle.tasks
    _check(account == component.accounts[0] and symbol == instrument.symbol
           and 0 < mandate.event_id <= MAX_BAR1M_EXTERNAL_ID and 0 < mandate.source_id <= MAX_BAR1M_EXTERNAL_ID
           and all(mandate.event_id != row.event_id and mandate.source_id != row.source_id
                   for row in orders.liquidity_bundle.events)
           and mandate.payload[2] not in range(task.template.order_id, task.template.order_id + task.maximum_actions + 1)
           and mandate.payload[3] != task.template.task_id
           and mandate.payload[4] not in range(task.command_id_base, task.command_id_base + task.maximum_actions + 1),
           "BAR1M_RISK_IDENTITY", "maintenance", "maintenance event and order identities must be owned and disjoint")
    for quote in quote_events:
        _check(quote.symbol == symbol and quote.side == -1
               and quote.event_id != mandate.event_id and quote.source_id != mandate.source_id
               and all(quote.event_id != row.event_id and quote.source_id != row.source_id
                       for row in orders.liquidity_bundle.events)
               and (instrument.lower_price_ticks is None or instrument.lower_price_ticks <= quote.price_ticks)
               and (instrument.upper_price_ticks is None or quote.price_ticks <= instrument.upper_price_ticks),
               "BAR1M_RISK_QUOTE", "executable_quotes", "expected an independent executable sell-side quote on the native grid")
        _check(bar.bar_open_at <= quote.economic_at and quote.received_at <= at
               and at - quote.economic_at <= quote.maximum_age_ns,
               "BAR1M_RISK_QUOTE_CLOCK", "executable_quotes", "quote must be received and current at the check in its minute")
    latest = {}
    for point in points:
        if bar.bar_open_at <= point.event.economic_at <= point.event.available_at <= at:
            latest[point.event.kind] = point.event
    expected_causes = {event.event_id for event in latest.values()}
    expected_causes.update(event.event_id for event in quote_events)
    if funding and bar.bar_open_at < funding.payment.available_at <= at:
        expected_causes.add(funding.payment.event_id)
    _check(set(latest) == {"mark", "fx"}
           and set(mandate.causes) == expected_causes,
           "BAR1M_RISK_CAUSAL_ORDER", "maintenance.causes",
           "check must bind current points, any due in-minute funding payment and explicit quote")
    _check(all(bar.economic_at - event.economic_at <= event.payload[1] for event in latest.values()),
           "BAR1M_RISK_PRICE_COVERAGE", "maintenance.causes",
           "mark and FX used by the mandate must cover the native posting frontier at close")


def bind_active_maintenance(component, inputs):
    """Project checked maintenance frontiers using native source identities."""
    active = inputs.active_maintenance
    orders = component.order_bundle
    profile = orders.liquidity_bundle.profile
    validate_modeled_bar_path_protection(orders, component.accounts,
                                        execution_end_at=profile.execution_end_at, active_maintenance=True)
    checks = active.checks
    funding = getattr(active, "funding", None)
    funding_events = ()
    if funding is not None:
        entitlement, payment = funding_events = (funding.entitlement, funding.payment)
        _check(entitlement.payload[:2] == (component.accounts[0], 0)
               and payment.available_at <= component.as_of
               and any(row.bar_open_at < entitlement.economic_at < payment.available_at < row.economic_at
                       for row in orders.liquidity_bundle.events),
               "BAR1M_FUNDING_CLOCK", "funding", "funding must bind the owned instrument within one execution minute")
    quotes = {quote.event.event_id: quote.event for quote in active.executable_quotes}
    carry_sources = checks + funding_events
    _check(len(quotes) == len(active.executable_quotes)
           and len({quote.liquidity_id for quote in quotes.values()}) == len(quotes)
           and len({quote.source_record_id for quote in active.executable_quotes}) == len(quotes)
           and len({row.event_id for row in carry_sources}) == len(carry_sources)
           and not quotes.keys() & {row.event_id for row in carry_sources},
           "BAR1M_RISK_IDENTITY", "maintenance", "mandates and executable quotes require distinct event identities")
    witness, rows_sha256, points = bind_point_observations(active.point_risk, component)
    _check(all(point.event.event_id <= MAX_BAR1M_EXTERNAL_ID and point.event.source_id <= MAX_BAR1M_EXTERNAL_ID
               for point in points), "BAR1M_RISK_IDENTITY", "point_risk", "point identity exceeds the native order namespace")
    bound_quotes = set()
    for mandate in checks:
        quote_ids = quotes.keys() & set(mandate.causes)
        _check(len(quote_ids) <= 1 and not quote_ids & bound_quotes,
               "BAR1M_RISK_QUOTE", "executable_quotes", "a quote can fund at most one maintenance mandate")
        _bind_mandate(component, mandate, points, tuple(quotes[quote_id] for quote_id in quote_ids), funding)
        bound_quotes.update(quote_ids)
    _check(bound_quotes == quotes.keys(), "BAR1M_RISK_CAUSAL_ORDER", "maintenance.causes",
           "each explicit quote must bind one maintenance mandate")
    carry = component.carry_bundle if component.carry_bundle is not None else CarryBundle(())
    component = replace(component, order_bundle=replace(orders, opportunities=tuple(quotes.values())),
                        carry_bundle=replace(carry, events=carry_sources))
    interval = active.point_risk.risk_interval
    evidence_args = (content_digest(witness), witness.manifest_sha256, rows_sha256,
                     interval.start_ns, interval.end_ns, checks[0].event_id, active.executable_quotes, points)
    declared = tuple(mandate.event_id for mandate in checks)
    if funding_events:
        evidence = PreparedBar1MFundedRiskV1(*evidence_args, declared, funding_events)
    elif len(checks) == 1:
        evidence = PreparedBar1MActiveRiskV1(*evidence_args)
    else:
        evidence = PreparedBar1MRepeatedRiskV1(*evidence_args, declared)
    return replace(component, carry_bundle=_merge_carry(component, points)), evidence
