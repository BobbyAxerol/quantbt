"""Explicit maintenance authority on a native derivative position."""
from dataclasses import replace

from .carry import FUNDING_PAIR_KINDS, CarryBundle, CarryEvent
from .financial_hedge import ENTITLEMENT as HEDGE_ENTITLEMENT, MAINTENANCE as HEDGE_KIND, hedge_setup
from .order_business import OrderMaintenanceBusinessResponse
from .order_execution import OrderExecutionBundle, _integer, _I64_MAX, _I64_MIN, _U32_MAX
from .order_risk_observations import OrderRiskObservationPlanV2
from .risk import CrossMarginRiskProfileV1, PortfolioMarginRiskProfileV1

KIND = "order_maintenance_ioc_v1"
CAPABILITY = KIND
VENUE_LIQUIDATION_SEQUENCE_CAPABILITY = "order_venue_liquidation_quote_sequence_v1"
VENUE_LIQUIDATION_CANCEL_CAPABILITY = "order_venue_liquidation_cancel_working_v1"
OKX_LIQUIDATION_PHASE_CAPABILITY = "order_okx_liquidation_phase_v1"
OKX_LIQUIDATION_SEARCH_CAPABILITY = "order_okx_liquidation_search_v1"
LATENCY_CAPABILITY = "order_maintenance_latency_v1"
BAR1M_REPEATED_CAPABILITY = "bar1m_repeated_maintenance_v1"
BAR1M_DELAYED_CAPABILITY = "bar1m_delayed_maintenance_v1"
BAR1M_CROSS_MINUTE_CAPABILITY = "bar1m_cross_minute_maintenance_v1"
BAR1M_CROSS_POOL_DELAYED_CAPABILITY = "bar1m_cross_pool_delayed_maintenance_v1"
BAR1M_CROSS_POOL_SECONDARY_IOC_CAPABILITY = "bar1m_cross_pool_secondary_ioc_v1"
BAR1M_FUNDING_CORRECTION_CAPABILITY = "bar1m_funding_correction_v1"
BAR1M_CROSS_POOL_FUNDING_CAPABILITY = "bar1m_cross_pool_funding_v1"
BAR1M_CROSS_POOL_FUNDING_SCHEDULE_CAPABILITY = "bar1m_cross_pool_funding_schedule_v1"
BAR1M_OWNED_FUNDING_SCHEDULE_CAPABILITY = "bar1m_owned_funding_schedule_v1"
BAR1M_MULTI_SETTLEMENT_CAPABILITY = "bar1m_cross_pool_multi_settlement_v1"
BAR1M_COLLATERAL_FX_CAPABILITY = "bar1m_cross_pool_collateral_fx_v1"
BAR1M_CROSS_POOL_MULTI_DELAY_CAPABILITY = "bar1m_cross_pool_multi_delay_v1"
BAR1M_POOLED_PRIORITY_CAPABILITY = "bar1m_pooled_maintenance_priority_v1"
BAR1M_DETECTION_KIND = "bar1m_maintenance_detection_v1"
MAX_BAR1M_MAINTENANCE_CHECKS = 8
_MINUTE_NS = 60_000_000_000


def maintenance_check(*, event_id: int, source_id: int, source_sequence: int, at: int,
                      account: int, symbol: int, order_id: int, task_id: int,
                      command_id: int, maximum_lots: int, limit_ticks: int,
                      causes: tuple[int, ...] = ()) -> CarryEvent:
    """Authorize an IOC at this frontier, or cite an earlier BAR1M detection."""
    row = CarryEvent(event_id, KIND, (account, symbol, order_id, task_id, command_id,
        maximum_lots, limit_ticks), at, at, source_id, source_sequence,
        received_at=at, causes=causes)
    validate_maintenance_check(row)
    return row


def bar1m_maintenance_detection(check: CarryEvent, *, arrival_event_id: int, arrival_at: int) -> CarryEvent:
    """Declare a quote-free check whose linked IOC may arrive in the next minute."""
    validate_maintenance_check(check)
    if check.kind != KIND:
        raise ValueError("BAR1M_RISK_DELAY: expected an ordinary maintenance check for detection")
    row = replace(check, kind=BAR1M_DETECTION_KIND, payload=(*check.payload, arrival_event_id, arrival_at))
    validate_maintenance_check(row)
    return row


