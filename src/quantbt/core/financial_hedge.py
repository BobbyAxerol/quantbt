"""Versioned, explicit Long/Short inputs to the native financial owner."""
from dataclasses import replace
from typing import Literal

from ..contracts._shared import ContractError
from .carry import CarryEvent
from .financial_replay import FinancialOperation

CAPABILITY = "financial_physical_hedge_v1"
READBACK_CAPABILITY = "financial_physical_hedge_readback_v1"
MAINTENANCE_LATENCY_CAPABILITY = "financial_physical_hedge_maintenance_latency_v1"
CROSS_POOL_CAPABILITY = "financial_cross_pool_hedge_v1"
POOL_LATENCY_CAPABILITY = "financial_cross_pool_hedge_maintenance_latency_v1"
BAR_JOINT_CAPABILITY = "bar1m_joint_hedge_margin_v1"
JOINT_HEDGE_CAPABILITY = "financial_joint_hedge_margin_v1"
POOL_ROSTER_CAPABILITY = "financial_cross_pool_hedge_roster_v1"
COIN_M_HEDGE_CAPABILITY = "financial_binance_coin_m_hedge_v1"
MAX_HEDGE_SCOPES = 64
BAR1M_CAPABILITY = "bar1m_physical_hedge_v1"
BAR1M_DUAL_BRACKET_CAPABILITY = "bar1m_physical_hedge_dual_bracket_v1"
BAR1M_DELAY_CAPABILITY = "bar1m_physical_hedge_delayed_maintenance_v1"
BAR1M_POOL_ROSTER_CAPABILITY = "bar1m_physical_hedge_pool_roster_v1"
BAR1M_POOL_DELAY_CAPABILITY = "bar1m_physical_hedge_pool_delayed_maintenance_v1"
BAR1M_POOL_MULTI_DELAY_CAPABILITY = "bar1m_physical_hedge_pool_multi_delay_v1"
BAR1M_CROSS_MARKET_CAPABILITY = "bar1m_physical_hedge_cross_market_v1"
SETUP_EVENT_ID = (1 << 56) + (5 << 48)
SETUP = "configure_hedge_order_sides_v1"
FILL = "position_fill_by_side_v1"
ENTITLEMENT = "funding_entitlement_by_side_v1"
MAINTENANCE = "order_maintenance_ioc_by_side_v1"
HedgeSide = Literal["long", "short"]


def _side(side: HedgeSide) -> int:
    if side == "long":
        return 1
    if side == "short":
        return 2
    raise ValueError("position_side must be long or short")


def hedge_order_sides(*, account: int, symbol: int, started_at: int,
                      sides: tuple[tuple[int, HedgeSide], ...] = (),
                      binding_index: int = 0) -> CarryEvent:
    """Opt into hedge accounting and bind native order IDs for this replay."""
    if type(binding_index) is not int or not 0 <= binding_index < MAX_HEDGE_SCOPES:
        raise ValueError("binding_index must be within the native hedge roster")
    bindings = tuple(value for order, side in sorted(sides) for value in (order, _side(side)))
    event_id = SETUP_EVENT_ID + binding_index
    return CarryEvent(event_id, SETUP, (account, symbol, *bindings), started_at,
                      started_at, event_id, 0)


def position_fill_by_side(*, operation_id: int, source_event_id: int, account: int,
                          instrument: int, position_side: HedgeSide, lots: int,
                          economic_at: int, available_at: int, price: str,
                          fees: tuple[tuple[int, int, int], ...] = ()) -> FinancialOperation:
    """A recorded fill. Signed lots increase or reduce the designated leg."""
    return FinancialOperation(operation_id, source_event_id, FILL,
                              (account, instrument, _side(position_side), lots),
                              economic_at, available_at, price=price, fees=fees)


def funding_entitlement_by_side(event: CarryEvent, position_side: HedgeSide) -> CarryEvent:
    """Bind an existing fixing event to one side, keeping its clock and reference."""
    if type(event) is not CarryEvent or event.kind != "funding_entitlement":
        raise TypeError("expected a funding_entitlement CarryEvent")
    account, instrument, lots = event.payload
    return replace(event, kind=ENTITLEMENT, payload=(account, instrument, _side(position_side), lots))


def maintenance_by_side(event: CarryEvent, position_side: HedgeSide) -> CarryEvent:
    """Bind a maintenance IOC to one side through dispatch and arrival."""
    if type(event) is not CarryEvent or event.kind != "order_maintenance_ioc_v1":
        raise TypeError("expected an order_maintenance_ioc_v1 CarryEvent")
    return replace(event, kind=MAINTENANCE, payload=(*event.payload, _side(position_side)))


