"""Seal local APF research receipts after exact host cleanup, without replay."""
from pathlib import Path
import hashlib
import json
import shutil
import sys
import xml.etree.ElementTree as ET

from owner import runtime_owner
import qualify

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT/".maturin/q121-14/attempt-001"
DOC = ROOT/"docs/upgrades/q121-14"
NAMES = ("final-functional","native-shared-resource-regression","architecture-final","api-inventory-final",
    "public-controls-and-cli","public-cost-384","public-cost-2048")
BOOKKEEPING = {"tools/q121_runtime/apf14_regression.py","tools/q121_runtime/apf14_closeout.py"}
FINAL = "final-functional-v2"
REVIEWED_BEFORE = {
    "tests/metrics/test_boundaries.py":"d4af0c40559a014666dd09ac26770ac72e1cfc4b39b272f61b03819fc61f65fc",
    "tools/q121_runtime/apf14_closeout.py":"1dd473799f8b4f331f2df347f9c7bb65c02f94657563555b15172b69ff550a81",
    "tools/q121_runtime/apf14_regression.py":"85e9db989172517899abe5208028aa97289c6112edd603cfd543efbb539a4c2b"}


def reconciled_source(old,current):
    changes = {}
    for path,before in old.items():
        if current.get(path)==before:
            continue
        if REVIEWED_BEFORE.get(path)!=before or path not in current:
            raise ValueError("a producer's unreviewed pinned source changed: "+path)
        if path=="tests/metrics/test_boundaries.py":
            added = b'                or path.relative_to(ROOT).as_posix() == "src/quantbt/diagnostics/apf/research_metrics.py"\n'
            raw = (ROOT/path).read_bytes()
            if raw.count(added)!=1 or hashlib.sha256(raw.replace(added,b"",1)).hexdigest()!=before:
                raise ValueError("MET admission amendment exceeds the one reviewed post-run consumer")
        changes[path] = dict(before_sha256=before,after_sha256=current[path],
            role="SINGLE_POSTRUN_CONSUMER_ADMISSION_NO_METRIC_OR_PRODUCTION_CHANGE" if path.startswith("tests/")
                else "FINAL_RECEIPT_NAMING_AND_EXPLICIT_SOURCE_RECONCILIATION_ONLY")
    return changes


