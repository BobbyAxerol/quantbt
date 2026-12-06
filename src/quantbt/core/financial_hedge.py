"""Versioned, explicit Long/Short inputs to the native financial owner."""
from dataclasses import replace
from typing import Literal

from ..contracts._shared import ContractError
from .carry import CarryEvent
from .financial_replay import FinancialOperation

CAPABILITY = "financial_physical_hedge_v1"
READBACK_CAPABILITY = "financial_physical_hedge_readback_v1"
CROSS_POOL_CAPABILITY = "financial_cross_pool_hedge_v1"
BAR1M_CAPABILITY = "bar1m_physical_hedge_v1"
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
                      sides: tuple[tuple[int, HedgeSide], ...] = ()) -> CarryEvent:
    """Opt into hedge accounting and bind native order IDs for this replay."""
    bindings = tuple(value for order, side in sorted(sides) for value in (order, _side(side)))
    return CarryEvent(SETUP_EVENT_ID, SETUP, (account, symbol, *bindings), started_at,
                      started_at, SETUP_EVENT_ID, 0)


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
    """Bind an immediate maintenance IOC to one side."""
    if type(event) is not CarryEvent or event.kind != "order_maintenance_ioc_v1":
        raise TypeError("expected an immediate order_maintenance_ioc_v1 CarryEvent")
    return replace(event, kind=MAINTENANCE, payload=(*event.payload, _side(position_side)))


def hedge_setup(financial):
    carry = financial.carry_bundle
    return () if carry is None else tuple(row for row in carry.events if row.kind == SETUP)


def bar1m_hedge_profile(financial):
    """The two-currency BAR1M root includes reporting FX, not a second cash wallet."""
    from .liquidity_execution import ModeledBarPathRiskProfileV1

    orders = financial.order_bundle
    return (bool(hedge_setup(financial)) and len(financial.currencies) == 2
            and orders is not None and orders.algorithm_bundle is not None
            and (orders.liquidity_bundle is None
                 or type(orders.liquidity_bundle.profile) is ModeledBarPathRiskProfileV1))


def _ordinary_liquidity(bundle) -> bool:
    from .liquidity_execution import LiquidityExecutionBundle, modeled_bar_path_capabilities
    return type(bundle) is LiquidityExecutionBundle and not modeled_bar_path_capabilities(bundle)