def hedge_setup(financial):
    carry = financial.carry_bundle
    return () if carry is None else tuple(
        row for row in carry.events if type(row) is CarryEvent and row.kind == SETUP
    )


def bar1m_hedge_profile(financial):
    """Recognize active BAR1M and its pre-lowering reporting FX root."""
    from .liquidity_execution import ModeledBarPathRiskProfileV1

    orders = financial.order_bundle
    if not hedge_setup(financial) or orders is None or orders.algorithm_bundle is None:
        return False
    if orders.liquidity_bundle is not None:
        return isinstance(orders.liquidity_bundle.profile, ModeledBarPathRiskProfileV1)
    settlements = {instrument.settlement for instrument in financial.instruments}
    return financial.reporting_currency not in settlements and len(financial.currencies) >= len(settlements) + 1


def _ordinary_liquidity(bundle) -> bool:
    from .liquidity_execution import LiquidityExecutionBundle, modeled_bar_path_capabilities
    return type(bundle) is LiquidityExecutionBundle and not modeled_bar_path_capabilities(bundle)


def _cross_pool(request, accounts, *, joint=False):
    from .risk import CrossMarginRiskProfileV1, PortfolioMarginRiskProfileV1

    policy = PortfolioMarginRiskProfileV1 if joint else CrossMarginRiskProfileV1

    if (request is None or bool(request.scenarios) != joint or request.planner is not None or request.factor_bands
            or len(request.profiles) != len(accounts)
            or any(type(profile) is not policy for profile in request.profiles)
            or {profile.account for profile in request.profiles} != set(accounts)):
        raise ContractError("UNSUPPORTED_FINANCIAL_HEDGE", "financial",
                            "cross-pool hedge requires a shared gross profile for every declared account")
    pools = {profile.pool_id for profile in request.profiles}
    if len(pools) != 1:
        raise ContractError("UNSUPPORTED_FINANCIAL_HEDGE", "financial",
                            "cross-pool hedge accounts must share one pool")
    return pools.pop()