def coverage(nodes):
    rows = []

    def add(ids, tests, scope, status="LOCAL_CONTRACT_VERIFIED"):
        missing = set(tests)-nodes
        if missing:
            raise ValueError("coverage cites an unexecuted oracle: "+str(sorted(missing)))
        rows.extend(dict(requirement_id=r,status=status,pytest_nodes=tests,scope=scope,
            evidence=["local_qualification.json","apf_controls_results.json","apf_causality_execution_bridge.json"])
            for r in ids.split())

    add("I72-01",["test_capital_scale_preserves_return_risk_metrics"],
        "Return/risk invariance only; physical capital is explicit, not a dollar-capacity forecast.")
    add("I72-02",["test_begin_mid_end_deposit","test_withdrawal_does_not_create_investment_drawdown"],
        "Inherited exact flow-aware return authority, with independent boundary controls.")
    add("I72-03",["test_missing_not_flat_zero","test_constants_and_small_samples_are_not_zero_correlation"],
        "Missing/constant observations retain distinct validity and undefined statuses.")
    add("I72-04",["test_clone_splits_do_not_create_regularized_covariance_or_budget_benefit"],
        "Exact train-return clone and lineage grouping; no false extra independent budget.")
    add("I72-05 A121-13",["test_exact_clone_and_signed_negative_hedge_have_same_mi_ln_two",
        "test_joint_covariance_is_psd_signed_components_reconcile"],"Signed hedge and unsigned MI are separate.")
    add("I72-06",["test_zero_pearson_can_hide_shared_tail_losses"],"Zero linear correlation retains co-tail warning.")
    add("I72-07 A121-14",["test_joint_covariance_is_psd_signed_components_reconcile",
        "test_gap_blocks_complete_contribution_inference_and_row_number_lags",
        "test_universe_and_common_sample_change_invalidates_sample_plan"],
        "Joint complete sample/PSD validation, not pairwise-filled optimizer covariance.")
    add("I72-08 CAU-15",["test_same_pool_new_future_values_cannot_change_prefix_fit_or_weights",
        "test_hindsight_full_snapshot_cannot_be_row_sliced_into_training"],"Separately available train prefix only.")
    add("I72-09 A121-11",["test_future_baseline_and_missing_constituent_do_not_gain_causal_rights",
        "test_future_revision_mutation_cannot_change_asof_membership_or_result"],"Future registry/valuation rights excluded.")
    add("I72-10",["test_retrospective_role_stage_and_risk_mismatch_are_visible"],
        "Full-development input remains retrospective rather than relabeled OOS.")
    add("I72-11 API-33",["test_cash_dilution_is_not_candidate_edge",
        "test_capital_scale_preserves_return_risk_metrics"],"Pcash and equal-total-capital comparisons retained.")
    add("I72-12 I72-13 A121-16",["test_public_contribution_coherent_paths_attempts_and_train_only_weights"],
        "All grid attempts retained; no confirmation-selected best size or in-sample optimizer edge promoted.",
        "GUARD_VERIFIED_NO_AUTOMATIC_GRID_WINNER")
    add("I72-14",["test_joint_covariance_is_psd_signed_components_reconcile"],"Signed Euler components reconcile on common sample.")
    add("I72-15",["test_zero_variance_and_invalid_estimator_constraints_are_explicit",
        "test_no_flow_and_canonical_metrics"],"Undefined ratios use canonical metric statuses, not fabricated finite values.")
    add("I72-16 A121-19",["test_actual_shared_liquidity_and_equal_total_capital_differ_from_independent_sleeves",
        "test_borrow_requires_collateral_as_well_as_source_quota"],
        "Actual generic native shared-resource controls; no venue-wide or complete capacity claim.")
    add("I72-17 API-30",["test_changed_capital_requires_fresh_reactive_policy_not_static_commands"],
        "Fresh policy under changed cash; no replaying unchanged stale commands as policy proof.")
    add("I72-18",["test_incompatible_replay_bindings_do_not_certify_financial_reconciliation",
        "test_explicit_cost_and_cash_yield_no_double_sleeve_fees"],
        "Cost/binding differences remain explicit; no observed multi-venue netting calibration was admitted.",
        "PARTIAL_GENERIC_BINDINGS_OBSERVED_VENUE_NOT_EVALUATED")
    add("I72-19",["test_no_fill_still_has_held_asset_mark_to_market",
        "test_flow_boundary_peak_is_not_hidden_from_drawdown","test_mixture_uses_simple_returns_and_existing_metric_authority"],
        "Open MTM and boundary/negative-NAV drawdowns retained, not closed-PnL-only risk.")
    add("I72-20 API-34",["test_financial_and_wfo_authorities_are_unchanged_from_q12113_exit",
        "test_no_replay_occurs_when_only_return_analysis_is_requested"],"No score/default/capital/live-policy mutation.")
    add("I72-21",["test_cache_identity_covers_recipe_mandate_fit_and_source_after_revalidation",
        "test_typed_options_cannot_bypass_checks_through_a_cache_hit"],"Validated source, fit, mandate and recipe identities.")
    add("I72-22 ECO-09",["test_report_is_immutable_and_export_tables_reconcile",
        "test_representative_view_artists_use_canonical_paths_without_recomputation"],
        "Frame/folder/CLI receipt and table/artist parity; installed integration remains16.")
    add("API-28 ECO-10",["test_identity_units_vintage_and_changed_state_are_explicit",
        "test_later_native_nav_cannot_be_backdated_with_an_unrelated_request"],
        "Captured request/result and both evidence identities; no external supplier truth certificate.")
    add("API-29",["test_mixed_data_roles_not_promoted_by_container_name"],"Stages/roles remain separate, no cross-stage NAV stitch.")
    add("API-31 A121-22 CAU-16",["test_three_bridge_questions_are_separate_and_do_not_certify_venue",
        "test_missing_fields_and_fills_are_retained_not_zeroed_or_deleted",
        "test_raw_bridge_record_cannot_preserve_positive_claim_after_observed_identity_changes"],
        "Recorded facts, intent execution and policy replay claims separate; incomplete evidence cannot certify venue execution.")
    add("API-32 A121-10",["test_insufficient_tail_mass_not_rescued_by_ties",
        "test_fractional_tail_es_delegates_to_canonical_owner"],"Fractional ES/support and small-sample limits explicit.")
    add("A121-09",["test_sparse_active_only_panel_is_distinct_from_all_rows",
        "test_missing_activity_not_inferred_from_nonzero_returns"],"Unconditional returns primary; activity subset labeled.")
    add("A121-12",["test_retired_alias_and_worker_retry_do_not_inflate_lineages_or_disappear"],
        "Lineage/windows/block counts not mislabeled independent experiments.")
    add("A121-15",["test_paired_block_indices_share_shocks_and_do_not_wrap_or_scramble_inside_block"],
        "Shared paired indices and conditional-on-fit intervals; not refitted-procedure uncertainty.")
    add("A121-17",["test_materiality_is_not_a_demand_for_every_period_to_be_profitable",
        "test_cash_dilution_is_not_candidate_edge"],"Frozen materiality and risk thresholds; all inconclusive/null outcomes retained.")
    add("A121-18",["test_funding_constraints_are_explicit_not_hidden_leverage",
        "test_final_candidate_weight_cap_includes_existing_capital"],"Funding/cash/replacement/new-capital and reserve constraints explicit.")
    add("A121-20",["test_cash_dilution_is_not_candidate_edge"],
        "Four signed controls plus eight registered noise seeds; no universal type-I error or market-edge certificate.")
    add("A121-21",["test_explicit_cost_and_cash_yield_no_double_sleeve_fees",
        "test_empty_or_unknown_financial_evidence_is_not_reconciliation_pass"],
        "Net sleeve fees not charged twice; unknown savings/attribution stay unresolved, not invented.")
    add("A121-23",["test_gap_blocks_complete_contribution_inference_and_row_number_lags",
        "test_missing_activity_not_inferred_from_nonzero_returns"],"Missing mandatory inputs block the relevant claim, not all useful descriptive output.")
    add("A121-24",["test_no_replay_occurs_when_only_return_analysis_is_requested",
        "test_report_is_immutable_and_export_tables_reconcile"],"Read-only local reports; public renderer/installed closure remains15/16.")
    add("CAU-12",["test_revised_source_dependency_must_reconcile_and_old_vintage_stays_immutable",
        "test_future_event_mutation_does_not_change_observed_prefix_gaps"],"Corrections preserve original knowledge vintage and dependency reconciliation.")
    add("ACC-10",["test_changed_capital_requires_fresh_reactive_policy_not_static_commands",
        "test_actual_shared_liquidity_and_equal_total_capital_differ_from_independent_sleeves"],
        "Nonzero generic synthetic behavior only; no private real-strategy registry certification authorized.",
        "GENERIC_BEHAVIOR_VERIFIED_USER_ALPHA_NOT_CERTIFIED")
    expected = {f"I72-{i:02d}" for i in range(1,23)}|{f"API-{i:02d}" for i in range(28,35)}|{f"A121-{i:02d}" for i in range(9,25)}|{"CAU-12","CAU-15","CAU-16","ECO-09","ECO-10","ACC-10"}
    if {r["requirement_id"] for r in rows}!=expected or len(rows)!=len(expected):
        raise ValueError("coverage requirements missing or duplicated")
    return rows


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def save(name,value):
    with (DOC/name).open("x") as out:
        json.dump(value,out,sort_keys=True,indent=2,allow_nan=False)
        out.write("\n")


