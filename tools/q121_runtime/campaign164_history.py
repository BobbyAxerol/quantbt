"""Cold observation budgets; no financial execution or output-schema change."""
from types import SimpleNamespace


def history_limits(plan: object, *, as_of: int) -> tuple[int, int]:
    """Revalidate typed plans, with a V1-only path for historical hand fixtures."""
    if type(plan) is SimpleNamespace:
        # Keep old literal witnesses independent of quantbt/runtime imports.
        if set(vars(plan)) != {"opening_at", "grid_times", "capture_events", "maximum_snapshots"}:
            raise TypeError("legacy observation fixtures must contain only V1 fields without a schema")
        if type(plan.maximum_snapshots) is not int:
            raise TypeError("maximum_snapshots must be a Python int, not bool or float")
        if not 2 <= plan.maximum_snapshots <= 100_000:
            raise ValueError("legacy maximum_snapshots must be in [2, 100000]")
        if plan.capture_events is not True:
            raise ValueError("complete event-capturing observations are required")
        return plan.maximum_snapshots, 1_000_000

    from quantbt.core.financial_observations import FinancialObservationPlan, FinancialObservationPlanV2

    if type(plan) is FinancialObservationPlanV2:
        plan.validate_horizon(as_of)
        maximum_cells = plan.maximum_cells
    elif type(plan) is FinancialObservationPlan:
        plan.validate_horizon(as_of)
        maximum_cells = 1_000_000
    else:
        raise TypeError("observation plan must be FinancialObservationPlan or FinancialObservationPlanV2")
    if plan.capture_events is not True:
        raise ValueError("complete event-capturing observations are required")
    return plan.maximum_snapshots, maximum_cells