def validate_maintenance_check(row):
    payload_lengths = {KIND: 7, HEDGE_KIND: 8, BAR1M_DETECTION_KIND: 9}
    if (type(row) is not CarryEvent or type(row.kind) is not str or row.kind not in payload_lengths
            or type(row.payload) is not tuple or len(row.payload) != payload_lengths[row.kind]):
        raise ValueError("maintenance IOC expects an exact carry event and typed payload")
    if row.kind == HEDGE_KIND:
        _integer(row.payload[7], "position_side", 1, 2)
    account, symbol, order, task, command, lots, price = row.payload[:7]
    _integer(account, "account", 0, _U32_MAX)
    _integer(symbol, "symbol", 0, _U32_MAX)
    for name, value in (("order", order), ("task", task), ("command", command),
                        ("maximum_lots", lots), ("limit_ticks", price),
                        ("event_id", row.event_id), ("source_id", row.source_id)):
        _integer(value, name, 1, _I64_MAX)
    _integer(row.source_sequence, "source_sequence", 0, _I64_MAX)
    for name in ("economic_at", "available_at", "received_at"):
        _integer(getattr(row, name), name, _I64_MIN, _I64_MAX)
    if not row.economic_at == row.available_at == row.received_at:
        raise ValueError("maintenance check requires one native decision clock")
    # The native causal clock also binds order setup and live risk setup.
    if type(row.causes) is not tuple or len(row.causes) > 14:
        raise ValueError("maintenance check exceeds the causal source bound")
    for value in row.causes:
        _integer(value, "cause", 1, _I64_MAX)
    if len(set(row.causes)) != len(row.causes):
        raise ValueError("duplicate maintenance check cause")
    if (type(row.fees) is not tuple or row.fees or row.rate != "0" or row.reference != "0"
            or row.law != "per_period" or type(row.revision) is not int or row.revision != 0):
        raise ValueError("maintenance authority carries no economic postings or revisions")
    if row.kind == BAR1M_DETECTION_KIND:
        arrival_id, arrival_at = row.payload[7:]
        _integer(arrival_id, "arrival_event_id", 1, _I64_MAX)
        _integer(arrival_at, "arrival_at", _I64_MIN, _I64_MAX)
        if arrival_id == row.event_id or arrival_at <= row.available_at:
            raise ValueError("BAR1M_RISK_DELAY: detection must declare a distinct, later arrival")


def modeled_extra_collateral_wallets(request):
    """Opening wallets outside traded settlement currencies."""
    settlements = {instrument.settlement for instrument in request.instruments}
    return tuple((account, currency) for account, currency, _ in request.opening_balances
                 if currency not in settlements)


