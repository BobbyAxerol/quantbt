"""Read-only admission of ordered flow boundary valuations for one interval."""
from dataclasses import dataclass

from quantbt.metrics.reporting.flow_units import ExactBoundary

from .contracts import number
from .errors import EvidenceError
from .normalization_inputs import clock, external_amount, reporting_amount


@dataclass(frozen=True)
class BoundaryBatch:
    next_cursor: int
    boundaries: tuple
    flows: tuple
    physical_marks: tuple
    physical_marks_complete: bool
    external_flow: float
    reasons: tuple


def collect_boundaries(flows, cursor, previous, point, fx, manifest, plan):
    boundaries, accepted, physical, reasons, external = [], [], [], [], 0.
    physical_marks_complete = True
    while cursor < len(flows) and clock(flows[cursor]) <= clock(point):
        flow = flows[cursor]
        cursor += 1
        if previous is None or clock(flow) <= clock(previous):
            reasons.append("FLOW_OUTSIDE_OBSERVED_BOUNDARY")
            physical_marks_complete = False
            continue
        if flow["available_at_ns"] > min(plan.asof_ns, point["available_at_ns"]):
            reasons.append("FLOW_NOT_AVAILABLE_AT_VALUATION")
            physical_marks_complete = False
            continue
        before_mark_count = len(physical)
        try:
            amount = external_amount(flow, manifest)
            has_pre_mark = flow["pre_equity"] is not None
            has_post_mark = flow["post_equity"] is not None
            if amount or has_pre_mark and has_post_mark:
                rate, fx_available_at = fx.at(flow["time_ns"], flow["available_at_ns"])
                available_at = max(flow["available_at_ns"], fx_available_at)
                pre, post = number(flow["pre_equity"]), number(flow["post_equity"])
                investment = flow["kind"] in {"FUNDING", "FEE", "INTEREST", "REWARD", "PNL", "BORROW_PRINCIPAL"}
                before, after, amount_report = (reporting_amount(value, rate)
                                                for value in (pre, post, amount))
                boundaries.append(ExactBoundary(before, after, amount_report, investment))
                accepted.append(flow)
                physical.extend(((flow["time_ns"], before, available_at),
                                 (flow["time_ns"], after, available_at)))
                external = number(external + amount_report)
            elif has_pre_mark or has_post_mark:
                physical_marks_complete = False
        except (EvidenceError, OverflowError) as error:
            if len(physical) == before_mark_count:
                physical_marks_complete = False
            reasons.append(str(error))
    return BoundaryBatch(cursor, tuple(boundaries), tuple(accepted), tuple(physical),
                         physical_marks_complete, external, tuple(reasons))
