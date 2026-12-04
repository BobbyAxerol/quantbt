"""Index actual Q121-12 receipts without converting blocked coverage to PASS."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from qualify import pins

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-12/attempt-001"
DOC = ROOT / "docs/upgrades/q121-12"


def read(path):
    return json.loads(path.read_text())


def save(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    required = ("final-source-tests-001", "architecture-001", "family-evidence-002", "candidate-restore-001")
    receipts = {name:read(LANE/name/"receipt.json") for name in required}
    if any(value["status"] != "PASS" or not value["source_unchanged"] for value in receipts.values()):
        raise ValueError("missing passing scoped command receipt")
    if read(LANE/"final-source-tests-001/source-pins.json") != pins():
        raise ValueError("source changed after final scoped test gate")
    junit = ET.parse(LANE/"final-source-tests-001/junit.xml").getroot()
    cases = list(junit.iter("testcase"))
    failed = sum(c.find("failure") is not None or c.find("error") is not None for c in cases)
    skipped = sum(c.find("skipped") is not None for c in cases)
    if failed or skipped:
        raise ValueError("mandatory test skips/failures cannot become PASS")
    evidence = read(LANE/"family-evidence-v2/manifest.json")
    candidate = read(LANE/"native-candidate.json")
    expected_extension = next(value for name, value in candidate["files"].items() if name.endswith(".so"))
    if evidence["native_sha256"] != expected_extension or sha(ROOT/candidate["wheel"]) != candidate["wheel_sha256"]:
        raise ValueError("native artifact custody mismatch")
    for packet in evidence["packets"]:
        if sha(ROOT/packet["path"]) != packet["sha256"] or packet["first_divergence"] is not None:
            raise ValueError("family packet custody/divergence")
    base = {"schema":"quantbt.q12112.local_qualification.v1",
        "status":"PARTIAL_MANDATORY_LATE_ENTITLEMENT_BLOCKED_OWNER_CONTRACT_PENDING",
        "tests":{"passed":len(cases), "failed":failed, "skipped":skipped,
                 "optional_known_baseline_nautilus_cases_deselected":2},
        "receipts":{name:str((LANE/name/"receipt.json").relative_to(ROOT)) for name in required},
        "candidate":candidate, "manifest":str((LANE/"family-evidence-v2/manifest.json").relative_to(ROOT)),
        "mandatory_open":[{"id":"W01-LATE-ENTITLEMENT", "status":"BLOCKED_PENDING_OWNER_SEMANTICS",
            "behavior":"late available_at funding entitlement currently rejects rather than resolving historical actual lots",
            "witness":"tests/families_q12112/test_funding_calendar.py::test_w01_late_historical_entitlement_is_an_explicit_execution_blocker",
            "counts_as_completion":False}],
        "observed_integration":"NOT_ADMITTED_NO_QUALIFIED_FAMILY_PACK",
        "empirical_calibration":"NOT_CERTIFIED", "installed_remote_release":"Q12115_16_NOT_RUN",
        "new_builds":0, "new_environments":0, "private_data":False, "publication":"NOT_AUTHORIZED"}
    save(DOC/"local_qualification.json", base)
    save(DOC/"economic_family_fixture_results.json", {"schema":"quantbt.q12112.family_results.v1",
        "status":base["status"], "packets":evidence["packets"], "independent_reference":evidence["independent_reference"],
        "inverse_scope":"RECORDED_STATE_RECIPROCAL_PAYOFF_AND_VARIATION_SETTLEMENT_TESTED_NOT_INVERSE_ORDER_MATCHING"})
    rows = []
    for family in dict.fromkeys(packet["family"] for packet in evidence["packets"]):
        rows.append({"family":family, "status":"PARTIAL_LATE_ENTITLEMENT_BLOCKED" if family == "funding" else "PASS_ON_DECLARED_SYNTHETIC_PACKETS",
            "packets":[packet["id"] for packet in evidence["packets"] if packet["family"] == family],
            "route":"options" if family == "european_options_hedge" else "portfolio" if family == "portfolio" else "arbitrage",
            "authority":"CarrySessionV1/FinancialAccountV1", "profile":"GENERIC_MODELED_NOT_HISTORICAL_VENUE",
            "installed_release":"NOT_QUALIFIED_BY_THIS_SOURCE_LANE"})
    save(DOC/"arb_family_capability_matrix.json", {"schema":"quantbt.q12112.family_matrix.v1", "rows":rows,
        "legacy_linear_scope":"VALID_LINEAR_ONLY_NO_SILENT_SPOT_DEBT_INVERSE_OR_YIELD", "phase_status":base["status"]})
    save(DOC/"family_pilot_behavior_coverage.json", {"schema":"quantbt.q12112.pilot_behavior.v1",
        "rows":[dict(packet, scope="SYNTHETIC_GENERIC_POLICY_PILOT_NOT_OBSERVED") for packet in evidence["packets"]],
        "additional_witnesses":{
            "four_currency_and_input_output_third_asset_fees":"tests/families_q12112/test_triangle_venues.py",
            "prefix_fit_activation_and_fixing_mutation":"tests/families_q12112/test_funding_calendar.py",
            "receipt_variants_expiry_joint_margin_inverse":"tests/families_q12112/test_receipt_options.py",
            "public_factories_dynamic_partition_and_legacy_guard":"tests/families_q12112/test_public_families.py"},
        "mandatory_open":base["mandatory_open"]})
    save(DOC/"issue68_71_public_regressions.json", {"schema":"quantbt.q12112.issue_dispositions.v1", "rows":[
        {"issue":68, "status":"PASS_TESTED_BINDINGS_AND_NONZERO_ACTUAL_FUNDING; LATE_ENTITLEMENT_STILL_BLOCKED",
         "witness":"tests/test_q12105_funding_clock.py + families_q12112/test_public_families.py"},
        {"issue":69, "status":"LEGACY_MISACCOUNTING_REJECTED_AND_NATIVE_BORROW_REPAY_QUALIFIED_WITHIN_SCOPE",
         "baseline_retained":".maturin/q121-12/attempt-001/issue69-legacy-baseline/command.log"},
        {"issue":70, "status":"EXECUTABLE_SYNTHETIC_THREE_FOUR_CURRENCY_ACTUAL_FLOW_NOT_ALL_VENUES"},
        {"issue":"71A", "status":"RECEIPT_DISTRIBUTION_REBASE_SHARE_DEBT_HEDGE_REDemption_TESTED"},
        {"issue":"71B", "status":"JOINT_RISK_ACTUAL_HEDGE_CLOSE_INCREASE_TESTED_NOT_VENUE_EXACT_PM"},
        {"issue":72, "status":"Q12113_14_16_PENDING_NOT_CLOSED_HERE"}], "github_issue_closure":"NOT_PERFORMED"})
    from quantbt.core.financial_family import GUARDED_FAMILY_DOMAINS
    save(DOC/"unsupported_domain_guards.json", {"schema":"quantbt.q12112.guard_matrix.v1",
        "rows":[{"domain":name,"status":"EXPLICIT_REJECTION_TESTED_NOT_EXECUTION_SUPPORT"} for name in GUARDED_FAMILY_DOMAINS],
        "witness":"tests/families_q12112/test_family_contracts.py::test_guard_rejection_is_not_support"})
    save(DOC/"certification_scope_matrix.json", {"schema":"quantbt.q12112.three_axes.v1",
        "contract_conformance":base["status"], "facade_integration":"PASS_ON_TESTED_EXPLICIT_TYPED_REQUESTS",
        "observed_integration":base["observed_integration"], "empirical_calibration":"NOT_CERTIFIED",
        "installed_render_remote":"Q12115_16_NOT_RUN", "release":"NOT_AUTHORIZED"})
    save(DOC/"performance.json", {"schema":"quantbt.q12112.public_tiny_cost.v1", "cells":evidence["cost"],
        "scope":"15_SMALL_SYNTHETIC_PUBLIC_WORKLOADS; SAME_FINANCIAL_CONTRACT_ACROSS_RETENTION; NOT_WFO_OR_SPEEDUP",
        "measured_command":receipts["family-evidence-002"],
        "rss_is_observed_process_tree_not_allocated_output_bytes":True})
    print(json.dumps({"phase_status":base["status"], "tests":base["tests"], "packets":len(evidence["packets"])}))


if __name__ == "__main__":
    main()
