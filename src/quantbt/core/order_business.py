"""Declared modeled order responses; no fills, postings or execution callbacks.

These immutable inputs select the response authority for named commands only.
Native admission, actual command/revision binding and lifecycle transitions stay
canonical. Future responses are not observations available to a strategy.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, TYPE_CHECKING, get_args

from .order_execution import _choice, _event, _integer, _I64_MIN, _I64_MAX, _tuple

if TYPE_CHECKING:
    from .order_execution import OrderExecutionBundle

__all__ = ["OrderBusinessResponse", "OrderBusinessResponsePlan", "OrderMaintenanceBusinessResponse"]

STREAM_FRONTIER_CAPABILITY = "financial_stream_business_frontier_v1"
MAINTENANCE_RESPONSE_CAPABILITY = "order_maintenance_business_response_v1"
AMEND_RESPONSE_CAPABILITY = "order_business_amend_responses_v1"
BusinessOutcome = Literal["place_accepted", "place_rejected", "cancel_accepted", "cancel_rejected",
                          "amend_accepted", "amend_rejected", "place_rate_limited"]
BUSINESS_RESPONSE_OUTCOMES = get_args(BusinessOutcome)


@dataclass(frozen=True, slots=True, kw_only=True)
class OrderBusinessResponse:
    """One identified business outcome, never a quantity or financial fact.

    Event/source namespaces match the existing external order events. All four
    clocks are explicit int64 UTC nanoseconds. Provenance belongs to the plan,
    not to a caller-supplied claim that an individual response is historical.
    Selected commands pass local preflight at dispatch, then defer their canonical
    acknowledgement to effective_at. Responses never control fills; unselected
    commands retain their existing latency and acknowledgement model.
    V1 requires effective_at == available_at because the exchange owner mutates
    at availability; client received_at remains independently declared.
    """

    event_id: int
    source_id: int
    source_sequence: int
    economic_at: int
    effective_at: int
    available_at: int
    received_at: int
    microstep: int = 0
    command_id: int
    order_id: int
    revision_id: int
    outcome: BusinessOutcome

    def __post_init__(self) -> None:
        _event(self)
        _integer(self.effective_at, "effective_at", _I64_MIN, _I64_MAX)
        if not self.economic_at <= self.effective_at <= self.available_at <= self.received_at:
            raise ValueError("response times must satisfy economic_at <= effective_at <= available_at <= received_at")
        if self.effective_at != self.available_at:
            raise ValueError("unsupported delayed exchange effect: effective_at must equal available_at in business responses v1")
        _integer(self.command_id, "command_id")
        _integer(self.order_id, "order_id", high=_I64_MAX)
        _integer(self.revision_id, "revision_id")
        _choice(self.outcome, "outcome", BUSINESS_RESPONSE_OUTCOMES)


@dataclass(frozen=True, slots=True, kw_only=True)
class OrderMaintenanceBusinessResponse(OrderBusinessResponse):
    """Modeled place response conditional on admission of one native maintenance IOC."""

    maintenance_event_id: int

    def __post_init__(self) -> None:
        OrderBusinessResponse.__post_init__(self)
        _integer(self.maintenance_event_id, "maintenance_event_id", 1, (1 << 56) - 1)
        _choice(self.outcome, "maintenance outcome", ("place_accepted", "place_rejected"))
        if self.revision_id != 0:
            raise ValueError("maintenance business response must bind native revision 0")


@dataclass(frozen=True, slots=True, kw_only=True)
class OrderBusinessResponsePlan:
    """Bounded explicit modeled inputs and optional immutable frontier capture.

    An empty tuple supports frontier-only capture, including native child expiry.
    Exact event retries are retained for the native clock's existing deduplication;
    each selected command has only one authoritative response identity. Unselected
    commands keep the default native response model.
    """

    responses: tuple[OrderBusinessResponse | OrderMaintenanceBusinessResponse, ...]
    capture_frontiers: bool = True
    maximum_frontiers: int = 4096
    schema_version: int = field(default=1, init=False)
    fidelity: Literal["declared_modeled_business_responses_v1"] = field(
        default="declared_modeled_business_responses_v1", init=False)

    def __post_init__(self) -> None:
        _tuple(self.responses, "responses", OrderBusinessResponse, 4096)
        if type(self.capture_frontiers) is not bool:
            raise TypeError("capture_frontiers must be bool")
        _integer(self.maximum_frontiers, "maximum_frontiers", 1, 4096)
        if not self.responses and not self.capture_frontiers:
            raise ValueError("empty responses require capture_frontiers=True")
        _integer(self.schema_version, "schema_version", 1, 1)
        _choice(self.fidelity, "fidelity", ("declared_modeled_business_responses_v1",))
        by_event = {}
        by_source = {}
        by_command = {}
        for response in self.responses:
            if type(response) not in (OrderBusinessResponse, OrderMaintenanceBusinessResponse):
                raise TypeError("responses must contain exact order business response records")
            response.__post_init__()
            for identities, key, label in (
                (by_event, response.event_id, "event_id"),
                (by_source, (response.source_id, response.source_sequence), "source identity"),
                (by_command, response.command_id, "command_id"),
            ):
                previous = identities.setdefault(key, response)
                if previous != response:
                    raise ValueError(f"conflicting business response {label}")

    def validate_bundle(self, bundle: OrderExecutionBundle) -> None:
        """Check declared identities, not whether future native commands occur.

        Generated IDs bind to their owner's reserved ranges, not an inferred
        action ordinal. Runtime must still verify the emitted action, revision,
        dispatch clock and local admission before applying a response.
        """
        from .package_execution import PackageTrade

        self.__post_init__()
        if bundle.recorded_reports:
            raise ValueError("recorded_reports cannot mix with business_response_plan")
        if not self.responses:
            return
        external_events = [bundle.scheduled_commands, bundle.opportunities, bundle.definition_events]
        generated = []
        if bundle.liquidity_bundle is not None:
            external_events.append(bundle.liquidity_bundle.events)
        if bundle.algorithm_bundle is not None:
            external_events.append(bundle.algorithm_bundle.observations)
            for task in bundle.algorithm_bundle.tasks:
                generated.append((
                    task.command_id_base, task.command_id_base + task.maximum_actions,
                    task.template.order_id, task.template.order_id + task.maximum_actions,
                    task.template.revision_id, task.template.revision_id + task.maximum_actions,
                    task.submit_at,
                ))
        if bundle.package_bundle is not None:
            packages = bundle.package_bundle
            external_events.extend((packages.quotes, packages.risk_updates, packages.hedge_updates))
            for plan in packages.plans:
                for node in plan.nodes:
                    if type(node) is PackageTrade:
                        command = node.command
                        command_count = plan.maximum_steps + plan.maximum_attempts + 32
                        generated.append((
                            command.command_id, command.command_id + command_count,
                            command.order_id, command.order_id + plan.maximum_attempts + 2,
                            command.revision_id, command.revision_id + command_count,
                            plan.starts_at,
                        ))
        event_ids = {row.event_id for rows in external_events for row in rows}
        source_ids = {(row.source_id, row.source_sequence) for rows in external_events for row in rows}
        scheduled = {}
        for row in bundle.scheduled_commands:
            previous = scheduled.setdefault(row.command.command_id, row)
            if previous.command != row.command:
                raise ValueError("conflicting scheduled command_id in business response plan")
            if row.received_at < previous.received_at:
                scheduled[row.command.command_id] = row
        for response in self.responses:
            if response.event_id in event_ids:
                raise ValueError("business response event_id overlaps another order input")
            if (response.source_id, response.source_sequence) in source_ids:
                raise ValueError("business response source identity overlaps another order input")
            if response.available_at < bundle.started_at:
                raise ValueError("business response available_at must not precede started_at")
            if response.effective_at < bundle.started_at:
                raise ValueError("business response effective_at must not precede started_at")
            if response.microstep > bundle.max_microstep:
                raise ValueError("business response microstep exceeds max_microstep")
            row = scheduled.get(response.command_id)
            if type(response) is OrderMaintenanceBusinessResponse:
                if row is not None or any(start <= response.command_id <= end for start, end, *_ in generated):
                    raise ValueError("maintenance response command overlaps another order owner")
                continue  # The financial request binds the external carry mandate.
            if row is not None:
                command = row.command
                expected_action = response.outcome.split("_", 1)[0]
                if command.action != expected_action or command.order_id != response.order_id:
                    raise ValueError("business response must match scheduled command action/order_id")
                if command.action in ("place", "amend") and command.revision_id != response.revision_id:
                    raise ValueError("business response must match scheduled command revision_id")
                if response.economic_at < row.received_at:
                    raise ValueError("business response must not precede command dispatch")
                if response.effective_at <= row.received_at:
                    raise ValueError("business response v1 requires effective_at after command dispatch; same-clock acknowledgement unsupported")
                continue
            owners = [item for item in generated if item[0] <= response.command_id <= item[1]]
            if not owners:
                raise ValueError("business response command_id has no declared command namespace")
            _, _, order_start, order_end, revision_start, revision_end, submit_at = owners[0]
            if not order_start <= response.order_id <= order_end:
                raise ValueError("business response order_id must belong to the command owner")
            if not revision_start <= response.revision_id <= revision_end:
                raise ValueError("business response revision_id exceeds the command owner's range")
            if response.economic_at < submit_at:
                raise ValueError("business response must not precede owner submission")
            if response.effective_at <= submit_at:
                raise ValueError("business response v1 requires effective_at after owner submission; same-clock acknowledgement unsupported")


def required_order_capabilities(bundle: OrderExecutionBundle) -> tuple[str, ...]:
    """Additive Packet A requirements shared by direct and envelope ingress."""
    from .liquidity_execution import (
        MARKET_LIFECYCLE_CAPABILITY, PACKAGE_STP_POSITION_CLOSE_CAPABILITY,
        PACKAGE_SYNTHETIC_DEPTH_STP_CAPABILITY, SyntheticDepthStpBundleV1,
    )
    from .order_algorithms import AlgorithmBracket, AlgorithmBracketV2
    from .package_execution import (
        PACKAGE_ATOMIC_MULTI_CURRENCY_CAPABILITY, PACKAGE_CASH_BUDGET_CAPABILITY,
        PACKAGE_ATOMIC_NET_OUTPUT_CAPABILITY, SIM_ACCOUNT_ATOMIC_NET_OUTPUT,
        SIM_ACCOUNT_ATOMIC_MULTI_CURRENCY, PackageExecutionBundleV3, PackageTrade,
    )

    required = set()
    if type(bundle.package_bundle) is PackageExecutionBundleV3:
        required.add(PACKAGE_CASH_BUDGET_CAPABILITY)
    if bundle.package_bundle is not None and any(
        plan.policy == SIM_ACCOUNT_ATOMIC_MULTI_CURRENCY for plan in bundle.package_bundle.plans
    ):
        required.add(PACKAGE_ATOMIC_MULTI_CURRENCY_CAPABILITY)
    if bundle.package_bundle is not None and any(
        plan.policy == SIM_ACCOUNT_ATOMIC_NET_OUTPUT for plan in bundle.package_bundle.plans
    ):
        required.add(PACKAGE_ATOMIC_NET_OUTPUT_CAPABILITY)
    plan = bundle.business_response_plan
    liquidity = bundle.liquidity_bundle
    if type(liquidity) is SyntheticDepthStpBundleV1 and bundle.package_bundle is not None:
        required.add(PACKAGE_SYNTHETIC_DEPTH_STP_CAPABILITY)
        position_symbols = {row.symbol for row in bundle.instruments if row.kind == "position"}
        if any(type(node) is PackageTrade and node.command.reduce_only and node.command.symbol in position_symbols
               for plan in bundle.package_bundle.plans for node in plan.nodes):
            required.add(PACKAGE_STP_POSITION_CLOSE_CAPABILITY)
    if (
        (liquidity is not None and any(event.kind == "market_halt" for event in liquidity.events))
        or (plan is not None and any(row.outcome == "place_rate_limited" for row in plan.responses))
    ):
        required.add(MARKET_LIFECYCLE_CAPABILITY)
    if plan is not None:
        required.add("order_business_responses_v1")
        if any(row.outcome.startswith("amend_") for row in plan.responses):
            required.add(AMEND_RESPONSE_CAPABILITY)
        if any(type(row) is OrderMaintenanceBusinessResponse for row in plan.responses):
            required.add(MAINTENANCE_RESPONSE_CAPABILITY)
        if plan.capture_frontiers:
            required.add("order_report_frontiers_v1")
    if bundle.algorithm_bundle is not None and any(
        type(task.policy) in (AlgorithmBracket, AlgorithmBracketV2) and getattr(task.policy, "stop_expires_at", None) is not None
        for task in bundle.algorithm_bundle.tasks
    ):
        required.add("order_protective_expiry_v1")
    return tuple(sorted(required))
