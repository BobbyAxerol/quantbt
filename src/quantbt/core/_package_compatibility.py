"""Cold ingress identity checks shared by every financial-order route."""
from .package_execution import PackageExecutionBundle, PackageExecutionBundleV2, PackageExecutionBundleV3, PackageTrade


def validate_package_combinations(bundle):
    packages = bundle.package_bundle
    package_type = type(packages)
    if package_type not in (PackageExecutionBundle, PackageExecutionBundleV2, PackageExecutionBundleV3):
        raise TypeError("package_bundle must be an exact PackageExecutionBundle, V2 or V3")
    if package_type is not PackageExecutionBundle:
        package_type.__post_init__(packages)
    symbols = {item.symbol for item in bundle.instruments}
    ranges = []
    for plan in packages.plans:
        if plan.starts_at < bundle.started_at:
            raise ValueError("package starts before order setup")
        for node in plan.nodes:
            if type(node) is not PackageTrade:
                continue
            c = node.command
            if c.symbol not in symbols:
                raise ValueError("package trade symbol must bind an order instrument")
            cs, ce = c.command_id, c.command_id + plan.maximum_steps + plan.maximum_attempts + 32
            os, oe = c.order_id, c.order_id + plan.maximum_attempts + 2
            ranges.append((cs, ce, os, oe))
            for row in bundle.scheduled_commands:
                command = row.command
                if cs <= command.command_id <= ce or command.action != "cancel" and os <= command.order_id <= oe:
                    raise ValueError("external command overlaps package-owned namespace")
            if bundle.algorithm_bundle is not None:
                for task in bundle.algorithm_bundle.tasks:
                    if (cs <= task.command_id_base + task.maximum_actions and task.command_id_base <= ce
                            or os <= task.template.order_id + task.maximum_actions and task.template.order_id <= oe):
                        raise ValueError("package overlaps execution-algorithm namespace")
    events = tuple(getattr(packages, "quotes", ())) + tuple(getattr(packages, "risk_updates", ())) + tuple(getattr(packages, "hedge_updates", ()))
    if type(packages) is PackageExecutionBundleV2:
        events += packages.parent_controls.commands
        identities = {}
        sources = {}
        other = (bundle.scheduled_commands, bundle.opportunities, bundle.recorded_reports,
                 bundle.definition_events,
                 () if bundle.liquidity_bundle is None else bundle.liquidity_bundle.events,
                 () if bundle.algorithm_bundle is None else bundle.algorithm_bundle.observations,
                 () if bundle.business_response_plan is None else bundle.business_response_plan.responses)
        for group in (events, *other):
            if type(group) is not tuple:
                raise TypeError("parent-control transport groups must be immutable tuples")
            for event in group:
                if event.event_id in identities and identities[event.event_id] != event:
                    raise ValueError("parent-control event_id conflicts with another order source")
                key = (event.source_id, event.source_sequence)
                if key in sources and sources[key] != event.event_id:
                    raise ValueError("parent-control source sequence conflicts with another order source")
                identities[event.event_id] = event
                sources[key] = event.event_id
    if any(event.available_at < bundle.started_at for event in events):
        raise ValueError("package observation precedes order setup")
    return events
