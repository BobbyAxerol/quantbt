"""Build small public manifests from actual capture and pinned source contracts."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from .bindings import source_bindings
from .admission import admit_capture, load_receipts
from .capture import ROOT, write
from .catalogue import COMPANION, COMPANION_SHA, GUIDE, GUIDE_SHA, digest, guide_records, guide_work_packages
from .coverage import coverage_rows, validate_manifests
from .policy import CAPABILITIES, SEMANTICS, performance_plan


def portable(value, root: Path, environment: str):
    if isinstance(value, dict):
        return {key: portable(item, root, environment) for key, item in value.items()}
    if isinstance(value, list):
        return [portable(item, root, environment) for item in value]
    if isinstance(value, str):
        return value.replace(str(root), "${CHECKOUT}").replace(environment, "${PRIMARY_ENV}")
    return value


def issue_intake(guide: Path) -> dict:
    section = guide.read_text().split("## 25.4 Issue export", 1)[1].split("## 25.5", 1)[0]
    payload = re.search(r"```json\n(.*?)\n```", section, re.S)[1]
    raw = json.loads(payload)
    rows = [{"number": item["number"], "snapshot_state": item["state"],
             "body_present": item["body"] is not None, "comments_in_export": item["comments"],
             "canonical_record_sha256": hashlib.sha256(json.dumps(item, sort_keys=True, ensure_ascii=False).encode()).hexdigest(),
             "body_sha256": hashlib.sha256((item["body"] or "").encode()).hexdigest()} for item in raw]
    return {"source": "EXACT_PINNED_GUIDE_EMBEDDED_USER_EXPORT", "records": rows,
            "embedded_block_sha256": hashlib.sha256(payload.encode()).hexdigest(),
            "original_standalone_export_sha256_from_guide": "f10e878c9db2a66bec945f66686fcaac920bb21a83e13c045fb5057686eccc3b",
            "standalone_original_bytes_verified": False, "live_github_checked": False,
            "comment41_body_reviewed": False, "scope": "Pinned embedded content; no claim of original ZIP/file custody or live issue state"}


def test_plan() -> dict:
    return {"schema": "quantbt.test_execution_plan.v1_4", "status": "Q121_01_REGISTERED_FUTURE_PHASES_NOT_RUN",
            "phase": "Q121-01", "source_baseline": "626805e88da14c92057f2db113c6766a923ea40f",
            "host_profile": "baseline_manifest.json", "limits": {"cpu_threads": 1, "financial_workers": 1,
            "working_rss_bytes": 1073741824, "per_case_timeout_seconds": 60, "suite_timeout_seconds": 600,
            "retained_bytes": 33554432, "scratch_bytes": 67108864, "disk_reserve_bytes": 5368709120},
            "network_in_test_run": False, "build_or_dependency_install": False,
            "timeout_is_pass": False, "skip_counts_as_pass": False,
            "suite_classes": ["TINY_DOMAIN", "MANIFEST_MUTATIONS", "BOUNDED_EXISTING_REGRESSIONS"],
            "commands": ["$QBT_PYTHON -B -m tools.q121_baseline.capture --output NEW_IGNORED_LANE",
                         "$QBT_PYTHON -B -m pytest -q tests/upgrade/test_q121_baseline.py",
                         "$QBT_PYTHON -B -m pytest -q tests/test_portfolio_account_review_fixes.py -k 'funding_daily or gapped_funding or opposite_side_execution_fees or partial_reduction'",
                         "$QBT_PYTHON -B -m pytest -q tests/test_phase30c_native_event_endpoint_lifecycle.py -k 'accepts_order_commands or converts_legacy_intents or bracket_uses_parent'"],
            "phase16_only": ["fresh wheel/sdist installation", "CPython3.11-3.13 Ubuntu22.04/24.04 matrix", "release artifact certification"],
            "affected_dependency_policy": "explicit route/contract/profile graph, no whole-study optimizer rerun",
            "benchmark_plan_ref": "benchmark_plan.json", "seed": 731,
            "evidence_count_policy": "pytest cases, actual financial invocations and requirement rows counted separately"}


def build(root: Path, capture: dict, *, receipts: dict | None = None, assembly_only: bool = False) -> dict:
    admission = {"status": "SYNTHETIC_ASSEMBLY_ONLY_NOT_QUALIFIED"} if assembly_only else admit_capture(root, capture, receipts or {})
    guide = root / "upgrade" / GUIDE
    if digest(root / "upgrade" / COMPANION) != COMPANION_SHA:
        raise ValueError("historical companion hash differs from owner input")
    bindings = source_bindings(root)
    records = guide_records(guide)
    wps = guide_work_packages(guide)
    for row in wps:
        if row["phase"] == "Q121-01":
            row["status"] = "DRAFT_ASSEMBLY_ONLY" if assembly_only else "REVIEW_READY_BASELINE_SCOPE_ONLY"
    b0 = capture["b0"]
    env = b0["prefix"]
    baseline = {"schema": "quantbt.baseline_manifest.v1", "approved_source_base": "626805e88da14c92057f2db113c6766a923ea40f",
                "captured_source_commit": capture["source_commit"],
                "evidence_admission": admission,
                "branch": "feat/v1.2.1-economics-apf", "b0": portable(b0, root, env),
                "b1": portable(capture["b1"], root, env), "b2": capture["candidate_b2"],
                "guide_sha256": GUIDE_SHA, "companion_sha256": COMPANION_SHA,
                "artifacts": capture["artifacts"], "protected_runtime_source": capture["protected_runtime_source"],
                "fresh_process_identity_repeated": capture["fresh_process_identity_repeated"],
                "b0_b1_observations_equal": capture["b0_b1_observations_equal"],
                "excluded_environment": {"label": "checkout/.venv", "reason": "editable core1.1.1/native0.4.2 stale pair; not used for qualification"},
                "source_metadata_warning": "B1 importlib metadata can see stale src/egg-info1.1.1; imported __version__ and pyproject are1.2.0, exact files compared independently",
                "locks": {p: digest(root / p) for p in ("uv.lock", "pyproject.toml", "rust/Cargo.lock", "rust/native_event/Cargo.toml", "contracts/native_event_product_registry.json")},
                "rust_toolchain": {name: subprocess.check_output([name, "--version"], text=True).strip() for name in ("rustc", "cargo")},
                "native_binary_build_toolchain": "NOT_EXPOSED_BY_RETAINED_WHEEL; local rustc is not asserted to be the wheel compiler",
                "native_build_not_performed": True, "public_index_refreshed": False}
    source = {"schema": "quantbt.source_binding_map.v1", "source_commit": capture["source_commit"], "routes": bindings,
              "notes": ["SOURCE_VERIFIED is not runtime qualification", "native_portfolio default is Numba, options ledger is Python",
                        "Rust specialized executors are not generic-route promotion", "APF facade absent; closest reuse surfaces explicit"]}
    capabilities = [{"id": key, "scope": scope, "binding_id": binding,
                     "owner_phases": [f"Q121-{n:02}" for n in phases], "contract": contract,
                     "promotion": "NOT_PROMOTED", "current_maturity": "SOURCE_INVENTORIED; consult source map and issue dispositions",
                     "account_policy": "declare product/currency/partition-specific tuple; no blanket isolated/hedging/PM support",
                     "data_profile_claim": "DECLARED_MODEL_ONLY_UNTIL_ROW_QUALIFIED"}
                    for key, scope, binding, phases, contract in CAPABILITIES]
    release = {"schema": "quantbt.release_capability_matrix.v1", "status": "FROZEN_CANDIDATE_SCOPE_NOT_RELEASE_APPROVAL",
               "target_core": "1.2.1", "baseline_native": "0.4.3", "candidate_native": "NEW_ARTIFACT_REQUIRED",
               "candidate_native_decision": "Q121-02 must freeze package/API/schema/ABI versions before changing the boundary; no reuse of baseline wheel for new capabilities",
               "no_scope_demotion_without_owner": True, "public_defaults_changed": False,
               "current_platform_scope": "Linux x86_64 glibc CPython3.11-3.13; Ubuntu22.04/24.04 qualification stays future",
               "required_contract_tuples": [
                   {"id": "LINEAR-CLOSE", "products": ["linear_quote_settled"], "account": "single_quote_gross_cross", "inventory": "netting_per_instrument", "execution": "close_target; Python/Numba and explicit Rust as separately qualified", "fees": "one_way_execution_notional", "carry": "explicit_events_or_declared_interval_compatibility"},
                   {"id": "EVENT-V2-V3", "products": ["linear_quote_settled"], "account": "single_quote_gross_cross", "inventory": "netting", "execution": "v2-close OR v3-next-open, never conflated", "feedback": "declared actor clock; arbitrary callbacks remain Python-owned"},
                   {"id": "SPOT-CREDIT", "products": ["fully_funded_spot", "bounded_credit_spot"], "account": "native_currency_asset_debt_claim_book", "inventory": "net_spot_inventory_with_explicit_debt", "funding": "no_spot_funding", "borrow": "authorization_capacity_rate_units_and_repayment_required"},
                   {"id": "INVERSE", "products": ["fixed_quote_face_base_settled_inverse"], "account": "native_base_wallet_plus_liabilities", "valuation": "reciprocal_payoff_plus_reporting_FX", "risk": "whole_account_native_numeraire_and_declared_factors"},
                   {"id": "NLEG-RECEIPT", "products": ["3plus_currency_graph", "rebase_receipt", "nonrebase_share"], "account": "native_currency_assets_debt_claims", "partition": "explicit_venue_entity_account", "execution": "actual_net_output_dependent_or_prefunded_independent; no_implicit_venue_atomicity", "settlement": "spendable_after_finality_only"},
                   {"id": "OPTIONS-EUROPEAN", "products": ["European_premium_option", "spot_or_perp_hedge"], "account": "one_authoritative_ledger_and_declared_currency_valuation", "lifecycle": "expiry_fixing_publication_payment_separate", "risk": "declared_scenario_profile_not_venue_exact", "unsupported": "American_physical_quanto_subtypes_require_separate_profile_certification"},
                   {"id": "L2-PARENT-RFQ", "execution": "qualified_synthetic_or_observed_book_and_declared_queue_latency", "parent": "original_target_vs_matched_portion_vs_remaining", "atomicity": "SIM_ACCOUNT_TRANSACTION / VENUE_MATCHED_PACKAGE / SETTLEMENT_FINALITY separately", "venue_claim": "firm_valid_accessible_profile_only"},
                   {"id": "APF-READONLY", "input": "sealed_returns_equity_flow_capital_lineage_with_role_overlap", "return_basis": "simple_capital_aggregation; eligible_log_dependence", "intervention": "read_only_research_plan_and_authoritative_replay_request", "authority": "no_order_capital_or_score_mutation"}],
               "not_implicitly_promoted": ["same_symbol_hedge_inventory", "isolated_collateral_liquidation", "historical_venue_exact_PM", "uncertified_RFQ", "all_strategy_checkpoint_restore"],
               "rows": capabilities}
    packs = []
    for key, phases, purpose in (
        ("ADP-CORE", [1, 2, 3, 4, 5, 6, 7, 8], "tiny independent units/postings/clock expectations"),
        ("ADP-L2", [2, 9, 10], "qualified snapshot/deltas/trades, sequence/depth/cadence/size"),
        ("ADP-CARRY", [5, 12], "entitlement/rates/ref prices/opening positions and sparse events"),
        ("ADP-RECEIPT", [5, 6, 7, 11, 12], "share/rebase/reward/debt/claim/liquidity"),
        ("ADP-NLEG", [8, 9, 10, 11, 12], "actual net currency outputs/fees/lots/partials/settlement"),
        ("ADP-DATED", [6, 7, 12], "expiry/fixing/publication/payment and hedge residual"),
        ("ADP-APF", [13, 14], "sealed return/equity/flow/capital/lineage artifacts"),
        ("ADP-SPARSE", [3, 4, 5, 6, 7, 12, 15], "sparse120-day accrual/expiry/correction/checkpoint boundaries"),
    ):
        packs.append({"id": key, "owner_phases": phases, "purpose": purpose,
                      "status": "SYNTHETIC_BASELINE_CONTROLS_ONLY" if key == "ADP-CORE" else "REQUIREMENTS_REGISTERED_NOT_QUALIFIED",
                      "classification": "SYNTHETIC_OR_OBSERVED_MUST_BE_SEPARATELY_DECLARED",
                      "opening_state": "START_FLAT_BY_DESIGN / RESTORE_CERTIFIED_SNAPSHOT / REPLAY_PREFIX; choose explicitly per fixture",
                      "required_envelope": ["instrument_id", "definition_revision", "quantity_unit", "price_role", "event_ts", "available_at", "effective_from", "known_from", "source_digest", "missing_reason"],
                      "observed_data_status": "NOT_RUN_NO_OBSERVED_PACK_ADMITTED_IN_Q121_01",
                      "local_provider_inventory": "NOT_PERFORMED; not a claim that local data is absent",
                      "allowed_claims": ["requirements and ownership registered"],
                      "not_allowed_claims": ["venue-exact", "hidden queue", "all-size depth", "historical profile qualified"]})
    observations = capture["observations"]
    pilots = [{"id": row["id"], "policy_type": "GENERIC_POLICY_CONTROL_NOT_PRIVATE_ALPHA",
               "code_ref": "tools/q121_baseline/repros.py", "code_sha256": digest(root / "tools/q121_baseline/repros.py"),
               "route": row["route"], "pack": "ADP-CORE", "opening_state": "START_FLAT_BY_DESIGN",
               "actual_status": row["status"], "actual_behavior": row["actual"],
               "qualification": "BASELINE_OBSERVATION_NOT_FAMILY_PROMOTION"} for row in observations["results"]]
    axes = [{"capability_id": row["id"], "scope": row["scope"],
             "contract_conformance": "NOT_RUN_FOR_Q121_TARGET",
             "observed_data_integration": "NOT_RUN", "empirical_model_calibration": "NOT_RUN",
             "baseline_evidence": "issue_repro_matrix.json", "promotion": "NOT_PROMOTED"} for row in capabilities]
    documents = {
        "baseline_manifest.json": baseline, "source_binding_map.json": source,
        "issue_repro_matrix.json": {"schema": "quantbt.issue_repro_matrix.v1", "intake": issue_intake(guide),
                                    "source_base": capture["source_commit"], "observations": observations,
                                    "private_reporter_scripts_read": False, "runtime_fixed": False},
        "release_capability_matrix.json": release,
        "semantic_change_register.json": {"schema": "quantbt.semantic_change_register.v1",
            "implemented_financial_changes": [], "clarifications": [{"id": key, "phases": phases, "contract": contract,
            "status": "FROZEN_REQUIREMENT_NOT_IMPLEMENTED"} for key, phases, contract in SEMANTICS],
            "decisions": [{"id": "ADR-Q121-01-BASELINE", "decision": "B0 installed/noneditable exact artifact, B1 explicit source; exclude stale repo venv"},
                          {"id": "ADR-Q121-01-COMPAT", "decision": "reuse existing public forms/defaults and economic authorities; version new semantics, never preserve a known bug as financial parity"},
                          {"id": "ADR-Q121-01-DATA", "decision": "Data Layer owns acquisition; no network in execution; stable identity takes precedence over companion sketch"},
                          {"id": "ADR-Q121-01-PERF", "decision": "freeze guide31.7 same-contract ratio defaults; actual performance comparisons remain NOT_MEASURED"}],
            "downstream_actions": [{"id": "NATIVE-VERSION", "owner_phase": "Q121-02", "status": "DESIGN_DECISION_REQUIRED_BEFORE_BOUNDARY_CHANGE"},
                                   {"id": "DOC-PROMOTION-VERSION", "owner_phase": "Q121-15/16", "status": "KNOWN_DOC_DRIFT", "paths": ["docs/native/public_rust_promotion.md", "docs/architecture/native-rust.md"]}]},
        "benchmark_plan.json": performance_plan(),
        "acceptance_data_manifest.json": {"schema": "quantbt.acceptance_data_manifest.v1_4", "packs": packs,
            "companion": {"path": "upgrade/" + COMPANION, "sha256": COMPANION_SHA},
            "consumer_status": "PROPOSED_HANDSHAKE_RECONCILE_ACTUAL_OUTPUTS_IN_Q121_02",
            "data_requirements_delta": ["actual immutable producer manifest/schema and coverage", "source/definition versus stable identity mapping", "available/known/effective times and units", "opening state and gap/depth/size evidence"],
            "download_or_collector_run": False},
        "acceptance_coverage_matrix.json": {"schema": "quantbt.acceptance_coverage_matrix.v1_4", "record_count": 310,
                                          "guide_sha256": GUIDE_SHA, "rows": coverage_rows(records, bindings)},
        "real_strategy_pilot_registry.json": {"schema": "quantbt.real_strategy_pilot_registry.v1_4", "generic_controls": pilots,
            "private_alpha_tests_run": 0, "future_family_pilots": "Q121-12 must register actual public policies/data/behavior coverage; this baseline does not qualify them"},
        "test_execution_plan.json": test_plan(),
        "visualization_requirements.json": {"schema": "quantbt.q121.visual_requirements.v1", "renderer_implementation_status": "NOT_CHANGED",
            "existing_bindings": [{"path": "src/quantbt/viz/plots.py", "symbols": ["quick_plot", "tearsheet"], "returns": "None/show legacy"},
                                  {"path": "src/quantbt/metrics/reporting/plot.py", "symbols": ["plot_reporting_account"], "returns": "Figure with explicit reporting request"}],
            "domains": ["target_portfolio", "funding_basis_calendar", "receipt_debt", "triangle_nleg_crossvenue", "orders_parent_tasks", "spread_RFQ", "options_expiry_hedge", "WFO", "APF"],
            "canonical_fields": ["run_contract_profile_ids", "account_partition_leg_instrument", "units_numeraire", "event_available_receive_times", "requested_accepted_filled_working", "actual_projected_stress", "fees_carry_debt_claims", "scope_validity_retention_reason"],
            "style": {"themes": ["light", "dark"], "font": "compact sans-serif for new views; preserve current API behavior", "identity_colors": "consistent per leg and figure", "comparators": "separate actual/projected/stress by line style and labels", "legends": "deduplicate; outside dense plots; long-leg keyed table"},
            "existing_static_risks": ["legacy normalization uses first displayed mark", "daily reduction can hide intraday extrema", "tearsheet price-only attribution omits multiplier/cost/carry/FX", "monthly missing support and empty/single-point layouts need explicit handling"],
            "field_ownership": "Q121-02/04..14 introduce authoritative domain fields; Q121-15 rendering/integration, Q121-16 installed/export QA",
            "not_allowed": ["infer zero activity from no retained fills", "fabricated PnL", "implicit execution replay", "audit every score-only trial", "claim all layouts/privacy qualified from two baseline images"]},
        "certification_scope_matrix.json": {"schema": "quantbt.certification_scope_matrix.v1_4", "rows": axes,
                                            "phase01_scope": "SOURCE_PROVENANCE_REPRODUCTION_AND_PLANNING_ONLY"},
        "work_package_tracker.json": {"schema": "quantbt.work_package_tracker.v1", "rows": wps},
    }
    errors = validate_manifests(root, documents)
    if errors:
        raise ValueError(errors)
    return documents


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if not any(output.is_relative_to(ROOT / prefix) for prefix in (".maturin/q121-01", "docs/upgrades/q121-01")):
        raise ValueError("output is outside registered evidence roots")
    output.mkdir(parents=True, exist_ok=True)
    documents = build(ROOT, json.loads(args.capture.read_text()), receipts=load_receipts(args.capture.parent))
    for name, value in documents.items():
        write(output / name, value)
    print(json.dumps({"status": "MANIFESTS_VALIDATED_NO_PROMOTION", "documents": len(documents),
                      "requirements": 310, "work_packages": 96}))


if __name__ == "__main__":
    main()
