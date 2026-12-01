"""Inventory mechanism witnesses already retained in an authorized Quick bundle."""

from collections import Counter
from itertools import islice


MECHANISM_REQUIREMENTS = {
    "PARTICIPATION": (
        "PARTICIPATION_EVENT_ROSTER_REQUIRED",
        ("eligible_decision_population", "decision_attempt_order_and_fill_lifecycle"),
    ),
    "REALIZED_EXPOSURE_TIME": (
        "REALIZED_EXPOSURE_INTERVALS_REQUIRED",
        ("effective_exposure_intervals", "measure_unit_and_coverage"),
    ),
    "COST_ATTRIBUTION": (
        "RECONCILED_COST_POSTINGS_REQUIRED",
        ("component_postings_with_economic_and_availability_clocks", "net_nav_reconciliation"),
    ),
}


def _opening_samples(points):
    openings = len(points) - 1
    observed = zeros = late = 0
    for point in islice(points, openings):
        exposure = point["active_exposure"]
        if exposure is not None:
            observed += 1
            zeros += exposure == 0
            late += point["available_at_ns"] > point["time_ns"]
    return dict(
        basis="RETAINED_OPENING_MARK_SAMPLES",
        openings=openings,
        missing=openings - observed,
        reported_zero=zeros,
        reported_nonzero=observed - zeros,
        late_reported=late,
        source_ref="/tables/economic_path",
    )


def mechanism_inventory(meta, tables, outputs, account_reason):
    """Describe retained evidence and leave unsupported estimands uncomputed."""
    inventory = {}
    if account_reason is None:
        points = tables["economic_path"]
        if "PARTICIPATION" in outputs:
            inventory["PARTICIPATION"] = dict(
                basis="MARK_EVENT_REFERENCES",
                observed_marks=len(points),
                marks_with_event_refs=sum(bool(point["event_refs"]) for point in points),
                source_ref="/tables/economic_path",
            )
        if "REALIZED_EXPOSURE_TIME" in outputs:
            retained = tables.get("exposure")
            inventory["REALIZED_EXPOSURE_TIME"] = dict(
                opening_samples=_opening_samples(points),
                detached_table=dict(
                    status="ROWS_RETAINED_UNQUALIFIED_FOR_INTERVALS" if retained else
                    "EMPTY_TABLE" if retained is not None else "TABLE_NOT_RETAINED",
                    rows=None if retained is None else len(retained),
                    source_ref="/tables/exposure" if retained is not None else None,
                ),
            )
        if "COST_ATTRIBUTION" in outputs:
            kinds = Counter(row["kind"] for row in meta["source_revisions"])
            inventory["COST_ATTRIBUTION"] = dict(
                basis="DECLARED_SOURCE_REVISIONS",
                fee_revisions=kinds["fee"],
                carry_revisions=kinds["carry"],
                settlement_revisions=kinds["settlement"],
                source_ref="/manifest/source_revisions",
            )
    return dict(
        schema="quantbt.ri.quick_mechanism_evidence.v1",
        scope="SEALED_ACCOUNT_EVIDENCE_INVENTORY",
        status="ABSTAINED",
        reason=account_reason or "MECHANISM_EVIDENCE_INCOMPLETE",
        inventory=inventory,
        hypotheses=[],
    )
