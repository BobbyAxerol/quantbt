"""Cold completion populations from canonical original-entity snapshots."""
from fractions import Fraction


def _count(row, name):
    value = row[name]
    if type(value) is not int or value < 0:
        raise ValueError(f"completion {name} must be a nonnegative integer")
    return value


def _flag(row, name):
    value = row[name]
    if type(value) is not bool:
        raise ValueError(f"completion {name} must be a bool")
    return value


def _quantity(target, filled):
    return (None, None) if target == 0 else (filled >= target, Fraction(filled, target))


def _entry(row):
    policy, task = _count(row, "policy_id"), _count(row, "task_id")
    target = _count(row["counts"], "original_target_count")
    filled = _count(row["counts"], "actual_filled_count")
    unit = row["quantity_unit"]
    if type(unit) is not str or not unit:
        raise ValueError("completion entry quantity_unit is required")
    complete, ratio = _quantity(target, filled)
    return policy, dict(identity={"policy_id": policy, "task_id": task},
        quantity_unit=unit, original_target_count=target, actual_filled_count=filled,
        quantity_complete=complete, lifecycle_complete=None,
        quantity_reason="NO_POSITIVE_ORIGINAL_TARGET" if target == 0 else None,
        lifecycle_reason="ENTRY_COMPLETION_IS_NOT_PROTECTION_OR_CAMPAIGN_CLOSURE",
        actual_entry_task_status=row["actual_entry_task_status"], reason=row["reason"]), ratio


def _package(row):
    identity = _count(row, "package_id")
    return identity, dict(identity={"package_id": identity},
        original_target_count=_count(row, "target_units"),
        actual_matched_units=_count(row, "actual_matched_units"),
        quantity_complete=_flag(row, "quantity_complete"),
        lifecycle_complete=_flag(row, "lifecycle_complete"),
        original_completion_reason="NO_SINGLE_ORIGINAL_QUANTITY_ACROSS_PACKAGE_LEGS"), None


def _parent(row):
    identity = _count(row, "package_id")
    original = _count(row, "original_target_units")
    accepted = _count(row, "accepted_target_units")
    matched = _count(row, "actual_matched_units")
    complete, ratio = _quantity(original, matched)
    accepted_complete, accepted_ratio = _quantity(accepted, matched)
    return identity, dict(identity={"package_id": identity}, quantity_unit="package_units",
        original_target_count=original, accepted_target_count=accepted,
        actual_filled_count=matched, quantity_complete=complete,
        quantity_reason="NO_POSITIVE_ORIGINAL_TARGET" if original == 0 else None,
        accepted_quantity_complete=accepted_complete,
        accepted_completion=None if accepted_ratio is None else float(accepted_ratio),
        lifecycle_complete=None, lifecycle_reason="PARENT_TERMINAL_IS_NOT_PACKAGE_LIFECYCLE_COMPLETION",
        canceled=_flag(row, "canceled"), terminal=_flag(row, "terminal")), ratio


def _population(section, field, project, *, complete, scope):
    if section is None:
        return dict(status="UNAVAILABLE", reason="NO_CANONICAL_ORIGINAL_ENTITY_ROSTER",
            scope=scope, denominator=None, observed_entity_count=0, rows=[],
            quantity_completion_rate=None, lifecycle_completion_rate=None,
            original_macro_completion=None, support=None)
    if type(section) is not dict or type(section.get("schema_version")) is not int or section["schema_version"] != 1:
        raise ValueError("unsupported completion population schema")
    source = section.get(field)
    if type(source) is not list or any(type(row) is not dict for row in source):
        raise ValueError("completion population requires canonical original rows")
    rows, ratios, identities = [], [], set()
    for row in source:
        identity, value, ratio = project(row)
        if identity in identities:
            raise ValueError("duplicate original entity in completion population")
        identities.add(identity)
        value["source_ref"] = {"section": field, "row_index": len(rows)}
        value["original_completion"] = None if ratio is None else float(ratio)
        rows.append(value)
        ratios.append(ratio)
    size = len(rows)
    support = {}
    rates = {}
    for metric in ("quantity", "lifecycle"):
        values = [row[metric + "_complete"] for row in rows]
        known = sum(value is not None for value in values)
        successes = sum(value is True for value in values)
        support[metric] = dict(complete=successes, incomplete=known - successes, unknown=size - known)
        rates[metric + "_completion_rate"] = successes / size if complete and size and known == size else None
    support["original_ratio"] = dict(known=sum(value is not None for value in ratios),
        unknown=sum(value is None for value in ratios))
    macro = (float(sum(ratios, Fraction()) / size)
        if complete and size and all(value is not None for value in ratios) else None)
    return dict(status=("PARTIAL_EXECUTION" if not complete else "AVAILABLE" if size else "EMPTY"),
        scope=scope, denominator=size if complete else None, observed_entity_count=size,
        support=support, rows=rows, original_macro_completion=macro, **rates)


def completion_summary(report):
    """Keep failures in the denominator; never combine overlapping entity kinds.

    COMPLETE and UNPRICEABLE both mean execution reached its boundary. The
    latter still cannot certify NAV or economic performance.
    """
    complete = report["financial_status"] in ("COMPLETE", "UNPRICEABLE")
    packages = report.get("packages")
    if packages is not None and type(packages) is not dict:
        raise ValueError("invalid canonical package report")
    result = dict(schema="quantbt.execution_completion.v1", execution_complete=complete,
        financial_status=report["financial_status"],
        aggregation_policy="SEPARATE_ORIGINAL_ENTITY_POPULATIONS_NO_CHILD_OR_MIXED_UNIT_SUM",
        ratio_policy="EQUAL_ENTITY_ORIGINAL_TARGET_RATIOS_NO_CLIPPING_UNKNOWN_NOT_ZERO",
        entry_tasks=_population(report.get("algorithms"), "tasks", _entry, complete=complete,
            scope="ORIGINAL_ENTRY_DEMAND_NOT_PROTECTION_FLATNESS"),
        packages=_population(packages, "packages", _package, complete=complete,
            scope="NATIVE_QUANTITY_AND_LIFECYCLE_FLAGS_NOT_SETTLEMENT_FINALITY"),
        package_parents=_population(None if packages is None else packages.get("parent_control"),
            "parents", _parent, complete=complete,
            scope="ORIGINAL_PACKAGE_UNITS_ACCEPTED_AMENDED_TARGET_REPORTED_SEPARATELY"))
    by_id = {row["identity"]["package_id"]: row for row in result["packages"]["rows"]}
    for parent in result["package_parents"]["rows"]:
        package = by_id.get(parent["identity"]["package_id"])
        if (package is None or package["original_target_count"] != parent["original_target_count"]
                or package["actual_matched_units"] != parent["actual_filled_count"]):
            raise ValueError("completion parent must match its canonical original package")
    return result