def _cross_pool(request, accounts):
    from .risk import CrossMarginRiskProfileV1

    if (request is None or request.scenarios or request.planner is not None or request.factor_bands
            or len(request.profiles) != len(accounts)
            or any(type(profile) is not CrossMarginRiskProfileV1 for profile in request.profiles)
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
    from .risk import RiskProfile

    events = () if financial.carry_bundle is None else financial.carry_bundle.events
    setup = hedge_setup(financial)
    bar1m = bar1m_hedge_profile(financial)
    if (not setup and not any(row.kind in (ENTITLEMENT, MAINTENANCE) for row in events)
            and not any(row.kind == FILL for row in financial.operations)):
        return ()

    def invalid(reason):
        return ContractError("UNSUPPORTED_FINANCIAL_HEDGE", "financial", reason)

    if len(setup) != 1 or setup[0].event_id != SETUP_EVENT_ID:
        raise invalid("hedge replay requires one root hedge order sides event")
    if (type(financial) is not FinancialAuditedReplayRequestV2
            or not financial.accounts or (len(financial.currencies) != 1 and not bar1m)
            or len(financial.instruments) != 1 or financial.instruments[0].product != "linear"
            or financial.instruments[0].price_domain != "positive"
            or financial.opening_positions or financial.opening_reservations
            or financial.opening_transfer_claims or financial.product_bundle is not None
            or financial.observation_plan is not None):
        raise invalid("hedge replay requires audit and a flat linear root with one settlement currency and no legacy observation plan")
    marker = setup[0]
    if (len(marker.payload) < 2 or len(marker.payload) % 2
            or marker.payload[0] not in financial.accounts
            or marker.economic_at != marker.available_at
            or marker.available_at > financial.as_of):
        raise invalid("invalid hedge root authority")
    if any(row.kind not in (FILL, "fee", "capital") for row in financial.operations):
        raise invalid("hedge root permits only side-aware fills and simple cash operations")
    trader = marker.payload[0]
    if any(row.kind == FILL and row.payload[:2] != (trader, 0) for row in financial.operations):
        raise invalid("hedge fills must belong to the declared trader and instrument")
    allowed = {SETUP, ENTITLEMENT, MAINTENANCE, "funding_payment", "mark"}
    if bar1m:
        allowed.add("fx")
    if any(row.kind not in allowed for row in events):
        raise invalid("carry action is outside the hedge profile")
    if any(row.kind == ENTITLEMENT and row.payload[:2] != (trader, 0) for row in events):
        raise invalid("hedge funding must belong to the declared trader and instrument")
    entitlements = {row.event_id for row in events if row.kind == ENTITLEMENT}
    bill_sources = {}
    bill_sequences = {}
    for row in (row for row in events if row.kind == "funding_payment"):
        if len(row.payload) != 1 or row.payload[0] not in entitlements:
            raise invalid("funding payments require a side-aware entitlement in the root")
        source = bill_sources.setdefault(row.available_at, row.source_id)
        prior = bill_sequences.setdefault((row.source_id, row.source_sequence), row)
        if source != row.source_id or prior != row:
            raise invalid("same-clock hedge funding bills require a single source sequence")
    orders = financial.order_bundle
    if orders is None:
        if marker.payload[1:] != (0,) or any(row.kind == MAINTENANCE for row in events):
            raise invalid("recorded fills have no order bindings or maintenance authority")
    elif (type(orders) is not OrderExecutionBundle or len(orders.instruments) != 1
          or orders.instruments[0].symbol != marker.payload[1]
          or marker.available_at != orders.started_at
          or orders.recorded_reports
          or (not bar1m and (orders.decision_times or orders.algorithm_bundle is not None
              or (orders.liquidity_bundle is not None and not _ordinary_liquidity(orders.liquidity_bundle))))
          or orders.package_bundle is not None
          or orders.business_response_plan is not None or orders.profile.report_mode != "incremental"
          or financial.operations or financial.admission != "model_proposal"):
        raise invalid("hedge orders require scheduled incremental execution on one linear order book")
    initial_risk = None if orders is None else orders.initial_risk
    if orders is not None and initial_risk is None:
        raise invalid("hedge orders require an initial single-account gross profile")
    capabilities = [CAPABILITY, READBACK_CAPABILITY]
    if bar1m:
        if marker.payload[0] != financial.accounts[0] or len(financial.accounts) > 2:
            raise invalid("BAR1M hedge requires the primary trader and at most one collateral-only member")
        bindings = dict(zip(marker.payload[2::2], marker.payload[3::2], strict=True))
        tasks = orders.algorithm_bundle.tasks
        if (len(tasks) != 1 or any(bindings.get(order) != 1
                for order in range(tasks[0].template.order_id,
                                   tasks[0].template.order_id + tasks[0].maximum_actions))):
            raise invalid("BAR1M bracket parent and child order IDs must bind the Long leg")
        capabilities.append(BAR1M_CAPABILITY)
    # The BAR1M planner converts the preflight gross profiles to CrossGross.
    if len(financial.accounts) > 1 and (not bar1m or orders.liquidity_bundle is not None):
        owner_pool = _cross_pool(initial_risk if orders is not None else financial.risk_request,
                                 financial.accounts)
        if financial.risk_request is not None and _cross_pool(financial.risk_request, financial.accounts) != owner_pool:
            raise invalid("terminal hedge risk must retain the settlement pool identity")
        capabilities.append(CROSS_POOL_CAPABILITY)
    elif len(financial.accounts) == 1:
        for request in (financial.risk_request, initial_risk):
            if request is None:
                continue
            if (len(request.profiles) != 1 or request.scenarios
                    or type(request.profiles[0]) is not RiskProfile
                    or request.profiles[0].account != trader
                    or request.profiles[0].method != "gross"):
                raise invalid("hedge risk requires the single-account gross profile")
    if any(row.kind == ENTITLEMENT and row.available_at > row.economic_at for row in events):
        capabilities.append("historical_funding_entitlement_v1")
    return tuple(capabilities)
