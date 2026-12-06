"""Read-only admission of ordered flow boundary valuations for one interval."""
from dataclasses import dataclass

from quantbt.metrics.reporting.flow_units import ExactBoundary

from .contracts import number
from .errors import EvidenceError
from .normalization_inputs import clock, external_amount


@dataclass(frozen=True)
class BoundaryBatch:
    next_cursor: int
    boundaries: tuple
    flows: tuple
    physical_marks: tuple
    external_flow: float
    reasons: tuple


def collect_boundaries(flows, cursor, previous, point, fx, manifest, plan):
    boundaries, accepted, physical, reasons, external = [], [], [], [], 0.
    while cursor < len(flows) and clock(flows[cursor]) <= clock(point):
        flow = flows[cursor]
        cursor += 1
        if previous is None or clock(flow) <= clock(previous):
            reasons.append("FLOW_OUTSIDE_OBSERVED_BOUNDARY")
            continue
        if flow["available_at_ns"] > min(plan.asof_ns, point["available_at_ns"]):
            reasons.append("FLOW_NOT_AVAILABLE_AT_VALUATION")
            continue
        try:
            amount = external_amount(flow, manifest)
            if amount or flow["pre_equity"] is not None and flow["post_equity"] is not None:
                rate, fx_available_at = fx.at(flow["time_ns"], flow["available_at_ns"])
                available_at = max(flow["available_at_ns"], fx_available_at)
                pre, post = number(flow["pre_equity"]), number(flow["post_equity"])
                investment = flow["kind"] in {"FUNDING", "FEE", "INTEREST", "REWARD", "PNL", "BORROW_PRINCIPAL"}
                before, after, amount_report = number(pre*rate), number(post*rate), number(amount*rate)
                boundaries.append(ExactBoundary(before, after, amount_report, investment))
                accepted.append(flow)
                physical.extend(((flow["time_ns"], before, available_at),
                                 (flow["time_ns"], after, available_at)))
                external = number(external + amount_report)
        except (EvidenceError, OverflowError) as error:
            reasons.append(str(error))
    return BoundaryBatch(cursor, tuple(boundaries), tuple(accepted), tuple(physical), external, tuple(reasons))
