"""Explicit contiguous return-clock views; never fill or average observations."""
import math

from quantbt.mode5.dossier.records import Record

from .contracts import integer
from .errors import EvidenceError


def resample_returns(panel, boundaries):
    if not isinstance(panel, Record) or panel.data.get("schema") != "quantbt.canonical_return_panel.v1":
        raise EvidenceError("canonical return panel required")
    if type(boundaries) is not tuple or len(boundaries) < 2:
        raise EvidenceError("explicit immutable UTC nanosecond boundary grid required")
    for value in boundaries:
        integer(value)
    if any(a >= b for a,b in zip(boundaries, boundaries[1:])):
        raise EvidenceError("strictly ordered target clock required")
    data = panel.data
    rows = [r for r in data["rows"] if r["period_start_ns"] < r["period_end_ns"]]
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
        simple = math.prod(1+r["simple_net_return"] for r in selected)-1 if not reasons else None
        log = sum(r["log_net_return"] for r in selected) if not reasons and all(r["log_net_return"] is not None for r in selected) else None
        if simple is not None and not math.isfinite(simple):
            simple, log = None, None
            reasons.append("NUMERIC_OVERFLOW")
        output.append(dict(period_start_ns=start, period_end_ns=end, simple_net_return=simple,
            log_net_return=log, log_reason=None if log is not None else "INVALID_LOG_OR_SOURCE_SUPPORT",
            reasons=reasons, source_intervals=len(selected)))
    return Record.of(dict(schema="quantbt.apf_return_clock_view.v1", source_panel=panel.identity,
                          boundaries=boundaries, rows=output, policy="COMPOUND_SIMPLE_SUM_VALID_LOG_NO_FILL"))
