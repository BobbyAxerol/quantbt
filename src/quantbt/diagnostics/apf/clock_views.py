"""Explicit contiguous return-clock views; never fill or average observations."""

from quantbt.metrics.reporting.flow_units import exact_interval
from quantbt.mode5.dossier.records import Record

from .contracts import integer
from .errors import EvidenceError


def resample_returns(panel, boundaries):
    """Reclock qualified unit NAV and propagate availability from its source rows."""
    if not isinstance(panel, Record) or panel.data.get("schema") != "quantbt.canonical_return_panel.v1":
        raise EvidenceError("canonical return panel required")
    if type(boundaries) is not tuple or len(boundaries) < 2:
        raise EvidenceError("explicit immutable UTC nanosecond boundary grid required")
    for value in boundaries:
        integer(value)
    if any(a >= b for a,b in zip(boundaries, boundaries[1:])):
        raise EvidenceError("strictly ordered target clock required")
    source = panel.data["rows"]
    marks = {row["period_end_ns"]: row for row in source}
    rows = [row for row in source if row["period_start_ns"] < row["period_end_ns"]]
    output, cursor = [], 0
    for start, end in zip(boundaries, boundaries[1:]):
        while cursor < len(rows) and rows[cursor]["period_end_ns"] <= start:
            cursor += 1
        selected = []
        while cursor < len(rows) and rows[cursor]["period_start_ns"] < end:
            selected.append(rows[cursor])
            cursor += 1
        reasons = []
        if (not selected or selected[0]["period_start_ns"] != start or selected[-1]["period_end_ns"] != end
                or any(a["period_end_ns"] != b["period_start_ns"] for a,b in zip(selected, selected[1:]))):
            reasons.append("INCOMPLETE_CONTIGUOUS_COVERAGE")
        if any(r["simple_net_return"] is None or r["reasons"] for r in selected):
            reasons.append("INVALID_SOURCE_INTERVAL")
        if len({r["segment_id"] for r in selected}) != 1 or len({r["data_role"] for r in selected}) != 1:
            reasons.append("SEGMENT_OR_DATA_ROLE_BOUNDARY")
        opening = marks.get(start)
        simple, log, available_at = None, None, None
        if opening is not None and selected:
            dependencies = (opening, *selected)
            # Panels retained before the receipt-clock correction can still
            # supply values. Their raw mark clocks cannot qualify causal use.
            if all(type(row.get("valuation_available_at_ns")) is int
                   and type(row.get("available_at_ns")) is int for row in dependencies):
                available_at = max(row["available_at_ns"] for row in dependencies)
        if not reasons:
            if (opening is None or opening["segment_id"] != selected[0]["segment_id"]
                    or opening.get("unit_nav") is None or opening["unit_nav"] <= 0
                    or selected[-1].get("unit_nav") is None):
                reasons.append("UNIT_NAV_BOUNDARY_UNAVAILABLE")
            else:
                try:
                    interval = exact_interval(1., opening["unit_nav"], selected[-1]["unit_nav"], ())
                except ValueError as error:
                    reasons.append("NUMERIC_OVERFLOW" if str(error) == "UNITIZATION_NUMERIC_OVERFLOW" else str(error))
                else:
                    simple = interval.simple_return
                    if all(row["log_net_return"] is not None for row in selected):
                        log = interval.log_return
        output.append(dict(period_start_ns=start, period_end_ns=end, available_at_ns=available_at, simple_net_return=simple,
            log_net_return=log, log_reason=None if log is not None else "INVALID_LOG_OR_SOURCE_SUPPORT",
            reasons=reasons, source_intervals=len(selected)))
    return Record.of(dict(schema="quantbt.apf_return_clock_view.v1", source_panel=panel.identity,
                          boundaries=boundaries, rows=output, policy="QUALIFIED_UNIT_NAV_RATIO_NO_FILL"))
