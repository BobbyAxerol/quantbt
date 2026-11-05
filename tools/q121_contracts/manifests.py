"""Emit portable contract deliverables without rewriting historical receipts."""

from __future__ import annotations

import argparse
from dataclasses import MISSING, fields
from hashlib import sha256
import json
from pathlib import Path

from quantbt.contracts import data
from quantbt.contracts._shared import canonical_json


ROOT = Path(__file__).resolve().parents[2]
FIXTURE = "tests/fixtures/q12102_data/adp_core"
GUIDE = "upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md"
COMPANION = "upgrade/QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md"


def digest(path):
    return sha256((ROOT / path).read_bytes()).hexdigest()


def documents():
    schemas = {kind.__name__: [{"name": f.name, "type": str(f.type),
        "required": f.default is MISSING and f.default_factory is MISSING} for f in fields(kind)]
        for kind in (data.DataIntervalV1, data.OpeningStateV1, data.DataLayerV1,
                     data.DataRequirementV1, data.DataCapabilityManifestV1, data.DataCapabilityRequestV1)}
    modes = {
        "START_FLAT_BY_DESIGN": {"schema_status": "SUPPORTED", "mini_reader": "SUPPORTED", "required_artifacts": []},
        "RESTORE_CERTIFIED_SNAPSHOT": {"schema_status": "SUPPORTED", "mini_reader": "REJECTS_NOT_IMPLEMENTED",
            "required_artifacts": ["artifact_ref", "sha256", "certification_ref"],
            "financial_restore_status": "NOT_IMPLEMENTED_IN_Q121_02"},
        "REPLAY_PREFIX": {"schema_status": "SUPPORTED", "mini_reader": "REJECTS_NOT_IMPLEMENTED",
            "required_artifacts": ["artifact_ref", "sha256", "certification_ref"],
            "financial_prefix_replay_status": "NOT_IMPLEMENTED_IN_MINI_READER"},
    }
    profile_rows = [
        {"kind": "product", "policy": "linear_quote_v1", "fields": ["policy"]},
        {"kind": "fee", "policy": "one_way_quote_rate_v1", "fields": ["policy", "rate"]},
        {"kind": "carry", "policy": "disabled_v1", "fields": ["policy"]},
        {"kind": "risk", "policy": "linear_gross_cross_v1", "fields": ["policy", "leverage_limit"]},
        {"kind": "settlement", "policy": "quote_cash_v1", "fields": ["policy"]},
    ]
    coverage = [
        ("T01/T77", "EXECUTION_SUBSET", "public alias/asset/venue rename + common-grid metadata change preserves single-instrument equity/positions/fees", "multi-venue economic scheduler not certified"),
        ("T02/E121-02/E121-14", "SCHEMA_GUARD", "signed/zero/bounded domains and inverse/quanto prerequisites", "nonlinear execution belongs to06"),
        ("T03/E121-03", "NUMERIC_ORACLE", "common lot0.30; capacity0.50; unequal native/package ratios", "actual multi-leg fills belong to08/11"),
        ("T04", "BUDGET_GUARD", "fee-inclusive non-quote conversion rejected, no gross-base next-leg claim", "base fee posting and consumption not run"),
        ("T05/T76/E121-01/E121-23/API-07", "REVISION_GUARD", "stable physical key, immutable vintages, knowledge/effective lookup, dynamic runtime refusal", "pending-order revision processing belongs to06/08"),
        ("T06", "DATA_GUARD", "missing mark/FX requirements fail; settlement mismatch no implicit FX", "valuation ledger belongs to04/06"),
        ("T07/T08", "UNSUPPORTED_LOWERING_GUARD", "unconsumed product/carry/profile policy cannot enter legacy linear execution", "dated funding/index execution not certified"),
        ("R121-01", "HANDSHAKE_GUARD", "independent schema/API/ABI/capability mismatches; actual installed0.4.3 lacks Q121 descriptor", "candidate0.4.4 native wheel not built"),
        ("R121-11/CAU-03/CAU-05/CAU-07", "PREFIX_DATA_GUARD", "UTC-ns, causal vintages, actual availability, assessment vs strategy roles; no bfill", "causal event scheduler/funding events belong to03/05"),
        ("API-03", "BOUND_ROOT_GUARD", "explicit root and checksummed snapshot; no newest-file resolver", "APF multi-root RunKey conflict handling belongs to13"),
        ("HDA-04/HDA-11/LEG-06/ATM-01/ATM-06", "UNIT_DEPTH_GUARD", "explicit native units, source sequence, price-region visible-size bounds", "hedge/atomic matching or fill success not certified"),
        ("ECO-05/ECO-08/ECO-12/ACC-02/ACC-03/ACC-11", "CONSUMER_GUARD", "missing layer vs explicit zero, borrow rate vs capacity, opening-state and coverage witnesses", "financial postings/settlement/account invariants for new products belong to04-12"),
    ]
    return {
        "numeric_policy.json": {
            "schema": "quantbt.numeric_policy.v1", "phase": "Q121-02",
            "exact": {"counts": "signed_int64", "intermediates": "checked_symmetric_signed_int128", "max_decimal_scale": 18,
                      "grids": "positive_exact_decimal_quantum", "exports": "decimal_strings_and_integer_counts", "tolerance": "NONE"},
            "analytics": {"representation": "finite_f64", "tolerance": "absolute_plus_relative_by_explicit_unit"},
            "price_domains": ["positive", "nonnegative", "signed", "bounded_inclusive"],
            "rounding": {"limit_buy": "floor", "limit_sell": "ceiling", "trigger_buy": "ceiling", "trigger_sell": "floor", "mark": "half_even",
                         "currency_posting": "per_event_explicit_policy_not_aggregate"},
            "common_lot": {"steps": ["0.06", "0.10"], "ratios": ["1", "1"], "common_step": "0.30", "capacity": "0.50", "feasible": "0.30"},
            "shared_corpus": {"path": "rust/crates/quantbt-domain/tests/fixtures/q121_numeric_v1.tsv", "sha256": digest("rust/crates/quantbt-domain/tests/fixtures/q121_numeric_v1.tsv")},
            "native_extension_status": "NOT_BUILT", "not_claimed": ["full fixed-point rewrite", "posted affordability from budget helper"]},
        "schema_compatibility_matrix.json": {
            "schema": "quantbt.q12102.schema_compatibility.v1", "candidate_pair": {"core": "1.2.1", "native": "0.4.4", "owner_approved": True},
            "package_metadata_current": {"core": "1.2.0", "native": "0.4.3"},
            "axes": {"legacy_native_api": "0.4", "legacy_core_abi": "0.5", "request": "quantbt.execution_request.q121.v1", "result": "quantbt.execution_result.q121.v1",
                     "instrument": "quantbt.instrument_definition.v1", "data": "quantbt.data_capability_manifest.v1", "numeric": "quantbt.numeric_policy.v1"},
            "readers": [{"schema": "prepared-execution-v2", "status": "LEGACY_SUPPORTED_WITHOUT_Q121_CAPABILITIES"},
                        {"schema": "quantbt.execution_request.q121.v1", "status": "BOUNDARY_NEGOTIATION_ONLY_NATIVE_EXECUTION_NOT_IMPLEMENTED"}],
            "old_native_new_requests": "REJECT_SCHEMA_HANDSHAKE_REQUIRED", "downgrade": "REJECT_IF_CAPABILITY_WOULD_BE_LOST", "publish": "NOT_AUTHORIZED"},
        "data_capability_contract.json": {
            "schema": "quantbt.q12102.data_contract.v1", "schemas": schemas,
            "clocks": "UTC-ns_int64_half_open_intervals", "limits": {"rows": 4096, "combined_json_bytes": 1048576},
            "projection": "confirmed_close_labelled_OHLCV_no_delayed_availability",
            "qualifications": ["manifest_declaration", "actual_checksummed_rows", "execution_capability_separate"],
            "no_implicit_substitutions": ["missing_to_zero", "rate_for_capacity", "last_book_across_gap", "latest_rule_for_history", "mark_or_FX_peg", "flat_for_open_campaign"],
            "provider_status": "NO_PROVIDER_OR_DOWNLOAD_ADDED", "observed_venue_status": "NOT_QUALIFIED"},
        "profile_fixture_catalog.json": {"schema": "quantbt.q12102.profile_catalog.v1", "basis": "SYNTHETIC_ONLY",
            "legacy_lowering_subset": profile_rows, "other_profile_payloads": "REJECT_ON_LEGACY_LOWERING",
            "tests": "tests/contracts/test_q121_identity_profiles.py", "new_products_execution": "NOT_QUALIFIED"},
        "fixture_catalog.json": {"schema": "quantbt.q12102.fixtures.v1", "packs": [{"pack_id": "ADP-CORE-Q12102-CONSUMER",
            "classification": "SYNTHETIC", "path": FIXTURE, "rows": 13, "instruments": 2,
            "files": {p.name: digest(str(p.relative_to(ROOT))) for p in sorted((ROOT / FIXTURE).glob("*.json"))},
            "scope": "CONSUMER_AND_NUMERIC_SUBSET_NOT_FULL_FINANCIAL_CHAIN", "opening_state": "START_FLAT_BY_DESIGN"}]},
        "acceptance_data_manifest.json": {"schema": "quantbt.q12102.acceptance_data_manifest.v1",
            "inherits": "docs/upgrades/q121-01/evidence/acceptance_data_manifest.json",
            "current_pack": FIXTURE, "data_source": "SYNTHETIC", "event_convention": "[start,end)",
            "observed_integration": "NOT_RUN", "economic_strategy_evidence": "NOT_RUN_NOT_REQUIRED_FOR_BOUNDARY_PHASE"},
        "acceptance_coverage_matrix.json": {"schema": "quantbt.q12102.acceptance_coverage.v1",
            "rows": [{"requirements": ids.split("/"), "evidence_class": kind, "expected": expected,
                      "limit": limit, "full_requirement_status": "PARTIAL_OR_LATER_PHASE_NOT_FULL_PASS"} for ids, kind, expected, limit in coverage]},
        "certification_scope_matrix.json": {"schema": "quantbt.q12102.certification_scope.v1",
            "source_boundary": "TESTED_SEPARATELY_SEE_QUALIFICATION_RECEIPT", "pure_rust_primitives": "DOMAIN_UNIT_TESTS_ONLY",
            "new_native_extension": "NOT_BUILT", "observed_data_integration": "NOT_QUALIFIED", "new_product_economics": "NOT_RUN",
            "existing_single_linear_execution": "RENAME_ORACLE_AND_V2_REGRESSION_ONLY", "remote": "NOT_RUN", "publication": "NOT_AUTHORIZED"},
        "real_strategy_pilot_registry.json": {"schema": "quantbt.q12102.pilot_registry.v1", "rows": [],
            "reason": "No private alpha or new financial study authorized for this contract phase"},
        "test_execution_plan.json": {"schema": "quantbt.q12102.test_plan.v1", "runner": "tools.q121_contracts.qualify",
            "numeric_threads": 1, "test_workers": 1, "rss_bytes": 1073741824, "suite_timeout_seconds": 600,
            "scratch_bytes": 402653184, "retained_bytes": 33554432, "disk_reserve_bytes": 5368709120,
            "native_build": "OFFLINE_DOMAIN_UNIT_ONLY_NO_EXTENSION", "benchmarks": "PREPARATION_COST_ONLY_NO_SPEEDUP_CLAIM"},
        "data_requirements_delta.json": {"schema": "quantbt.q12102.data_requirements_delta.v1",
            "guide": {"path": GUIDE, "sha256": digest(GUIDE)}, "companion": {"path": COMPANION, "sha256": digest(COMPANION)},
            "producer_consumer_deltas": ["permanent product identity separated from illustrative versioned funding ID", "strict decimal-string JSON mini adapter",
                "effective and knowledge/availability roles explicit", "actual row coverage/sequence/visible-size checks", "restore/prefix modes schema-only rejected by mini reader"],
            "missing_data": ["observed BTC/ETH execution slices", "venue rule vintages", "real L2/debt/settlement/fixing coverage"],
            "owner": "data_agent_acquires_QuantBT_consumes", "collection_performed": False},
        **{f"opening_state_manifests/{mode.lower()}.json": {"schema": "quantbt.q12102.opening_mode.v1", "mode": mode, **value} for mode, value in modes.items()},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--draft-revision", help="Record and replace only unsealed Q121-02 contract drafts")
    args = parser.parse_args()
    output = args.output.resolve()
    if output != ROOT / "docs/upgrades/q121-02":
        raise ValueError("write only the explicit Q121-02 deliverable root")
    changes = {}
    payloads = documents()
    for name, value in payloads.items():
        target = output / name
        if target.exists() and canonical_json(json.loads(target.read_text())) != canonical_json(value):
            if not args.draft_revision or not args.draft_revision.isalnum():
                raise ValueError(f"explicit draft revision required for {name}")
            changes[name] = {"old_sha256": sha256(target.read_bytes()).hexdigest(), "old_draft": json.loads(target.read_text()),
                             "new_sha256": sha256((json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()).hexdigest()}
    if changes:
        receipt = ROOT / ".maturin/q121-02/attempt-001" / f"contract-draft-{args.draft_revision}.json"
        with receipt.open("x") as stream:
            json.dump({"scope": "UNSEALED_CONTRACT_DRAFT_UPDATE_NOT_HISTORICAL_RECEIPT", "changes": changes}, stream,
                      indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")
    for name, value in payloads.items():
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        encoded = json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"
        if target.exists():
            if canonical_json(json.loads(target.read_text())) != canonical_json(value):
                target.write_text(encoded)
        else:
            target.write_text(encoded)
    print("Q121-02 portable contract deliverables emitted; no financial qualification inferred")


if __name__ == "__main__":
    main()
