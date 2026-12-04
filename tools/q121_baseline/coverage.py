"""Requirement ownership and strict, deliberately non-promoting validation."""

from __future__ import annotations

from pathlib import Path
import re

from .catalogue import FAMILIES, checked_binding, digest
from .policy import CAPABILITIES, CONTRACT_TUPLE_IDS


def phases_for(row: dict) -> list[int]:
    key = row["id"]
    if key.startswith(("E121-", "R121-", "A121-", "HDA-", "LEG-", "ATM-", "CAU-", "ECO-", "ACC-")):
        numbers = []
        for start, end in re.findall(r"(\d{2})(?:[–-](\d{2}))?", row["guide_cells"][-1]):
            numbers.extend(range(int(start), int(end or start) + 1))
        if not numbers or any(n < 1 or n > 16 for n in numbers):
            raise ValueError(f"invalid phase mapping: {key}")
        return sorted(set(numbers))
    if key.startswith(("I72-", "API-")):
        return [13, 14, 16]
    n = int(key[1:])
    if n in (74, 79):
        return [1, 16]
    bands = ((8, [2, 6]), (16, [4, 5, 7]), (24, [5, 6]), (32, [3, 8]),
             (40, [8, 10]), (48, [9]), (56, [11, 12]), (64, [6, 7, 12]),
             (72, [3, 13, 15]), (80, [2, 12, 16]))
    return next(phases for upper, phases in bands if n <= upper)


def binding_for(key: str, phases: list[int]) -> str:
    if key.startswith(("I72-", "API-", "A121-")):
        return "apf"
    if key.startswith("HDA-"):
        return "arbitrage"
    if key.startswith(("LEG-", "ATM-")):
        return "bounded_package"
    if key in ("T74", "T79", "R121-15", "ACC-01", "ACC-09", "ACC-12", "ECO-01"):
        return "static_event"
    if key == "ECO-07":
        return "diagnostics"
    if 15 in phases and key.startswith("CAU-"):
        return "wfo"
    if 14 in phases or 13 in phases:
        return "apf"
    if 11 in phases or 12 in phases or 5 in phases:
        return "arbitrage"
    if 8 in phases or 9 in phases or 10 in phases or 3 in phases:
        return "static_event"
    if 6 in phases:
        return "options"
    return "portfolio"


def coverage_rows(records: list[dict], bindings: list[dict]) -> list[dict]:
    sources = {row["id"]: row for row in bindings}
    result = []
    for row in records:
        phases = phases_for(row)
        binding = binding_for(row["id"], phases)
        source = sources[binding]
        result.append({**row, "owner_phases": [f"Q121-{n:02}" for n in phases],
                       "mapping_basis": "guide explicit phase column" if not row["id"].startswith(("T", "API-", "I72-")) else "reviewed planning routing; original guide cells preserved",
                       "binding_id": binding, "actual_public_route_at_baseline": source["public_entry"],
                       "contract_tuple_ref": "release_capability_matrix.json",
                       "existing_source_owner": source["financial_or_policy_authority"],
                       "fixture_oracle": "REGISTER_IN_OWNER_PHASE; tiny baseline observations are not full-chain certificates",
                       "expected": row["guide_cells"], "actual": None,
                       "actual_reason": "FUTURE_REQUIREMENT_NOT_EXECUTED_IN_BASELINE_PHASE",
                       "evidence_axes": {"contract_conformance": "NOT_RUN", "observed_data_integration": "NOT_RUN",
                                         "empirical_model_calibration": "NOT_RUN"},
                       "baseline_scope_evidence": "phase-report.json" if 1 in phases else None,
                       "mutation_status": "NOT_RUN", "review_receipt": None})
    return result


