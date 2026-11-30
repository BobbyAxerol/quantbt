"""Opt-in recorded executions with modeled bracket commands, not a new ledger."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from .order_execution import OrderExecutionBundle

__all__ = ["RecordedAlgorithmOrderBundleV2"]
CAPABILITY = "order_recorded_algorithms_v1"


@dataclass(frozen=True, slots=True, kw_only=True)
class RecordedAlgorithmOrderBundleV2(OrderExecutionBundle):
    """Recorded operations alone own fills; task acceptance remains modeled.

    Corrections, synthetic matching, base-asset spot fees and immediate TIFs
    require another qualified policy. Schema1 and its serialized shape stay
    unchanged. An old native reader must reject this explicit schema2 variant.
    """

    execution_source: Literal["execution_facts_v1"] = field(default="execution_facts_v1", init=False)
    schema_version: int = field(default=2, init=False)


def validate_bundle(bundle: OrderExecutionBundle) -> bool:
    """Validate source compatibility, without applying reports or calculating PnL."""
    from .order_algorithms import ExecutionAlgorithmBundle
    from .order_contingent import ActualFillBracket

    active = type(bundle) is RecordedAlgorithmOrderBundleV2
    if not active and not bundle.recorded_reports:
        return False
    if active:
        if bundle.schema_version != 2 or type(bundle.schema_version) is not int:
            raise ValueError("recorded algorithm bundle requires schema_version=2")
        if bundle.execution_source != "execution_facts_v1":
            raise ValueError("recorded algorithm bundle requires execution_facts_v1")
        if (not bundle.recorded_reports or type(bundle.algorithm_bundle) is not ExecutionAlgorithmBundle
                or not bundle.algorithm_bundle.tasks):
            raise ValueError("recorded algorithm bundle requires reports and nonempty algorithm tasks")
    if (bundle.opportunities or bundle.liquidity_bundle is not None or bundle.package_bundle is not None
            or bundle.business_response_plan is not None or (bundle.algorithm_bundle is not None and not active)):
        raise ValueError("recorded_reports cannot mix with synthetic execution inputs")
    if bundle.fee_profiles or bundle.definition_events:
        raise ValueError("recorded fee-volume/definition revisions are not supported")
    if any(row.mode != bundle.profile.report_mode for row in bundle.recorded_reports):
        raise ValueError("recorded report mode must match profile.report_mode")
    if any(row.command.demand_unit not in (None, "lots") for row in bundle.scheduled_commands):
        raise ValueError("recorded reports require lots-based commands")
    if not active:
        return False
    from .order_recorded import OrderExecutionRecordedCorrectionBatchV1, OrderExecutionRecordedCorrectionGroupV1
    if any(type(row) in (OrderExecutionRecordedCorrectionBatchV1, OrderExecutionRecordedCorrectionGroupV1)
           for row in bundle.recorded_reports):
        raise ValueError("recorded algorithm v2 does not support report corrections")
    for task in bundle.algorithm_bundle.tasks:
        if type(task.policy) is not ActualFillBracket:
            raise ValueError("recorded algorithm v2 supports only ActualFillBracket")
    commands = [task.template for task in bundle.algorithm_bundle.tasks]
    commands.extend(row.command for row in bundle.scheduled_commands if row.command.action == "place")
    if any(command.tif not in {"gtc", "gtd"} or command.post_only for command in commands):
        raise ValueError("recorded algorithm v2 requires GTC/GTD without post-only")
    bases = {item.base for item in bundle.instruments if item.kind == "spot"}
    for row in bundle.recorded_reports:
        if row.report_revision or row.previous_report_id is not None:
            raise ValueError("recorded algorithm v2 does not support report corrections")
        operation = row.operation
        if operation is None:
            continue
        if operation.kind not in {"spot_fill", "position_fill"} or operation.replacement is not None:
            raise ValueError("recorded algorithm v2 requires original fill operations")
        if any(currency in bases and count != 0 for currency, count, _ in operation.fees):
            raise ValueError("recorded algorithm v2 does not support nonzero spot base fees")
    return True


def required_capabilities(request) -> tuple[str, ...]:
    """Also reject competing fill/correction ingress before native construction."""
    bundle = getattr(request, "order_bundle", None)
    if isinstance(bundle, RecordedAlgorithmOrderBundleV2) and type(bundle) is not RecordedAlgorithmOrderBundleV2:
        raise TypeError("recorded algorithm v2 requires the exact bundle class")
    if type(bundle) is not RecordedAlgorithmOrderBundleV2:
        return ()
    validate_bundle(bundle)
    if request.product_bundle is not None:
        raise ValueError("recorded algorithm v2 does not support product-managed position lifecycle")
    for operation in request.operations:
        if operation.kind in {"spot_fill", "position_fill", "correction"} or operation.replacement is not None:
            raise ValueError("recorded algorithm v2 requires recorded_reports as the sole fill authority")
    return (CAPABILITY,)