def required_capabilities(financial) -> tuple[str, ...]:
    from .financial_audit import FinancialAuditedReplayRequestV2
    from .order_execution import OrderExecutionBundle
    from .risk import RiskProfile, uses_binance_account_margin

    events = () if financial.carry_bundle is None else financial.carry_bundle.events
    setup = hedge_setup(financial)
    bar1m = bar1m_hedge_profile(financial)
    if not (
        setup
        or any(type(row) is CarryEvent and row.kind in (ENTITLEMENT, MAINTENANCE) for row in events)
        or any(type(row) is FinancialOperation and row.kind == FILL for row in financial.operations)
    ):
        return ()

    def invalid(reason):
        return ContractError("UNSUPPORTED_FINANCIAL_HEDGE", "financial", reason)

    if (not 1 <= len(setup) <= MAX_HEDGE_SCOPES
            or sorted(row.event_id for row in setup) != list(range(SETUP_EVENT_ID, SETUP_EVENT_ID + len(setup)))):
        raise invalid("hedge replay requires a contiguous root hedge order sides roster")
    orders = financial.order_bundle
    coin = (not bar1m and len(setup) == len(financial.accounts) == len(financial.instruments) == 1
            and len(financial.currencies) == 2 and financial.instruments[0].product == "inverse"
            and financial.instruments[0].settlement != financial.reporting_currency
            and orders is not None and uses_binance_account_margin(orders.initial_risk))
    roster = not (bar1m or coin) and (len(setup) > 1 or len(financial.currencies) != 1
                            or len(financial.instruments) != 1)
    if roster and len(financial.accounts) < 2:
        raise invalid("the expanded hedge roster requires a shared gross pool outside BAR1M")
    if (type(financial) is not FinancialAuditedReplayRequestV2
            or not financial.accounts or not financial.instruments
            or any(item.product != ("inverse" if coin else "linear") or item.price_domain != "positive"
                   for item in financial.instruments)
            or financial.opening_positions or financial.opening_reservations
            or financial.opening_transfer_claims or financial.product_bundle is not None
            or financial.observation_plan is not None):
        raise invalid("hedge replay requires audit and a flat linear root without legacy observations")
    marker = min(setup, key=lambda row: row.event_id)
    if any(len(row.payload) < 2 or len(row.payload) % 2
           or row.payload[0] not in financial.accounts
           or row.economic_at != row.available_at or row.available_at != marker.available_at
           or row.available_at > financial.as_of for row in setup):
        raise invalid("invalid hedge root authority")
    order_ids = tuple(order for row in setup for order in row.payload[2::2])
    scope = {row.payload[:2] for row in setup}
    if len(set(order_ids)) != len(order_ids) or len(scope) != len(setup):
        raise invalid("duplicate hedge order ID or account/symbol binding")
    if any(type(row) is not FinancialOperation or row.kind not in (FILL, "fee", "capital")
           for row in financial.operations):
        raise invalid("hedge root permits only side-aware fills and simple cash operations")
    trader = marker.payload[0]
    symbols = ({index: index for index in range(len(financial.instruments))} if orders is None else {
        item.symbol: item.instrument for item in orders.instruments if item.kind == "position"
    })
    if any(symbol not in symbols or not 0 <= symbols[symbol] < len(financial.instruments)
           for _, symbol in scope):
        raise invalid("hedge scope requires a declared linear order instrument")
    instruments = {(account, symbols[symbol]) for account, symbol in scope}
    if len(instruments) != len(scope):
        raise invalid("a physical instrument can only have one hedge binding per trader")
    if any(row.kind == FILL and row.payload[:2] not in instruments for row in financial.operations):
        raise invalid("hedge fills must belong to the declared trader and instrument")
    allowed = {SETUP, ENTITLEMENT, MAINTENANCE, "funding_payment", "mark"}
    if bar1m or roster or coin:
        allowed.add("fx")
    if coin:
        allowed.remove(MAINTENANCE)
    if bar1m:
        from .order_maintenance import BAR1M_DETECTION_KIND

        allowed.add(BAR1M_DETECTION_KIND)
        allowed.add("funding_correction")
    if any(type(row) is not CarryEvent or row.kind not in allowed for row in events):
        raise invalid("carry action is outside the hedge profile")
    if any(row.kind == ENTITLEMENT and row.payload[:2] not in instruments for row in events):
        raise invalid("hedge funding must belong to the declared trader and instrument")
    entitlements = {row.event_id: row.payload[:2] for row in events if row.kind == ENTITLEMENT}
    bill_sources = {}
    bill_sequences = {}
    for row in (row for row in events if row.kind == "funding_payment"):
        if len(row.payload) != 1 or row.payload[0] not in entitlements:
            raise invalid("funding payments require a side-aware entitlement in the root")
        account, instrument = entitlements[row.payload[0]]
        wallet = (account, financial.instruments[instrument].settlement)
        source = bill_sources.setdefault((row.available_at, wallet), row.source_id)
        prior = bill_sequences.setdefault((row.source_id, row.source_sequence), row)
        if source != row.source_id or prior != row:
            raise invalid("same-clock hedge funding bills require a single source sequence")
    if orders is None:
        if order_ids or any(row.kind == MAINTENANCE for row in events):
            raise invalid("recorded fills have no order bindings or maintenance authority")
    elif (type(orders) is not OrderExecutionBundle or (not (bar1m or roster) and len(orders.instruments) != 1)
          or len(symbols) != len(orders.instruments)
          or marker.available_at != orders.started_at
          or orders.recorded_reports
          or (not bar1m and (orders.decision_times or orders.algorithm_bundle is not None
              or (orders.liquidity_bundle is not None and not _ordinary_liquidity(orders.liquidity_bundle))))
          or orders.package_bundle is not None
          or orders.business_response_plan is not None or orders.profile.report_mode != "incremental"
          or financial.operations or financial.admission != "model_proposal"):
        raise invalid("hedge orders require scheduled incremental execution on declared linear order books")
    initial_risk = None if orders is None else orders.initial_risk
    if orders is not None and initial_risk is None:
        raise invalid("hedge orders require an initial single-account gross profile")
    capabilities = [CAPABILITY, READBACK_CAPABILITY]
    if orders is not None and orders.profile.submit_latency_ns and any(row.kind == MAINTENANCE for row in events):
        if bar1m:
            raise invalid("delayed hedge IOC requires scheduled orders outside BAR1M")
        if len(financial.accounts) > 1:
            if (len(financial.accounts) != 2 or len(scope) != 2
                    or any(len(row.payload) == 2 for row in setup)
                    or {owner for owner, _ in scope} != set(financial.accounts)):
                raise invalid("delayed hedge IOC requires one side binding per trader in a two-trader gross pool")
            _cross_pool(initial_risk, financial.accounts)
            capabilities.append(POOL_LATENCY_CAPABILITY)
        capabilities.append(MAINTENANCE_LATENCY_CAPABILITY)
    if coin:
        if orders.liquidity_bundle is not None:
            raise invalid("COIN-M hedge requires ordinary scheduled execution")
        capabilities.append(COIN_M_HEDGE_CAPABILITY)
    if roster:
        capabilities.append(POOL_ROSTER_CAPABILITY)
    if bar1m:
        from .liquidity_execution import ModeledBarPathCrossMarketProfileV1

        profile = None if orders.liquidity_bundle is None else orders.liquidity_bundle.profile
        joint = len(orders.instruments) > 1
        if (marker.payload[:2] != (financial.accounts[0], orders.instruments[0].symbol)
                or len(financial.accounts) > (4 if joint else 2)
                or (joint and len(financial.accounts) < 2)
                or (joint and profile is not None and not isinstance(profile, ModeledBarPathCrossMarketProfileV1))):
            raise invalid("BAR1M hedge requires the primary trader and a declared gross pool for multiple markets")
        traders = getattr(profile, "trading_accounts", None)
        if joint and profile is not None and any(account not in (traders or financial.accounts[:1]) for account, _ in scope):
            raise invalid("BAR1M hedge bindings must belong to the declared trading accounts")
        if len({account for account, _ in scope}) == 2:
            capabilities.append(BAR1M_POOL_ROSTER_CAPABILITY)
        if joint:
            capabilities.append(BAR1M_CROSS_MARKET_CAPABILITY)
        bindings = dict(zip(marker.payload[2::2], marker.payload[3::2], strict=True))
        tasks = orders.algorithm_bundle.tasks
        if (tuple(sorted(task.template.side for task in tasks)) not in ((1,), (-1, 1))
                or any(bindings.get(order) != (1 if task.template.side == 1 else 2)
                       for task in tasks for order in range(task.template.order_id,
                                                          task.template.order_id + task.maximum_actions))):
            raise invalid("BAR1M bracket parent and child order IDs must bind their physical leg")
        if len(tasks) == 2:
            capabilities.append(BAR1M_DUAL_BRACKET_CAPABILITY)
        capabilities.append(BAR1M_CAPABILITY)
        detections = sum(row.kind == BAR1M_DETECTION_KIND for row in events)
        if detections:
            capabilities.append(BAR1M_DELAY_CAPABILITY)
            if len(financial.accounts) > 1:
                capabilities.append(BAR1M_POOL_DELAY_CAPABILITY)
            if detections > 1:
                if not joint and len(setup) != 2:
                    raise invalid("multiple delayed mandates require two declared BAR1M hedge traders")
                capabilities.append(BAR1M_POOL_MULTI_DELAY_CAPABILITY)
    # The BAR1M planner converts the preflight gross profiles to CrossGross.
    if len(financial.accounts) > 1 and (not bar1m or orders.liquidity_bundle is not None):
        from .risk import uses_portfolio_margin

        stress = uses_portfolio_margin(initial_risk)
        if stress:
            if bar1m:
                if len(financial.accounts) != 2 or len(orders.instruments) != 1:
                    raise invalid("joint BAR1M hedge requires two accounts and one instrument")
                capabilities.append(BAR_JOINT_CAPABILITY)
            if financial.risk_request is None:
                raise invalid("joint hedge requires matching terminal stress")
            capabilities.extend((JOINT_HEDGE_CAPABILITY, "financial_stream_committed_risk_report_v1"))
        owner_pool = _cross_pool(initial_risk if orders is not None else financial.risk_request,
                                 financial.accounts, joint=stress)
        if (financial.risk_request is not None and
                _cross_pool(financial.risk_request, financial.accounts, joint=stress) != owner_pool):
            raise invalid("terminal hedge risk must retain the settlement pool identity")
        capabilities.append(CROSS_POOL_CAPABILITY)
    elif len(financial.accounts) == 1:
        for request in (financial.risk_request, initial_risk):
            if request is None:
                continue
            if (len(request.profiles) != 1 or request.scenarios
                    or request.profiles[0].account != trader
                    or (not uses_binance_account_margin(request) if coin else (
                        type(request.profiles[0]) is not RiskProfile or request.profiles[0].method != "gross"
                    ))):
                raise invalid("hedge risk requires the single-account gross profile")
    if any(row.kind == ENTITLEMENT and row.available_at > row.economic_at for row in events):
        capabilities.append("historical_funding_entitlement_v1")
    return tuple(capabilities)
