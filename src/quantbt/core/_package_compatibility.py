"""Cold ingress identity checks shared by every financial-order route."""
from .package_execution import PackageExecutionBundle, PackageTrade


def validate_package_combinations(bundle):
    packages = bundle.package_bundle
    if type(packages) is not PackageExecutionBundle:
        raise TypeError("package_bundle must be a PackageExecutionBundle")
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
    if any(event.available_at < bundle.started_at for event in events):
        raise ValueError("package observation precedes order setup")
    return events