def main():
    qualify.LANE = LANE
    current = qualify.pins()
    receipts,extensions,reconciled = {},{},{}
    for name in NAMES:
        name = FINAL if name=="final-functional" else name
        path = LANE/name
        r = read(path/"receipt.json")
        if r["status"]!="PASS" or not r["source_unchanged"] or sha(path/"command.log")!=r["log_sha256"]:
            raise ValueError("required receipt failed/tampered: "+name)
        old = read(path/"source-pins.json")
        reconciled[name] = reconciled_source(old,current)
        additions = set(current)-set(old)
        if additions-BOOKKEEPING:
            raise ValueError("source qualification extension exceeds new bookkeeping files")
        extensions[name] = sorted(additions)
        receipts[name] = dict(path=str((path/"receipt.json").relative_to(ROOT)),sha256=sha(path/"receipt.json"))
    cleanup = read(LANE/"cleanup.json")
    if cleanup["status"]!="PASS" or cleanup["protected_mismatches"]:
        raise ValueError("host cleanup not qualified")
    cases = list(ET.parse(LANE/FINAL/"junit.xml").getroot().iter("testcase"))
    native = list(ET.parse(LANE/"native-shared-resource-regression/junit.xml").getroot().iter("testcase"))
    if any(c.find(t) is not None for c in (*cases,*native) for t in ("failure","error","skipped")):
        raise ValueError("selected failure/skip cannot become PASS")
    tests = dict(functional_passed=len(cases),q12114_passed=sum(c.attrib["classname"].startswith("tests.apf_q12114.") for c in cases),
        native_resource_regressions_passed=len(native),failures=0,skips=0,historical_met_source_lock_nonpass=31)
    controls = read(LANE/"apf-controls.json")
    report = read(LANE/"public-report/report.json")
    costs = [read(LANE/f"performance-{n}.json") for n in (384,2048)]
    oracle_nodes = {c.attrib["name"].split("[",1)[0] for c in (*cases,*native)}
    required = {"test_clone_splits_do_not_create_regularized_covariance_or_budget_benefit",
        "test_later_native_nav_cannot_be_backdated_with_an_unrelated_request",
        "test_same_pool_new_future_values_cannot_change_prefix_fit_or_weights",
        "test_raw_bridge_record_cannot_preserve_positive_claim_after_observed_identity_changes",
        "test_actual_shared_liquidity_and_equal_total_capital_differ_from_independent_sleeves",
        "test_borrow_requires_collateral_as_well_as_source_quota"}
    if not required<=oracle_nodes:
        raise ValueError("mandatory oracle nodes absent")
    coverage_rows = coverage(oracle_nodes)
    artifacts = {str(p.relative_to(ROOT)):sha(p) for p in LANE.glob("*.png")}
    artifacts.update({str(p.relative_to(ROOT)):sha(p) for p in (LANE/"public-report").iterdir() if p.is_file()})
    native_receipt = read(LANE/"native-candidate.json")
    if sha(ROOT/native_receipt["wheel"])!=native_receipt["wheel_sha256"]:
        raise ValueError("native custody changed")
    scope = dict(contract_conformance="PASS_WITHIN_DECLARED_PUBLIC_SYNTHETIC_SCOPE",
        observed_data_integration="NOT_RUN_NO_OBSERVED_ARCHIVE_ADMITTED",
        empirical_calibration="EIGHT_SEED_BOUNDED_NULL_CONTROLS_NOT_UNIVERSAL_ERROR_RATE_OR_MARKET_CALIBRATION",
        execution="ACTUAL_GENERIC_NATIVE_PILOTS_NOT_VENUE_PARITY",
        installed_release="Q12116_NOT_RUN_NOT_AUTHORIZED")
    base = dict(schema="quantbt.q12114.local_qualification.v1",status="LOCAL_SCOPED_PASS",baseline="9800fea",
        tests=tests,receipts=receipts,source_pins_sha256=sha(LANE/FINAL/"source-pins.json"),
        producer_source_extensions=extensions,reviewed_source_reconciliations=reconciled,
        extension_policy="TWO_ADDITIVE_BOOKKEEPING_FILES_AND_EXACT_MET_CONSUMER_ADMISSION; ALL_PRODUCER_PRODUCTION_AND_SCIENTIFIC_INPUTS_EXACT_UNCHANGED",
        artifacts=artifacts,native=native_receipt,cleanup=cleanup,evidence_axes=scope,
        native_builds=0,optimizer_runs=0,private_alpha=False,publication="NOT_AUTHORIZED")
    save("local_qualification.json",base)
    save("certification_scope_matrix.json",scope)
    save("performance.json",dict(schema="quantbt.q12114.performance.v1",cells=costs))
    save("apf_recipe_registry.json",dict(schema="quantbt.q12114.recipes.v1",registration=read(DOC/"test_execution_plan.json"),
        actual_recipe=report["analysis"]["recipe"],mandate=report["analysis"]["contribution"]["mandate"],
        source_recipe_id=report["analysis"]["recipe_id"],global_default_changed=False))
    def reduced(control):
        return dict(result_id=control["result_id"],support=control["support"],novelty=control["return_novelty"],
            cells=[dict(size=c["size"],status=c["status"],contrasts=c["contrasts"],metrics={p:{k:m[k] for k in
                ("account.total_return","period.mean_arithmetic","period.sharpe","drawdown.max_depth","period.loss_es")}
                for p,m in c["metrics"].items()}) for c in control["cells"]])
    save("apf_controls_results.json",dict(schema="quantbt.q12114.controls_summary.v1",
        controls={k:reduced(v) for k,v in controls["controls"].items()},
        null_controls=[dict(seed=v["seed"],result=reduced(v["result"])) for v in controls["null_controls"]],
        interpretation=controls["null_interpretation"],raw_sha256=sha(LANE/"apf-controls.json")))
    save("apf_mathematical_oracles.json",dict(schema="quantbt.q12114.oracles.v1",status="PASS_WITHIN_SCOPE",
        matched=dict(equal_simple_positive_negative_weights=0.,negative_hedge_mi_nats=0.6931471805599453,
            terminal_loss_drawdown=1.5,shared_native_nav=9900.,equal_capital_independent_nav=9800.,recorded_funding_nav=1000.2),
        pytest_nodes=sorted(oracle_nodes),native_resource_oracles="FRESH_SELECTED_PACKAGE_COLLATERAL_BORROW_RECALL_AND_ATOMIC_RISK_TESTS",
        counts_are_not_independent_economic_experiments=True))
    case_dir = DOC/"execution_bridge_cases"
    case_dir.mkdir(exist_ok=False)
    (case_dir/"registered_public_cases.json").write_text(json.dumps(dict(schema="quantbt.q12114.execution_cases.v1",
        native_artifact_sha256=native_receipt["wheel_sha256"],case_nodes=sorted(required),
        receipt=receipts["native-shared-resource-regression"],classification="GENERIC_MODELED_PUBLIC_NOT_OBSERVED_VENUE"),sort_keys=True,indent=2)+"\n")
    save("apf_causality_execution_bridge.json",dict(schema="quantbt.q12114.causality.v1",status="PASS_WITHIN_SCOPE",
        cases=sorted(required),request_binding="EXPLICIT_CAPTURED_ENDPOINT_REQUEST_RESULT_WITNESS",
        rights="SEPARATELY_AVAILABLE_TRAIN_PREFIX; EXACT_CUTOFF_AND_BOTH_BRIDGE_IDENTITIES",
        financial_execution_policy="SEPARATE_ACCOUNTING_INTENTS_AND_FRESH_REACTIVE_POLICY",
        source_corrections="EXPLICIT_RECONCILED_DEPENDENCY_VINTAGES_NO_SILENT_RESTATEMENT"))
    save("acceptance_coverage_matrix.json",dict(schema="quantbt.q12114.coverage.v1",
        rows=coverage_rows,
        pytest_cases={name:[c.attrib["name"] for c in cases if c.attrib["classname"]==name]
            for name in sorted({c.attrib["classname"] for c in cases if c.attrib["classname"].startswith("tests.apf_q12114.")})},
        inherited_requirement_records=310,new_independent_records=0))
    for source,target in (("report.json","apf_report.json"),("report.md","apf_report.md"),
                         ("marginal_allocation_surface.parquet","marginal_allocation_surface.parquet")):
        path = DOC/target
        if path.exists():
            raise ValueError("never overwrite an APF output")
        shutil.copyfile(LANE/"public-report"/source,path)
    save("apf_dossier_view_manifest.json",dict(schema="quantbt.q12114.view_manifest.v1",result_id=controls["consumer"]["result_id"],
        views=["contribution_light_dark","positioning_light_dark","registered_surface","factor_and_fit","execution_first_divergence"],
        canonical_artifacts=artifacts,representative_artist_parity="PASS",shared_renderer_and_installed="Q12115_16_PENDING"))
    save("phase-report.json",dict(phase_id="Q121-14",status=base["status"],source=base["source_pins_sha256"],tests=tests,
        work_packages={f"W{i:02d}":"LOCAL_SCOPED_QUALIFIED" for i in range(1,7)},evidence_axes=scope,
        source_authority="RAW_RUST_ACCOUNT_CORE_ENDPOINT_WFO_METRICS_UNCHANGED_FROM_9800FEA",
        release="NOT_AUTHORIZED",known_scope_limits=["No universal solver/allocator or continuous MI claim.",
            "No venue observed-record transport or full policy parity from accounting facts.",
            "Initial-unit projection rejects dynamic definition events; explicit revised producer evidence required.",
            "31 historical MET source locks remain non-PASS pending final-release source reconciliation."]))
    save("latest_receipt.json",dict(schema="quantbt.q12114.latest.v1",qualification="local_qualification.json",
        sha256=sha(DOC/"local_qualification.json"),status=base["status"],publication="NOT_AUTHORIZED"))
    print(json.dumps(dict(status=base["status"],tests=tests,artifacts=len(artifacts)),sort_keys=True))


if __name__=="__main__":
    with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock",phase="q121-14-closeout",command=sys.argv):
        main()