def validate_manifests(root: Path, documents: dict) -> list[str]:
    errors = []
    expected = {f"{prefix}{n:02}" for prefix, count in FAMILIES.items() for n in range(1, count + 1)}
    records = documents["acceptance_coverage_matrix.json"]["rows"]
    if len(records) != 310 or {row["id"] for row in records} != expected:
        errors.append("requirement inventory must contain each original310 ID once")
    bindings = documents["source_binding_map.json"]["routes"]
    ids = [row["id"] for row in bindings]
    if len(ids) != len(set(ids)):
        errors.append("duplicate source binding IDs")
    for row in bindings:
        for role in ("public_binding", "lowering", "financial_or_policy_authority"):
            source = row[role]
            path = Path(source["path"])
            target = (root / path).resolve()
            if path.is_absolute() or ".." in path.parts or not target.is_relative_to(root.resolve()):
                errors.append(f"unsafe binding path: {row['id']}")
            elif not target.is_file() or digest(target) != source["sha256"]:
                errors.append(f"source hash mismatch: {row['id']}:{role}")
            elif source["symbol"] not in target.read_text():
                errors.append(f"source symbol mismatch: {row['id']}:{role}")
            else:
                try:
                    actual = checked_binding(root, source["path"], source["symbol"])
                except ValueError:
                    errors.append(f"binding is not a source definition: {row['id']}:{role}")
                else:
                    if actual != source:
                        errors.append(f"source definition/line mismatch: {row['id']}:{role}")
    by_id = {row["id"]: row for row in bindings}
    for row in records:
        if row["binding_id"] not in ids:
            errors.append(f"unbound route: {row['id']}")
        elif row["existing_source_owner"] != by_id[row["binding_id"]]["financial_or_policy_authority"]:
            errors.append(f"route/authority mismatch: {row['id']}")
        if row["status"] != "NOT_RUN" or any(value != "NOT_RUN" for value in row["evidence_axes"].values()):
            errors.append(f"baseline cannot promote full requirement: {row['id']}")
    release = documents["release_capability_matrix.json"]
    expected_caps = {key: (scope, binding) for key, scope, binding, _, _ in CAPABILITIES}
    release_rows = release["rows"]
    if len(release_rows) != len(expected_caps) or {row["id"] for row in release_rows} != set(expected_caps):
        errors.append("missing or duplicate frozen release capability")
    for row in release_rows:
        if row["binding_id"] not in ids or row["promotion"] != "NOT_PROMOTED":
            errors.append(f"invalid release capability binding/promotion: {row['id']}")
        if expected_caps.get(row["id"]) != (row["scope"], row["binding_id"]):
            errors.append(f"release scope/binding demotion or drift: {row['id']}")
    tuples = release["required_contract_tuples"]
    if len(tuples) != len(CONTRACT_TUPLE_IDS) or {row["id"] for row in tuples} != CONTRACT_TUPLE_IDS:
        errors.append("frozen concrete contract tuple roster changed")
    certificates = documents["certification_scope_matrix.json"]["rows"]
    if len(certificates) != len(expected_caps) or {row["capability_id"] for row in certificates} != set(expected_caps):
        errors.append("certification roster differs from frozen release scope")
    for row in certificates:
        expected = expected_caps.get(row["capability_id"])
        if not expected or row["scope"] != expected[0] or row["promotion"] != "NOT_PROMOTED":
            errors.append("certification scope/promotion drift")
        if (row["contract_conformance"], row["observed_data_integration"], row["empirical_model_calibration"]) != ("NOT_RUN_FOR_Q121_TARGET", "NOT_RUN", "NOT_RUN"):
            errors.append("baseline cannot promote certification evidence axes")
    wps = documents["work_package_tracker.json"]["rows"]
    expected_wps = {f"Q121-{p:02}-W{w:02}" for p in range(1, 17) for w in range(1, 7)}
    if len(wps) != 96 or {row["id"] for row in wps} != expected_wps:
        errors.append("work-package inventory must contain original96 IDs")
    if any(row["status"] != "PLANNED" for row in wps if row["phase"] != "Q121-01"):
        errors.append("future work package status advanced without approval")
    return errors
