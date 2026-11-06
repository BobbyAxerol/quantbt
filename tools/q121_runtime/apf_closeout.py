"""Verify final local APF evidence without rebuilding or replaying execution."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

from owner import runtime_owner
import qualify

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT/".maturin/q121-13/attempt-001"
DOC = ROOT/"docs/upgrades/q121-13"


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(name, value):
    path = DOC/name
    if path.exists():
        raise ValueError("never overwrite a sealed closeout: "+name)
    path.write_text(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n")


def main():
    qualify.LANE = LANE
    names = ("final-functional-regression","architecture-final","api-inventory-check",
             "installed-core-recovery-v1","public-workload-measure")
    receipts = {name:read(LANE/name/"receipt.json") for name in names}
    for name,r in receipts.items():
        if r["status"] != "PASS" or not r["source_unchanged"] or sha(LANE/name/"command.log") != r["log_sha256"]:
            raise ValueError("failed/tampered required receipt: "+name)
    if read(LANE/"final-functional-regression/source-pins.json") != qualify.pins():
        raise ValueError("source changed after final scoped regression")
    cleanup = read(LANE/"cleanup.json")
    if cleanup["status"] != "PASS" or cleanup["protected_mismatches"]:
        raise ValueError("cleanup not qualified")
    current = list(ET.parse(LANE/"final-functional-regression/junit.xml").getroot().iter("testcase"))
    if any(c.find("failure") is not None or c.find("error") is not None or c.find("skipped") is not None for c in current):
        raise ValueError("selected failures/skips cannot become PASS")
    old = list(ET.parse(LANE/"boundary-rights-regression-v3/junit.xml").getroot().iter("testcase"))
    historical = [{"class":c.attrib["classname"],"name":c.attrib["name"],"status":"FAIL_RETAINED_HISTORICAL_SOURCE_LOCK_NOT_CURRENT_FINANCIAL_PARITY"}
                  for c in old if c.find("failure") is not None or c.find("error") is not None]
    package = read(LANE/"core-package-v1.json")
    for name,digest in package["artifacts"].items():
        if sha(ROOT/name) != digest:
            raise ValueError("artifact changed")
    for name,digest in package["source_files"].items():
        if sha(ROOT/"src"/name) != digest:
            raise ValueError("installed artifact source differs")
    apf = [c for c in current if c.attrib["classname"].startswith("tests.apf_q12113.")]
    tests = dict(selected_passed=len(current),apf_passed=len(apf),failed=0,skipped=0,
                 historical_source_lock_cases_deselected=len(historical))
    base = dict(schema="quantbt.q12113.local_qualification.v1",status="LOCAL_SCOPED_PASS",
        baseline="b618ca6",tests=tests,source_pins_sha256=sha(LANE/"final-functional-regression/source-pins.json"),
        receipts={name:{"path":str((LANE/name/"receipt.json").relative_to(ROOT)),"sha256":sha(LANE/name/"receipt.json")}
                  for name in names},artifacts=package["artifacts"],cleanup=cleanup,
        historical_nonpass=historical,source_scope="CURRENT_PHASE_SOURCE_AND_FUNCTIONAL_GATES_NOT_REWRITTEN_MET_HISTORY",
        native_builds=0,financial_replays=0,private_data=False,new_environments=0,
        installed_scope="CPYTHON312_LOCAL_CLEAN_WHEEL_TARGET; SDIST_SOURCE_EXACT; NOT_FINAL_RELEASE_PAIR",
        future="Q12114_15_16_NOT_STARTED",publication="NOT_AUTHORIZED")
    save("local_qualification.json",base)
    save("apf_source_contract_receipts.json",dict(schema="quantbt.q12113.source_receipts.v1",
        source_pins=base["source_pins_sha256"],commands=base["receipts"],artifacts=package["artifacts"],
        package_source_files=len(package["source_files"]),installed_proof=str((LANE/"core-package-v1.json").relative_to(ROOT)),
        native="EXACT_Q12112_CANDIDATE002_RETAINED_NOT_IMPORTED_OR_REBUILT",
        financial_sources="RUST_CORE_BACKENDS_WFO_OPTIMIZATION_AND_LEGACY_METRICS_UNCHANGED_FROM_B618CA6"))
    tests_by_file = {}
    for c in apf:
        tests_by_file.setdefault(c.attrib["classname"],[]).append(c.attrib["name"])
    save("archive_security_tests.json",dict(schema="quantbt.q12113.archive_security.v1",status="PASS_WITHIN_SCOPE",
        cases=tests_by_file.get("tests.apf_q12113.test_sources",[]),
        mutation_axes=["traversal","symlink_parent_race","duplicate_identity","nonfinite_and_duplicate_json",
            "partial_commit","sealed_prefix_append","wrong_prefix_hash","root_replacement","bounded_bytes_rows_scan"],
        resolver="TRUSTED_CALLER_PLUGIN_NOT_ARBITRARY_PYTHON_SANDBOX"))
    save("asof_archive_mutation_tests.json",dict(schema="quantbt.q12113.asof_mutations.v1",status="PASS_WITHIN_SCOPE",
        cases=tests_by_file.get("tests.apf_q12113.test_boundaries_and_rights",[]),
        certificate="CATALOG_VINTAGE_RETURN_MASKS_AND_ROLE_ELIGIBILITY; NOT_Q12114_ALLOCATOR_FIT",
        invariants=["unseen_revision_cannot_change_old_membership_or_result","original_snapshot_immutable_after_restatement",
            "no_future_fx_join_or_peg","straddling_is_oos_requires_boundary_valuation","negative_crossing_survives_recap"]))
    rows = []
    partial = {14:"CONSTANT_RETURN_PREREQUISITE_ONLY_CORRELATION_Q12114_NOT_RUN",
        16:"SIMPLE_LOG_ALGEBRA_ONLY_PORTFOLIO_Q12114_NOT_RUN",
        22:"SAMPLE_PLAN_ONLY_COVARIANCE_Q12114_NOT_RUN",23:"ASOF_MEMBERSHIP_ONLY_ALLOCATOR_Q12114_NOT_RUN",
        26:"LINEAGE_COUNTS_ONLY_DIVERSITY_Q12114_NOT_RUN",36:"UNIVERSE_INVALIDATION_ONLY_COVARIANCE_Q12114_NOT_RUN"}
    for i in (*range(1,28),*range(35,41)):
        rows.append(dict(requirement=f"API-{i:02d}",status=partial.get(i,"PASS_WITHIN_Q12113_SCOPE"),
            evidence="local_qualification.json",downstream="Q12114_15_16_RETAIN_THEIR_OWNING_CLAIMS"))
    for name in ("A121-01","A121-02","A121-03","A121-04","A121-05","A121-06","A121-07","A121-08",
                 "A121-11","A121-12","A121-14","A121-23","A121-24","R121-10","R121-16","CAU-12","CAU-15","ECO-09","ECO-10"):
        rows.append(dict(requirement=name,status="Q12113_CHILD_EVIDENCE_ONLY_NOT_CROSS_PHASE_CLOSURE",
            evidence="local_qualification.json",scope="READ_ONLY_SNAPSHOT_NORMALIZATION_AND_INSTALLED_LOCAL_PUBLIC_API"))
    save("acceptance_coverage_matrix.json",dict(schema="quantbt.q12113.coverage.v1",rows=rows,
        test_cases=tests_by_file,original_register_records=310,new_independent_requirement_records=0,
        note="Requirement records are not test counts; downstream statistics/replay/render/remote gates remain open."))
    save("acceptance_data_manifest.json",dict(schema="quantbt.q12113.data.v1",pack="ADP-APF",
        classification="PUBLIC_SYNTHETIC_HAND_COMPUTABLE_AND_DECIMAL_ORACLES",private_alpha=False,network=False,
        guide_sha256=sha(ROOT/"upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md"),
        companion_sha256=sha(ROOT/"upgrade/QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md"),
        examples="folder_and_frames_examples.py",expected="return_normalization_fixtures/expected.json"))
    save("certification_scope_matrix.json",dict(schema="quantbt.q12113.three_axes.v1",
        contract_conformance="PASS_WITHIN_DECLARED_READ_ONLY_APF_SCOPE",
        observed_data_integration="NOT_RUN_NO_OBSERVED_ARCHIVE_ADMITTED; NOT_NEEDED_FOR_SYNTHETIC_PROTOCOL_CONFORMANCE",
        empirical_model_calibration="NOT_APPLICABLE_NO_MATCHER_OR_STATISTICAL_MODEL_CALIBRATION_IN_PHASE13",
        installed_public="LOCAL_CP312_EXACT_CORE_WHEEL_ONLY",release="Q12116_NOT_RUN_NOT_AUTHORIZED"))
    save("real_strategy_pilot_registry.json",dict(schema="quantbt.q12113.pilots.v1",
        classification="READ_ONLY_ARTIFACT_PILOT_NOT_AN_ALPHA_RUN",financial_invocations=0,
        example="folder_and_frames_examples.py",installed_receipt=base["receipts"]["installed-core-recovery-v1"],
        private_alpha=False,profitability_claim=False))
    save("apf_public_api_map.json",dict(schema="quantbt.q12113.api_map.v1",
        service="quantbt.diagnostics.QuantBTDiagnostics",alias="quantbt.diagnostics.apf.APF",
        operations=["catalog","qualify","prepare_returns","apf","clear"],
        sources=["DirectoryEvidenceSource","InMemoryEvidenceSource","ResolverEvidenceSource"],
        results=["APFResult.to_dict","to_json","markdown","page","export"],
        cli="python -m quantbt.diagnostics.apf",example="folder_and_frames_examples.py",
        selection="PINNED_RUN_SET_ONLY_NO_BEST_RUN_OR_AUTO_REPRESENTATIVE_SELECTION",
        package_consumer=base["receipts"]["installed-core-recovery-v1"],
        deeper_analytics="Q12114_NOT_IMPLEMENTED_BY_THIS_PHASE"))
    save("canonical_view_manifest.json",dict(schema="quantbt.q12113.views.v1",
        numerical_owner="metrics.reporting.flow_units + shared drawdown kernel",
        views=["canonical_return_panel.rows","unit_path_with_boundary_extrema","physical_path",
            "per_output_metrics_and_reasons","comparability_eligible_and_descriptive_support","input_inventory"],
        field_versions=["net_mtm_twr_v1","canonical_apf.v1"],
        renderer="Q12115_16_NOT_CERTIFIED; CONSUMERS_MUST_NOT_RECOMPUTE_FINANCIAL_FIELDS"))
    save("source_revision_dependencies.json",dict(schema="quantbt.q12113.revisions.v1",
        policy="EXACT_SOURCE_REVISION_DAG_OR_INDEPENDENT_PROVENANCE; UNKNOWN_RECONCILIATION_BLOCKS",
        source_kinds=["valuation","fill","fee","carry","settlement","reward","flow","fx","capital"],
        vintage="ORIGINAL_SNAPSHOTS_IMMUTABLE; RESTATEMENTS_NEW_RUNKEY_REVISION",
        derived_finance="NO_IMPLICIT_REPLAY_OR_RECOMPUTATION",witness="asof_archive_mutation_tests.json"))
    save("performance.json",read(LANE/"apf-performance.json"))
    save("latest_receipt.json",dict(schema="quantbt.q12113.latest.v1",qualification="local_qualification.json",
        sha256=sha(DOC/"local_qualification.json"),status=base["status"],publication="NOT_AUTHORIZED"))
    print(json.dumps(dict(status=base["status"],tests=tests,artifacts=package["artifacts"]),sort_keys=True))


if __name__ == "__main__":
    with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock",phase="q121-13-closeout",command=sys.argv):
        main()
