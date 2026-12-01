"""Explicit immediate maintenance authority on a native linear position."""
from .carry import CarryBundle, CarryEvent
from .order_business import OrderMaintenanceBusinessResponse
from .order_execution import OrderExecutionBundle, _integer, _I64_MAX, _I64_MIN, _U32_MAX
from .order_risk_observations import OrderRiskObservationPlanV2
from .risk import CrossMarginRiskProfileV1

KIND = "order_maintenance_ioc_v1"
CAPABILITY = KIND
LATENCY_CAPABILITY = "order_maintenance_latency_v1"


def maintenance_check(*, event_id: int, source_id: int, source_sequence: int, at: int,
                      account: int, symbol: int, order_id: int, task_id: int,
                      command_id: int, maximum_lots: int, limit_ticks: int,
                      causes: tuple[int, ...] = ()) -> CarryEvent:
    """Authorize one IOC attempt at the declared committed-risk frontier."""
    row = CarryEvent(event_id, KIND, (account, symbol, order_id, task_id, command_id,
        maximum_lots, limit_ticks), at, at, source_id, source_sequence,
        received_at=at, causes=causes)
    _validate_event(row)
    return row


def _validate_event(row):
    if type(row) is not CarryEvent or row.kind != KIND or type(row.payload) is not tuple or len(row.payload) != 7:
        raise ValueError("maintenance IOC expects an exact carry event with seven payload integers")
    account, symbol, order, task, command, lots, price = row.payload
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


def required_capabilities(request):
    carry = request.carry_bundle
    events = (tuple(row for row in carry.events if getattr(row, "kind", None) == KIND)
              if type(carry) is CarryBundle and type(carry.events) is tuple else ())
    orders = request.order_bundle
    plan = orders.business_response_plan if type(orders) is OrderExecutionBundle else None
    responses = (() if plan is None else tuple(row for row in plan.responses
                 if type(row) is OrderMaintenanceBusinessResponse))
    if not events:
        if responses:
            raise ValueError("maintenance business response requires a declared maintenance IOC mandate")
        return ()
    if (type(orders) is not OrderExecutionBundle or orders.initial_risk is None
            or type(orders.risk_observation_plan) is not OrderRiskObservationPlanV2
            or request.admission != "model_proposal" or request.product_bundle is not None
            or orders.recorded_reports or orders.package_bundle is not None
            or orders.algorithm_bundle is not None
            or orders.decision_times
            or orders.profile.report_mode != "incremental"):
        raise ValueError("maintenance IOC requires static modeled incremental orders with live V2 gross risk")
    occupied_orders = {row.command.order_id for row in orders.scheduled_commands}
    occupied_tasks = {row.command.task_id for row in orders.scheduled_commands if row.command.action == "place"}
    occupied_commands = {row.command.command_id for row in orders.scheduled_commands}
    symbols = {binding.symbol:binding for binding in orders.instruments}
    rules = {profile.account:profile for profile in orders.initial_risk.profiles}
    seen_events = {}
    occupied_frontiers = set()
    for event in events:
        _validate_event(event)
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
                or request.instruments[binding.instrument].product != "linear" or profile is None
                or event.available_at < orders.started_at):
            raise ValueError("maintenance IOC must bind an owned linear position and gross risk")
        group = (True,profile.pool_id) if type(profile) is CrossMarginRiskProfileV1 else (False,account)
        key = group, event.available_at
        if key in occupied_frontiers or order in occupied_orders or task in occupied_tasks or command in occupied_commands:
            raise ValueError("maintenance IOC identities and risk-group frontiers must be distinct")
        occupied_frontiers.add(key)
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
    return (CAPABILITY,)