def _validate_modeled_point_authority(carry, orders, mandate, instrument, settlements, collateral):
    from .liquidity_execution import ModeledBarPathCrossMarketProfileV1

    profile = orders.liquidity_bundle.profile
    start = profile.execution_open_at
    opening = start + ((mandate.available_at - start) // _MINUTE_NS) * _MINUTE_NS
    close = opening + _MINUTE_NS
    frame = orders.initial_risk.frame
    joint = isinstance(profile, ModeledBarPathCrossMarketProfileV1)
    settlement = settlements[instrument]
    frontier = mandate.available_at if joint and mandate.kind == BAR1M_DETECTION_KIND else close
    required = (("mark", instrument, frame.marks, opening, frontier),
                ("fx", settlement, frame.fx, opening, frontier))
    if joint:
        if opening == start or mandate.payload[1] not in profile.market_symbols:
            raise ValueError("BAR1M_CROSS_MARKET_SCOPE: the joint check requires a prior seal and a traded market")
        required += tuple(("mark", index, frame.marks, opening if index == 0 else start,
                           frontier if index == 0 else mandate.available_at)
                          for index in range(len(settlements)) if index != instrument)
        extra_currencies = dict.fromkeys((*settlements, *(currency for _, currency in collateral)))
        required += tuple(("fx", currency, frame.fx, opening, frontier)
                          for currency in extra_currencies if currency != settlement)
    for kind, target, ages, earliest, required_at in required:
        point = max((row for row in carry.events if row.kind == kind
                     and len(row.payload) == 2 and row.payload[0] == target
                     and earliest <= row.economic_at <= row.available_at <= mandate.available_at),
                    key=lambda row: (row.available_at, row.event_id), default=None)
        if point is None or point.event_id not in mandate.causes:
            raise ValueError("BAR1M_RISK_CAUSAL_ORDER: mandate must cite each latest available mark and FX")
        policy = ages[target] if target < len(ages) else None
        if policy is None or required_at - point.economic_at > min(point.payload[1], policy.maximum_age_ns):
            raise ValueError("BAR1M_RISK_PRICE_COVERAGE: source and native risk age must cover the required frontier")


def bind_bar1m_delayed_checks(checks, quotes, *, execution_open_at, execution_end_at, as_of,
                             allow_later_minute=False, allow_multiple=False):
    """Bind same-minute links and a declared detection across the next sealed close."""
    by_id = {row.event_id: row for row in checks}
    quote_by_id = {row.event_id: row for row in quotes}
    by_arrival = {}
    detections = set()
    explicit = tuple(row for row in checks if row.kind == BAR1M_DETECTION_KIND)
    expected = {}
    if explicit and not allow_multiple and (len(explicit) != 1 or len(checks) > 2):
        raise ValueError("BAR1M_RISK_DELAY: cross-minute maintenance requires one detection and one arrival")
    for detection in explicit:
        (expected_id, expected_at) = detection.payload[7:]
        if expected_id in expected:
            raise ValueError("BAR1M_RISK_DELAY: each detection requires a distinct arrival identity")
        expected[expected_id] = expected_at
        minute = (detection.available_at - execution_open_at) // _MINUTE_NS
        arrival_minute, offset = divmod(expected_at - execution_open_at, _MINUTE_NS)
        valid_minute = arrival_minute > minute if allow_later_minute else arrival_minute == minute + 1
        if (not valid_minute or offset == 0 or expected_at >= execution_end_at
                or any(cause in quote_by_id for cause in detection.causes)):
            window = "an admitted later minute" if allow_later_minute else "the next minute"
            raise ValueError(f"BAR1M_RISK_DELAY: require quote-free detection and arrival inside {window}")
    for arrival in checks:
        linked = tuple(by_id[cause] for cause in arrival.causes if cause in by_id)
        if not linked:
            continue
        if len(linked) != 1:
            raise ValueError("BAR1M_RISK_DELAY: arrival must cite one detection")
        (detection,) = linked
        same_minute = ((detection.available_at - execution_open_at) // _MINUTE_NS
                       == (arrival.available_at - execution_open_at) // _MINUTE_NS)
        correct_link = (detection.payload[7:] == (arrival.event_id, arrival.available_at)
                        if detection.kind == BAR1M_DETECTION_KIND else same_minute)
        valid_arrival = arrival.kind == KIND or (
            arrival.kind == HEDGE_KIND and detection.kind == BAR1M_DETECTION_KIND)
        if (not valid_arrival or detection.event_id in detections or detection.payload[:2] != arrival.payload[:2]
                or detection.available_at >= arrival.available_at or not correct_link
                or any(cause in quote_by_id for cause in detection.causes)):
            raise ValueError("BAR1M_RISK_DELAY: require the earlier quote-free detection for this arrival position and clock")
        if any(quote_by_id[cause].economic_at <= detection.available_at
               for cause in arrival.causes if cause in quote_by_id):
            raise ValueError("BAR1M_RISK_DELAY: executable quote must follow detection")
        by_arrival[arrival.event_id] = detection
        detections.add(detection.event_id)
    if detections & by_arrival.keys():
        raise ValueError("BAR1M_RISK_DELAY: delayed maintenance checks cannot chain")
    if explicit:
        if ({row.event_id for row in checks if row.kind != BAR1M_DETECTION_KIND} != by_arrival.keys()
                or any(at <= as_of and event_id not in by_arrival for event_id, at in expected.items())):
            raise ValueError("BAR1M_RISK_DELAY: detection requires its declared arrival")
    return by_arrival


def pooled_funding_capabilities(funding, detections, *, start, as_of):
    """Bind the first paid pair before its arrival and any later minute pairs."""
    minutes = {}
    for row in funding:
        offset, intraminute = divmod(row.available_at - start, _MINUTE_NS)
        window = minutes.setdefault(offset, {})
        if not intraminute or row.kind in window:
            raise ValueError("BAR1M_POOL_FUNDING_CLOCK: one fixing and payment are allowed in each funding minute")
        window[row.kind] = row
    if not minutes:
        return ()
    first = min(minutes)
    first_rows = minutes[first]
    fixing = first_rows.get("funding_entitlement")
    payment = first_rows.get("funding_payment")
    arrival = min(detection.payload[8] for detection in detections)
    detection_at = min(detection.available_at for detection in detections)
    if (len(minutes) > MAX_BAR1M_MAINTENANCE_CHECKS // 2 or fixing is None
            or not detection_at < fixing.available_at < arrival
            or payment is not None and payment.available_at >= arrival
            or as_of >= arrival and payment is None):
        raise ValueError("BAR1M_POOL_FUNDING_CLOCK: the first fixing and payment must follow detection and precede arrival")
    for offset, rows in minutes.items():
        fixing = rows.get("funding_entitlement")
        payment = rows.get("funding_payment")
        if (fixing is None
                or payment is not None and (payment.payload != (fixing.event_id,)
                                            or payment.economic_at <= fixing.available_at)
                or payment is None and as_of >= start + (offset + 1) * _MINUTE_NS):
            raise ValueError("BAR1M_POOL_FUNDING_CLOCK: bind complete funding pairs in each sealed minute")
    base = (BAR1M_CROSS_POOL_FUNDING_CAPABILITY,)
    if len(minutes) > 1 or first != (arrival - start) // _MINUTE_NS:
        return (*base, BAR1M_CROSS_POOL_FUNDING_SCHEDULE_CAPABILITY)
    return base


def owned_bar1m_positions(request):
    orders = request.order_bundle
    bindings = {row.symbol: row.instrument for row in orders.instruments}
    commands = tuple(row.command for row in orders.scheduled_commands)
    commands += tuple(task.template for task in orders.algorithm_bundle.tasks)
    return {(row.account, bindings[row.symbol]) for row in commands if row.symbol in bindings}


def validate_owned_bar1m_funding(request, funding, positions):
    """Bind authored entitlement/payment IDs to actual position owners and minute wallets."""
    profile = request.order_bundle.liquidity_bundle.profile
    start, end = profile.execution_open_at, profile.execution_end_at
    fixings = {row.event_id: row for row in funding if row.kind in ("funding_entitlement", HEDGE_ENTITLEMENT)}
    traders = getattr(profile, "trading_accounts", None) or request.accounts[:1]
    payments = {}
    for row in funding:
        if row.kind == "funding_payment":
            if len(row.payload) != 1 or row.payload[0] not in fixings or row.payload[0] in payments:
                raise ValueError("BAR1M_POOL_FUNDING_CLOCK: payment must bind exactly one owned fixing")
            payments[row.payload[0]] = row
    if len(fixings) > MAX_BAR1M_MAINTENANCE_CHECKS // 2:
        raise ValueError("BAR1M_POOL_FUNDING_CLOCK: at most four owned funding pairs")
    wallets = set()
    for event_id, fixing in fixings.items():
        account, instrument, *_ = fixing.payload
        if ((account, instrument) not in positions or account not in traders
                or not 0 <= instrument < len(request.instruments)):
            raise ValueError("BAR1M_POOL_FUNDING_SCOPE: fixing requires a declared trading account and position")
        offset, instant = divmod(fixing.available_at - start, _MINUTE_NS)
        seal = start + (offset + 1) * _MINUTE_NS
        wallet = (offset, account, request.instruments[instrument].settlement,
                  (instrument, fixing.payload[2]) if fixing.kind == HEDGE_ENTITLEMENT else None)
        payment = payments.get(event_id)
        if (not start < fixing.available_at < end or not instant or wallet in wallets
                or fixing.economic_at != fixing.available_at
                or payment is not None and not fixing.available_at < payment.economic_at <= payment.available_at < seal
                or payment is None and request.as_of >= seal):
            raise ValueError("BAR1M_POOL_FUNDING_CLOCK: one complete owned pair per wallet and sealed minute")
        wallets.add(wallet)


def required_capabilities(request):
    from .liquidity_execution import (
        MODELED_BAR_PATH_MAINTENANCE_FIDELITIES, ModeledBarPathCrossMarketProfileV1, ModeledBarPathPooledMarketProfileV1,
    )

    carry = request.carry_bundle
    carry_kinds = tuple(getattr(row, "kind", None) for row in carry.events) if type(carry) is CarryBundle else ()
    okx_caps = tuple(capability for capability in (OKX_LIQUIDATION_PHASE_CAPABILITY,
                                                   OKX_LIQUIDATION_SEARCH_CAPABILITY)
                     if capability in carry_kinds)
    events = (tuple(row for row in carry.events if getattr(row, "kind", None) in (KIND, BAR1M_DETECTION_KIND))
              if type(carry) is CarryBundle and type(carry.events) is tuple else ())
    orders = request.order_bundle
    plan = orders.business_response_plan if type(orders) is OrderExecutionBundle else None
    bar_profile = getattr(getattr(orders, "liquidity_bundle", None), "profile", None)
    active_bar = getattr(bar_profile, "fidelity", None) in MODELED_BAR_PATH_MAINTENANCE_FIDELITIES
    joint = isinstance(bar_profile, ModeledBarPathCrossMarketProfileV1)
    pooled_market = type(bar_profile) is ModeledBarPathPooledMarketProfileV1
    owned = pooled_market or joint and bool(hedge_setup(request))
    traders = bar_profile.trading_accounts if pooled_market else request.accounts[:1]
    settlements = tuple(row.settlement for row in request.instruments)
    funding = (tuple(row for row in carry.events if row.kind in FUNDING_PAIR_KINDS or row.kind == HEDGE_ENTITLEMENT)
               if joint and carry else ())
    if pooled_market:
        if (orders.algorithm_bundle is None or traders != request.accounts[:2]
                or bar_profile.market_symbols != tuple(row.symbol for row in orders.instruments)
                or any(row.kind != "position" or row.instrument != index for index, row in enumerate(orders.instruments))
                or len(settlements) != len(bar_profile.market_symbols)
                or bar_profile.third_symbol is not None and len(set(settlements)) != 3):
            raise ValueError("BAR1M_CROSS_MARGIN_SCOPE: bind the exact trading accounts, traded settlements and primary bracket")
    if owned:
        validate_owned_bar1m_funding(request, funding, owned_bar1m_positions(request))
    funding_caps = (BAR1M_OWNED_FUNDING_SCHEDULE_CAPABILITY,) if owned and funding else ()
    responses = (() if plan is None else tuple(row for row in plan.responses
                 if type(row) is OrderMaintenanceBusinessResponse))
    has_hedge = type(carry) is CarryBundle and any(row.kind == HEDGE_KIND for row in carry.events)
    if not events and not has_hedge:
        if responses:
            raise ValueError("maintenance business response requires a declared maintenance IOC mandate")
        return (*okx_caps, *funding_caps)
    if active_bar:
        events += tuple(row for row in carry.events if row.kind == HEDGE_KIND)
    if not events:
        if responses:
            raise ValueError("maintenance business response requires an ordinary maintenance mandate")
        return ()
    cross_minute = any(row.kind == BAR1M_DETECTION_KIND for row in events)
    collateral = modeled_extra_collateral_wallets(request) if joint else ()
    multi_settlement = joint and len(set(settlements)) > 1
    settlement_caps = (BAR1M_MULTI_SETTLEMENT_CAPABILITY,) if multi_settlement else ()
    if joint and any(event.payload[1] != bar_profile.primary_symbol for event in events):
        settlement_caps += (BAR1M_CROSS_POOL_SECONDARY_IOC_CAPABILITY,)
    if cross_minute and not active_bar:
        raise ValueError("BAR1M_RISK_DELAY: cross-minute detection requires an active modeled BAR plan")
    if (type(orders) is not OrderExecutionBundle or orders.initial_risk is None
            or type(orders.risk_observation_plan) is not OrderRiskObservationPlanV2
            or request.admission != "model_proposal" or request.product_bundle is not None
            or orders.recorded_reports or orders.package_bundle is not None
            or (not active_bar and (orders.algorithm_bundle is not None or orders.decision_times))
            or orders.profile.report_mode != "incremental"):
        raise ValueError("maintenance IOC requires static modeled incremental orders with live V2 gross risk")
    if active_bar and (orders.algorithm_bundle is None or orders.profile.submit_latency_ns != 0
                       or orders.business_response_plan is not None):
        raise ValueError("active BAR maintenance requires zero submit latency and native protection")
    occupied_orders = {row.command.order_id for row in orders.scheduled_commands}
    occupied_tasks = {row.command.task_id for row in orders.scheduled_commands if row.command.action == "place"}
    occupied_commands = {row.command.command_id for row in orders.scheduled_commands}
    symbols = {binding.symbol:binding for binding in orders.instruments}
    rules = {profile.account:profile for profile in orders.initial_risk.profiles}
    seen_events = {}
    occupied_frontiers = {}
    ranked_arrivals = {}
    quote_by_event = {row.event_id: row for row in orders.opportunities}
    owned_quotes = set()
    binance_cancel = False
    for event in events:
        validate_maintenance_check(event)
        prior = seen_events.get(event.event_id)
        if prior is not None:
            if prior != event:
                raise ValueError("conflicting maintenance event identity")
            continue
        seen_events[event.event_id] = event
        account, symbol, order, task, command, *_ = event.payload
        binding = symbols.get(symbol)
        profile = rules.get(account)
        if (account not in request.accounts or binding is None or binding.kind != "position"
                or binding.instrument >= len(request.instruments)
                or profile is None or event.available_at < orders.started_at):
            raise ValueError("maintenance IOC must bind an owned position and risk profile")
        product = request.instruments[binding.instrument].product
        if (product != "linear"
                and not (profile.method in ("okx_options_margin", "okx_account_margin") and product == "premium")
                and not (profile.method == "binance_account_margin" and product == "inverse")):
            raise ValueError("maintenance IOC must bind an owned qualified derivative position")
        if cross_minute and joint and (account not in traders
                or not bar_profile.execution_open_at < event.available_at < bar_profile.execution_end_at
                or (event.available_at - bar_profile.execution_open_at) % _MINUTE_NS == 0):
            raise ValueError("BAR1M_RISK_DELAY: joint checks require the trading account and an intraminute clock")
        if active_bar:
            _validate_modeled_point_authority(carry, orders, event, binding.instrument, settlements, collateral)
        portfolio = type(profile) is PortfolioMarginRiskProfileV1
        if portfolio and ((active_bar and not hedge_setup(request)) or orders.profile.submit_latency_ns or plan is not None):
            raise ValueError("joint portfolio maintenance requires an immediate ordinary IOC")
        if (profile.method in ("binance_account_margin", "okx_options_margin", "okx_account_margin")
                and (active_bar or orders.profile.submit_latency_ns or plan is not None)):
            raise ValueError("venue account margin maintenance requires an immediate ordinary IOC")
        if not active_bar and profile.method in ("binance_account_margin", "okx_options_margin", "okx_account_margin"):
            quotes = [quote_by_event[cause] for cause in event.causes if cause in quote_by_event]
            if quotes:
                quote = quotes[0]
                if (len(quotes) != 1 or quote.liquidity_id in owned_quotes
                        or quote.role != "taker" or quote.symbol != symbol or quote.price_ticks != event.payload[6]
                        or not quote.available_at < event.available_at
                        or quote.received_at > event.available_at
                        or event.available_at - quote.available_at > quote.maximum_age_ns):
                    raise ValueError("venue liquidation requires one qualified quote per IOC")
                owned_quotes.add(quote.liquidity_id)
                binance_cancel |= profile.method == "binance_account_margin"
        group = ((True, profile.pool_id) if portfolio or type(profile) is CrossMarginRiskProfileV1
                 else (False, account))
        key = group, event.available_at
        rank = event.microstep if active_bar else 0
        if rank:
            if (type(rank) is not int or not 1 <= rank <= MAX_BAR1M_MAINTENANCE_CHECKS // 2
                    or rank in ranked_arrivals or not group[0] or event.kind == BAR1M_DETECTION_KIND):
                raise ValueError("BAR1M_RISK_PRIORITY: invalid ranked maintenance arrival")
            ranked_arrivals[rank] = event.event_id
        priorities = occupied_frontiers.setdefault(key, set())
        if ((priorities and (not rank or 0 in priorities or rank in priorities))
                or order in occupied_orders or task in occupied_tasks or command in occupied_commands):
            raise ValueError("maintenance IOC identities and risk-group frontiers must be distinct")
        priorities.add(rank)
        occupied_orders.add(order)
        occupied_tasks.add(task)
        occupied_commands.add(command)
    for response in responses:
        mandate = seen_events.get(response.maintenance_event_id)
        if (mandate is None or (response.order_id, response.command_id) != (mandate.payload[2], mandate.payload[4])
                or response.economic_at < mandate.available_at or response.effective_at <= mandate.available_at):
            raise ValueError("maintenance business response must bind its mandate identity and follow its decision clock")
    if orders.profile.submit_latency_ns:
        return (CAPABILITY, LATENCY_CAPABILITY)
    if active_bar and (len(seen_events) > 1 or cross_minute):
        if len(seen_events) > MAX_BAR1M_MAINTENANCE_CHECKS:
            raise ValueError("modeled BAR maintenance exceeds the mandate bound")
        hedge = hedge_setup(request)
        pooled = any(type(rule) in (CrossMarginRiskProfileV1, PortfolioMarginRiskProfileV1) for rule in rules.values())
        delayed = bind_bar1m_delayed_checks(
            tuple(seen_events.values()), orders.opportunities,
            execution_open_at=orders.liquidity_bundle.profile.execution_open_at,
            execution_end_at=orders.liquidity_bundle.profile.execution_end_at,
            as_of=request.as_of, allow_later_minute=bool(hedge),
            allow_multiple=pooled and (joint or len(hedge) == 2),
        )
        if ranked_arrivals and (not cross_minute or not pooled or not (joint or len(hedge) == 2)
                                or not set(ranked_arrivals.values()) <= delayed.keys()):
            raise ValueError("BAR1M_RISK_PRIORITY: ranking requires explicitly linked pooled arrivals")
        if delayed or cross_minute:
            capabilities = (CAPABILITY, BAR1M_REPEATED_CAPABILITY, BAR1M_DELAYED_CAPABILITY)
            if ranked_arrivals:
                capabilities += (BAR1M_POOLED_PRIORITY_CAPABILITY,)
            if pooled or joint:
                if not (pooled and cross_minute and (joint or hedge)):
                    raise ValueError("BAR1M_RISK_DELAY: shared gross risk requires an explicit cross-minute link")
                start = bar_profile.execution_open_at
                detections = tuple(row for row in seen_events.values() if row.kind == BAR1M_DETECTION_KIND)
                for detection in detections:
                    arrival_at = detection.payload[8]
                    arrival_close = start + ((arrival_at - start) // _MINUTE_NS + 1) * _MINUTE_NS
                    if any(max(rule.effective_at, rule.available_at) > detection.available_at
                           or arrival_close - rule.effective_at > rule.maximum_age_ns for rule in rules.values()):
                        raise ValueError("BAR1M_RISK_POLICY_COVERAGE: pool member policies must cover detection through arrival seal")
                if not joint:
                    return (*capabilities, BAR1M_CROSS_MINUTE_CAPABILITY)
                multi_delay_caps = (BAR1M_CROSS_POOL_MULTI_DELAY_CAPABILITY,) if len(detections) > 1 else ()
                joint_capabilities = (*capabilities, BAR1M_CROSS_MINUTE_CAPABILITY,
                                      BAR1M_CROSS_POOL_DELAYED_CAPABILITY, *settlement_caps, *multi_delay_caps)
                if owned:
                    return (*joint_capabilities, *funding_caps)
                return (*joint_capabilities, *pooled_funding_capabilities(
                    funding, detections, start=start, as_of=request.as_of))
            return (*capabilities, BAR1M_CROSS_MINUTE_CAPABILITY) if cross_minute else capabilities
        return (CAPABILITY, BAR1M_REPEATED_CAPABILITY, *settlement_caps, *funding_caps)
    sequence_caps = (VENUE_LIQUIDATION_SEQUENCE_CAPABILITY,) if owned_quotes else ()
    if binance_cancel:
        sequence_caps += (VENUE_LIQUIDATION_CANCEL_CAPABILITY,)
    return (CAPABILITY, *settlement_caps, *funding_caps, *sequence_caps, *okx_caps)
