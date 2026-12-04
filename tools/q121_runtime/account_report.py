"""Reconcile immutable Q121-04 receipts; never simulate financial operations."""
from __future__ import annotations

from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import statistics
import subprocess
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-04/attempt-001"
DOCS = ROOT / "docs/upgrades/q121-04"
COMMANDS = ("nativebuild-004", "native-qualified", "rust-final-004", "regression-final", "account-costs")

# Requirement bindings name assertions, not independent experiments or full-chain gates.
BINDINGS = {
    "T09": ["borrow_accrue_pay_capitalize_and_repay_have_exact_intermediate_counts"],
    "T10": ["borrow_accrue_pay_capitalize_and_repay_have_exact_intermediate_counts"],
    "T11": ["disabled_or_exhausted_credit_and_over_repayment_have_no_postings"],
    "T12": ["native_fx_haircut_claim_interest_and_reservation_changes_match_full_values"],
    "T13": ["test_whole_native_value_delta_includes_receipt_asset_base_debt_and_actual_linear_hedge"],
    "T14": ["partial_quote_fee_budget_retains_only_required_remainder_and_shared_dust"],
    "T15": ["test_source_claim_and_destination_cash_are_never_counted_twice", "test_unsettled_claim_cannot_be_spent_by_destination_or_collected_as_generic_income"],
    "T16": ["test_source_claim_and_destination_cash_are_never_counted_twice", "test_actual_native_prefixes_match_independent_financial_state"],
    "T57": ["test_premium_notional_is_value_not_income_and_zero_mark_is_valid", "partial_quote_fee_budget_retains_only_required_remainder_and_shared_dust"],
    "T63": ["test_one_mixed_packet_has_no_second_capital_premium_or_claim_income"],
    "T67": ["test_actual_native_prefixes_match_independent_financial_state"],
    "E121-04": ["borrow_accrue_pay_capitalize_and_repay_have_exact_intermediate_counts"],
    "E121-05": ["borrow_accrue_pay_capitalize_and_repay_have_exact_intermediate_counts"],
    "E121-06": ["marked_claims_pay_without_second_income_and_locked_assets_stay_unspendable"],
    "E121-07": ["acquired_base_quote_and_third_asset_fees_debit_only_the_actual_currency"],
    "E121-10": ["marked_claims_pay_without_second_income_and_locked_assets_stay_unspendable"],
    "E121-11": ["test_premium_notional_is_value_not_income_and_zero_mark_is_valid"],
    "E121-27": ["test_quote_liability_is_not_base_delta_and_fx_is_an_independent_factor"],
    "E121-30": ["partial_quote_fee_budget_retains_only_required_remainder_and_shared_dust"],
    "R121-08": ["all_declared_precommit_faults_leave_no_reservation_fee_position_or_fill", "postcommit_failures_preserve_exact_fill_watermark_and_poison_retry_in_each_retention"],
    "R121-09": ["native_fx_haircut_claim_interest_and_reservation_changes_match_full_values", "missing_stale_and_future_prices_invalidate_cached_values_not_native_facts"],
    "R121-12": ["score_compact_and_audit_replay_keep_identical_financials_and_duplicate_watermarks", "test_fixed_seed_cash_debt_claim_prefixes_reconcile_exactly"],
    "API-09": ["test_actual_native_prefixes_match_independent_financial_state"],
    "API-10": ["test_actual_native_prefixes_match_independent_financial_state"],
    "API-11": ["borrow_accrue_pay_capitalize_and_repay_have_exact_intermediate_counts"],
    "API-12": ["test_source_claim_and_destination_cash_are_never_counted_twice", "test_actual_native_prefixes_match_independent_financial_state"],
    "API-13": ["test_currency_liquidity_queries_do_not_clamp_cash_or_invent_withdrawal_capacity", "recorded_reservation_overrun_preserves_fill_and_deficit_not_fictitious_debt"],
    "API-27": ["test_one_mixed_packet_has_no_second_capital_premium_or_claim_income", "test_actual_native_prefixes_match_independent_financial_state"],
    "HDA-01": ["test_one_mixed_packet_has_no_second_capital_premium_or_claim_income"],
    "HDA-03": ["marked_claims_pay_without_second_income_and_locked_assets_stay_unspendable"],
    "HDA-04": ["test_quote_liability_is_not_base_delta_and_fx_is_an_independent_factor"],
    "LEG-04": ["test_three_currency_output_fees_follow_real_received_quantities"],
    "LEG-08": ["partial_quote_fee_budget_retains_only_required_remainder_and_shared_dust"],
    "ATM-07": ["all_declared_precommit_faults_leave_no_reservation_fee_position_or_fill", "last_operation_failure_discards_all_staged_debt_claim_position_and_flow_deltas"],
    "ATM-08": ["postcommit_failures_preserve_exact_fill_watermark_and_poison_retry_in_each_retention", "replay_failures_return_exact_committed_prefix_and_identify_uncommitted_operation"],
    "ECO-02": ["admissible_recorded_facts_and_proposals_match_at_each_financial_boundary"],
    "ECO-04": ["test_one_mixed_packet_has_no_second_capital_premium_or_claim_income"],
}
LIMITS = {
    "T11": "Strict bounded authorization tested; automatic partial borrowing is not implemented or claimed.",
    "T57": "Premium/fee accounting and inclusive currency budgets only; native package debit/min-credit guard remains Q121-11.",
    "T63": "Only financial facts change NAV; theta/basis model and rendered attribution remain Q121-06/12/15.",
    "T67": "Monetary reconciliation and event-time FX; no qualified TWR/unit-NAV API until Q121-13.",
    "API-09": "Capital is separate from PnL; end-flow return API remains Q121-13.",
    "API-10": "Native flow facts plus explicit prefix valuations; begin/mid/end qualified return integration remains Q121-13.",
    "API-13": "Negative cash/NAV/debt are preserved; CAGR/log-return bankruptcy policy is not produced by this adapter.",
    "API-27": "Physical account-only output; no sleeve ownership input or fabricated sleeve NAV. Attribution allocation remains later integration.",
    "E121-30": "Actual cash reservations only; effective pending-cancel hedge projection remains Q121-08/11.",
    "LEG-08": "Financial cash contention only; matching liquidity and alias/scheduler integration remain Q121-09/11.",
    "ATM-07": "All visited financial stages; match/child/task/liquidity stages are not in this financial authority.",
    "ECO-02": "Identical financial packet with proposal/fact parity; new mixed public target/event lowering is NOT_RUN until Q121-08/15.",
    "ECO-04": "One actual mixed financial packet, not public package matching/lifecycle certification.",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def counts(name):
    cases = ET.parse(LANE / f"{name}.xml").findall(".//testcase")
    invalid = [case.attrib["name"] for case in cases if any(case.find(tag) is not None for tag in ("failure", "error", "skipped"))]
    if invalid:
        raise ValueError(f"failed/skipped final cases: {invalid}")
    return {"passed": len(cases), "failed": 0, "skipped": 0}, [case.attrib["name"].split("[", 1)[0] for case in cases]


def main():
    receipts = {}
    for name in COMMANDS:
        receipt = read(LANE / name / "receipt.json")
        if receipt["status"] != "PASS" or not receipt["source_unchanged"]:
            raise ValueError(f"unqualified final command: {name}")
        if digest(LANE / name / "command.log") != receipt["log_sha256"] or digest(LANE / name / "source-pins.json") != receipt["source_pins_sha256"]:
            raise ValueError("immutable evidence changed")
        receipts[name] = receipt
    for name, prefixes in (("nativebuild-004", ("rust/",)), ("native-qualified", ("src/", "tests/accounting_q12104/"))):
        for path, expected in read(LANE / name / "source-pins.json").items():
            if path.startswith(prefixes) and digest(ROOT / path) != expected:
                raise ValueError(f"qualified source changed: {path}")
    cleanup = read(LANE / "cleanup.json")
    if cleanup["status"] != "PASS":
        raise ValueError("host cleanup is required")
    for path, expected in read(LANE / "cleanup-protected-pins.json").items():
        if digest(ROOT / path) != expected:
            raise ValueError(f"cleanup custody changed: {path}")
    native = read(LANE / "native-candidate-v4.json")
    if digest(ROOT / native["wheel"]) != native["wheel_sha256"]:
        raise ValueError("candidate artifact changed")
    native_counts, native_names = counts("native-qualified")
    regression_counts, _ = counts("regression-final")
    rust_log = (LANE / "rust-final-004/command.log").read_text()
    rust_count = sum(map(int, re.findall(r"test result: ok\. (\d+) passed", rust_log)))
    rust_names = re.findall(r"^test (\w+) \.\.\. ok$", rust_log, re.M)
    if not rust_count or any(name not in set(native_names + rust_names) for names in BINDINGS.values() for name in names):
        raise ValueError("requirement binding is not an actual passed test")
    benchmark = json.loads(next(line.split("=", 1)[1] for line in (LANE / "account-costs/command.log").read_text().splitlines() if line.startswith("Q121_ACCOUNT_BENCH=")))
    if benchmark["paired_repetitions"] != 20 or benchmark["warmups"] != 3 or benchmark["posting_count"] != 10000 or abs(benchmark["final_nav_quote"] - 25602.40) > 1e-9:
        raise ValueError("registered benchmark identity/financial oracle differs")
    for mode in ("cached", "full"):
        values = sorted(benchmark[f"{mode}_ms"])
        if len(values) != 20:
            raise ValueError("insufficient registered repetitions")
        benchmark[f"{mode}_p50_ms"] = statistics.median(values)
        benchmark[f"{mode}_p95_ms"] = values[18] + .05 * (values[19] - values[18])
    benchmark["p50_full_over_cached"] = benchmark["full_p50_ms"] / benchmark["cached_p50_ms"]
    evidence = DOCS / "evidence"
    for name, receipt in receipts.items():
        save(evidence / f"{name}.json", receipt)
    save(evidence / "cleanup.json", cleanup)
    save(evidence / "native-candidate.json", native)
    save(evidence / "fixed-account-cost.json", benchmark)
    fixtures = {}
    for path in sorted((ROOT / "tests/accounting_q12104/fixtures").glob("*.json")):
        cases = read(path)["cases"]
        fixtures[str(path.relative_to(ROOT))] = {"sha256": digest(path), "cases": [row["case_id"] for row in cases], "events": sum(len(row["events"]) for row in cases)}
    save(DOCS / "acceptance_data_manifest.json", {"schema": "quantbt.q12104.acceptance_data.v1", "data_class": "PUBLIC_SYNTHETIC_EXACT_FINANCIAL_FACTS", "fixtures": fixtures, "opening_mode": "Explicit native snapshot or start-flat financial input; not arbitrary strategy/session recovery", "private_data": False, "observed_depth": False, "identity_join": "Exact typed request + currency/instrument quantum/definition + source manifest + artifact hash", "execution_receipt": "evidence/native-qualified.json", "fixture_metadata": "Original HAND_EXPECTATIONS_TESTS_NOT_RUN denotes authored expectations; final execution is certified by separate immutable receipts, not rewritten fixture history."})
    matrix = read(DOCS / "acceptance_coverage_matrix.json")
    if set(BINDINGS) != {row["requirement_id"] for row in matrix["rows"]}:
        raise ValueError("requirement map differs")
    matrix.update(status="QUALIFIED_FINANCIAL_FOUNDATION_ONLY", execution_status="FINAL_LOCAL_TESTS_PASS", policy="37 requirement slices are bound to actual assertions; no full-row downstream or public-route PASS. Original numerical examples are specifications, not automatically verbatim executed cases.")
    matrix["scope"]["approval"] = "Q121-04 local implementation/qualification only; no05+, CI, push or publication."
    matrix["scope"]["implementation_owner"] = "Rust FinancialAccountV1 inside existing account substrate; Python typed packing and cold output adaptation only."
    matrix["scope"]["access_rule"] = "No private alpha/data or external account access."
    matrix["scope_decisions_and_ambiguities"] = [
        {"id": "P04-SCOPE-01", "status": "RESOLVED", "decision": "Owner explicitly approved04 on the existing feature branch. Local coherent commits only; unrelated historical plan edit remains unstaged."},
        {"id": "P04-SCOPE-02", "status": "OWNER_DEFERRED_NOT_PASS", "decision": "Owner deferred03 cost optimization until the execution flow is fuller. Preserve all original NOT_MET evidence; no03 performance waiver or relabeling."},
        {"id": "P04-SCOPE-03", "status": "BOUND_INTERNAL_ONLY", "decision": "Exact typed request/native symbol/artifact hashes bound in final report; legacy rust_v2 remains linear, public routes unchanged."},
        {"id": "P04-SCOPE-04", "status": "EXPLICIT_DOWNSTREAM_BOUNDARY", "decision": "Financial flow/deficit facts qualified04; canonical returns/bankruptcy reducers and APF remain13/15."},
        {"id": "P04-SCOPE-05", "status": "EXPLICIT_DOWNSTREAM_BOUNDARY", "decision": "Supplied financial facts are04; calendars/rates/entitlement/product lifecycle generation remain05/06, not a reason to skip04 posting tests."},
        {"id": "P04-SCOPE-06", "status": "DEPENDENCY_EVIDENCE_RETAINED", "decision": "Prior02/03 receipts remain historical. New04 financial witnesses do not promote later session/order/package integration."},
    ]
    matrix["correction_obligation"].update(status="FINANCIAL_RESTATEMENT_QUALIFIED", actual_evidence="evidence/rust-final-004.json", actual_contract="correction_dependency_adr.md", limit="Independent supplied downstream facts retained; calendar-derived entitlements require later authorized dependency integration.")
    for point in matrix["source_reuse_points"]:
        if point["path"] == "src/quantbt/core/fill_replay_v2.py":
            point["meaning"] = "Legacy linear bridge unchanged. Explicit native-currency adapter is src/quantbt/core/financial_replay.py; no old rust_v2 relabeling."
    matrix["row_defaults"] = {"financial_slice_status": "QUALIFIED_WITH_EXPLICIT_LIMIT", "full_chain_status": "NOT_RUN_DEPENDENT_PHASES", "planned_examples_are_not_receipts": True}
    for label, route in matrix["planned_route_bindings"].items():
        actual = label not in {"EXOGENOUS_TARGET_EVENT", "MIXED_PACKAGE"}
        route.update(actual_public_route=None, actual_internal_adapter="quantbt.core.financial_replay.run_financial_replay" if actual else None,
            actual_native_symbol="run_financial_account_v1" if actual else None, binding_status="QUALIFIED_INTERNAL_FINANCIAL_SLICE" if actual else "NOT_RUN_LATER_PUBLIC_INTEGRATION")
        route["note"] = "Request/output schema1; native reservation preview/commit Rust primitives and valuation finite-difference controls. No public facade promotion." if actual else "Actual public mixed lowering must be requalified by its later owner; regression on legacy routes is not this capability."
    for row in matrix["rows"]:
        key = row["requirement_id"]
        row.update(status="FINANCIAL_SLICE_QUALIFIED", full_requirement_status="NOT_RUN_DEPENDENT_INTEGRATION", actual_passed_assertions=BINDINGS[key],
            final_evidence=["evidence/native-qualified.json", "evidence/rust-final-004.json"],
            planned_example_executed_verbatim=False, actual_scope_limit=LIMITS.get(key, "Supplied financial facts only; lifecycle/risk/public integration remain assigned downstream."))
    matrix["closure_rule"] = "No known unresolved correctness issue in the implemented04 financial contract. Later laws retain NOT_RUN and require their own source/artifact qualification."
    with (DOCS / "acceptance_coverage_matrix.json").open("w") as stream:
        json.dump(matrix, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    failed = {path.parent.name: read(path) for path in sorted(LANE.glob("*/receipt.json")) if read(path)["status"] != "PASS"}
    report = {"schema": "quantbt.phase_report.q12104.v1", "phase": "Q121-04", "status": "PHASE_REVIEW_READY", "captured_at": datetime.now(ZoneInfo("Asia/Saigon")).isoformat(),
        "source_commit_at_report": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "branch": subprocess.check_output(["git", "branch", "--show-current"], cwd=ROOT, text=True).strip(),
        "tests": {"native_financial": native_counts, "affected_python_regression": regression_counts, "pure_rust_passed": rust_count},
        "work_packages": [{"id": f"Q121-04-W{i:02d}", "status": "COMPLETE_FINANCIAL_FOUNDATION_SCOPE"} for i in range(1, 7)],
        "requirement_slices": len(BINDINGS), "requirement_policy": matrix["policy"], "native_candidate": native, "commands": receipts,
        "performance": benchmark, "cleanup": cleanup, "failed_receipts_retained": failed,
        "known_unresolved_in_scope_correctness_findings": [],
        "closed_findings": ["source revision alias double booking", "historical corrected reservation exhaustion", "fee double resource consumption and zero-output credit", "later correction causation/void/refund", "signed floor/ceiling cash posting", "subquantum product and PnL conversion", "transfer claim source/destination double spending"],
        "independent_oracle": {"packs": len(fixtures), "hand_cases": sum(len(row["cases"]) for row in fixtures.values()), "ordered_events": sum(row["events"] for row in fixtures.values()), "new_generated_sequences": "64prefixes x3retention, seed731; not192 independent studies", "count_tolerance": 0, "analytical_nav": "abs1e-9+rel1e-12 in reporting unit"},
        "legacy_compatibility": "Defaults, endpoint factories, package metadata and old linear financial contract unchanged. New contract is explicit internal native request v1; no fallback.",
        "approved_future_pair": {"core": "1.2.1", "native": "0.4.4"}, "artifact_scope": "Exact local CPython3.12 candidate under0.4.3 filename, not release certification",
        "limitations": ["supplied financial facts, not matcher or venue margin engine", "withdrawable and available margin unavailable without qualified risk profile", "linear and signed premium only; product expiry/inverse/quanto and calendars later", "physical account-only attribution; no invented sleeves or TWR/unit-NAV", "correction financial restatement only; externally derived dependent facts need authorized updates", "legacy Q12103 cost misses remain owner-deferred, not PASS", "Hypothesis6.168.3 retained test-only within project range, not exact6.164.0 lock; final release gate16", "no whole-WFO/crash-durable recovery, observed-venue fidelity, alpha economics or universal performance claim"],
        "next_decision": "OWNER_REVIEW_THEN_SEPARATE_Q121_05_APPROVAL", "push_status": "NOT_AUTHORIZED_NOT_RUN", "remote_status": "NOT_RUN", "publication_status": "NOT_AUTHORIZED_NOT_RUN"}
    save(DOCS / "account_reconciliation_report.json", report)
    save(DOCS / "phase-report.json", report)
    print(json.dumps({"status": report["status"], "tests": report["tests"], "benchmark_p50_ms": {mode: benchmark[f"{mode}_p50_ms"] for mode in ("cached", "full")}, "failed_receipts_retained": list(failed), "cleanup": cleanup}, sort_keys=True))


if __name__ == "__main__":
    main()
