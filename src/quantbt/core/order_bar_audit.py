"""Explicit storage budget and bounded summary for the modeled OHLC controller."""
from dataclasses import dataclass, field

CAPABILITY = "financial_ohlc_controller_audit_v2"
CONFIGURE = "ta_bar_configure_v2"
MAXIMUM_ROWS = 200_000
DEFAULT_ROWS = 131_072


@dataclass(frozen=True, slots=True)
class BarControllerAuditBudgetV2:
    maximum_rows: int = DEFAULT_ROWS
    schema_version: int = field(default=2, init=False)

    def __post_init__(self):
        if type(self.maximum_rows) is not int or not 1 <= self.maximum_rows <= MAXIMUM_ROWS:
            raise ValueError("controller audit budget v2 requires 1..200000 exact rows")


def summary(snapshot, *, archive=None):
    """Explicit summary view; complete rows remain on the native getter/archive.

    Archive references are caller supplied. Rendering never authenticates a
    path, executes an account, or labels an unverified reference as certified.
    """
    if (type(snapshot) is not dict or type(snapshot.get("schema_version")) is not int
            or snapshot["schema_version"] != 2 or type(snapshot.get("audit")) is not list
            or type(snapshot.get("audit_budget")) is not dict):
        raise ValueError("controller audit v2 snapshot required")
    budget = snapshot["audit_budget"]
    if (set(budget) != {"schema_version", "maximum_rows"}
            or type(budget["schema_version"]) is not int or budget["schema_version"] != 2):
        raise ValueError("controller audit v2 budget metadata required")
    maximum = BarControllerAuditBudgetV2(budget["maximum_rows"]).maximum_rows
    detail, dropped = snapshot.get("audit_detail_status"), snapshot.get("audit_dropped")
    if (type(dropped) is not int or dropped < 0 or len(snapshot["audit"]) > maximum
            or detail == "AVAILABLE" and dropped != 0
            or detail == "OMITTED_BY_RETENTION" and snapshot["audit"]
            or detail not in {"AVAILABLE", "OMITTED_BY_RETENTION"}):
        raise ValueError("controller audit v2 exceeded budget or dropped requested rows")
    from copy import deepcopy
    result = {key:deepcopy(value) for key,value in snapshot.items() if key != "audit"}
    result["view_schema"] = "quantbt.controller.summary.v2"
    result["audit"] = dict(rows=len(snapshot["audit"]),
        source="result.native.bar_controller.audit",
        detail_status=snapshot["audit_detail_status"],
        archive_reference=deepcopy(archive),
        archive_reference_status="NOT_SUPPLIED" if archive is None else "CALLER_BOUND_NOT_VALIDATED_BY_SUMMARY")
    return result
