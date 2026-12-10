"""Run the NEXT-07 regression on two isolated installs and one exact ELF."""

from __future__ import annotations

import argparse
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import sysconfig
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
EXECUTION_ROSTER = (
    "tests/q12116/test_hedge_financial_ledger.py",
    "tests/q12116/test_hedge_order_lifecycle.py",
    "tests/q12116/test_hedge_funding_liquidation.py",
    "tests/q12116/test_hedge_position_observers.py",
    "tests/q12116/test_hedge_audit_readback.py",
    "tests/q12116/test_hedge_pre_ci_risk.py",
    "tests/q12116/test_hedge_cross_pool.py",
    "tests/q12116/test_hedge_pool_roster.py",
    "tests/q12116/test_hedge_bar1m.py",
    "tests/q12116/test_hedge_bar1m_extension.py",
    "tests/q12116/test_hedge_bar1m_pool_roster.py",
    "tests/q12116/test_hedge_bar1m_risk_touch.py",
    "tests/q12116/test_oma_bar1m_cross_pool_delayed_maintenance.py::test_cross_pool_opening_hedge_uses_opening_risk_clock",
    "tests/q12116/test_oma_bar1m_cross_pool_delayed_maintenance.py::test_delayed_pool_secondary_ioc_binds_its_quote_and_bar",
    "tests/q12116/test_oma_bar1m_cross_pool_delayed_maintenance.py::test_delayed_pool_secondary_ioc_rejects_primary_quote",
    "tests/q12116/test_oma_bar1m_cross_pool_delayed_maintenance.py::test_cross_market_physical_hedge_reduces_only_quoted_side",
    "tests/q12116/test_oma_bar1m_active_maintenance.py::test_maintenance_retires_standing_gtc_before_ioc",
    "tests/q12116/test_bar1m_pooled_composition.py",
    "tests/q12116/test_bar1m_pooled_trading.py",
    "tests/q12116/test_close_ingress_contract.py::test_migration_only_executes_exact_calendar_labels",
    "tests/q12116/test_close_ingress_contract.py::test_migration_refuses_open_before_previous_close",
    "tests/families_q12112/test_next03_issue71_receipt.py",
    "tests/q12116/test_next03_issue71_portfolio.py",
)
RISK_ROSTER = (
    "tests/risk_q12107/test_joint_portfolio_margin.py",
    "tests/risk_q12107/test_venue_portfolio_margin.py",
    "tests/risk_q12107/test_venue_portfolio_margin_lifecycle.py",
    "tests/risk_q12107/test_oma_portfolio_risk.py",
    "tests/risk_q12107/test_venue_linear_admission.py",
    "tests/risk_q12107/test_binance_account_margin.py",
    "tests/risk_q12107/test_okx_options_margin.py",
    "tests/risk_q12107/test_venue_account_successor.py",
    "tests/risk_q12107/test_okx_venue_iv.py",
    "tests/risk_q12107/test_okx_derivative_mr8.py",
    "tests/risk_q12107/test_okx_liquidation_phases.py",
    "tests/risk_q12107/test_binance_closeout.py",
    "tests/risk_q12107/test_binance_live_takeover.py",
    "tests/risk_q12107/test_okx_settlement_credit.py",
    "tests/risk_q12107/test_okx_working_credit.py",
    "tests/risk_q12107/test_hp14_depth_packet_budget.py",
    "tests/risk_q12107/test_hp14_queue_revisions.py",
    "tests/q12116/test_oma_ordinary_margin.py::test_opposing_orders_at_one_way_limit_do_not_hold_two_sides_as_actual_positions",
)
CARRY_AND_READBACK_ROSTER = (
    "tests/carry_q12105/test_venue_order_quota.py",
    "tests/carry_q12105/test_native_carry.py::test_small_growth_is_preserved_until_interest_quantum_booking",
    "tests/carry_q12105/test_native_carry.py::test_full_effective_period_books_the_declared_exact_rate",
    "tests/carry_q12105/test_native_carry.py::test_effective_apy_rounding_uses_the_exact_reduced_power_when_available",
    "tests/options/test_phase2_iv.py",
    "tests/apf_q12114/test_bridge.py",
    "tests/apf_q12113/test_returns.py::test_late_opening_mark_gates_archived_return_and_pnl",
    "tests/apf_q12113/test_returns.py::test_fx_and_flow_keep_source_clocks_through_the_unit_prefix_and_recap",
    "tests/apf_q12113/test_returns.py::test_pending_valuation_status_is_masked_through_cold_archive_and_export",
    "tests/apf_q12113/test_service.py::test_resample_archive_preserves_late_source_and_opening_clocks",
    "tests/apf_q12114/test_regime_cohort_audit.py::test_closing_exposure_uses_its_own_clock_on_archive_readback",
    "tests/meta_selection/test_literal_label_intervals.py::test_cau10_rejects_backdated_same_clock_correction_including_archive_restore",
    "tests/meta_selection/test_literal_label_intervals.py::test_cau10_ordered_snapshot_requires_available_ancestry_through_multiple_corrections",
    "tests/q12116/test_historical_funding_handoff.py",
    "tests/q12116/test_funding_clock_and_identity.py",
    "tests/q12116/test_oma_bar1m_cross_pool_funding.py",
    "tests/q12116/test_oma_bar1m_intraminute_funding.py",
    "tests/q12116/test_oma_bar1m_funding_episode_custody.py",
    "tests/families_q12112/test_triangle_venues.py",
)
FOLLOWUP_ROSTER = (
    "tests/native_event/test_reactive_prepared_market_binding.py",
    "tests/native_event/test_static_prepared_authority.py",
    "tests/test_phase34b_native_event_prepared_score.py",
    "tests/q12116/test_next07_event_integrity.py",
    "tests/q12116/test_r3_b_chronology.py::test_v4_refuses_off_calendar_execution_clocks_before_the_account",
    "tests/q12116/test_r3_b_chronology.py::test_v4_checks_clock_of_order_below_the_lot_floor",
    "tests/q12116/test_r3_b_chronology.py::test_v5_retains_close_execution_for_off_calendar_direct_input",
    "tests/q12116/test_r3_b_chronology.py::test_v2_retains_close_execution_for_off_calendar_direct_input",
    "tests/q12116/test_r3_b_chronology.py::test_v4_replace_preserves_strategy_oco_ownership",
    "tests/q12116/test_r3_b_chronology.py::test_v4_rejected_replace_preserves_working_alias_and_priority",
    "tests/q12116/test_event_chronology_scalar.py::test_scalar_v4_compiled_tape_rejects_non_label_source_clock",
    "tests/apf_q12113/test_returns.py::test_physical_drawdown_requires_boundary_coverage_through_archive",
    "tests/apf_q12113/test_returns.py::test_physical_growth_uses_endpoints_when_an_intermediate_mark_is_missing",
    "tests/apf_q12113/test_returns.py::test_physical_metrics_require_economic_nav_authority_after_archive",
    "tests/apf_q12113/test_returns.py::test_positive_conversions_cannot_fabricate_a_zero_nav",
    "tests/apf_q12113/test_sources.py::test_archive_refuses_a_sealed_non_json_manifest",
    "tests/diagnostics/test_regime_joint_context.py::test_confirmation_uses_fresh_suffix_at_expiry",
    "tests/diagnostics/test_regime_joint_context.py::test_confirmation_retains_newer_support_but_resets_at_gap_and_label_change",
    "tests/diagnostics/test_regime_joint_context.py::test_legacy_confirmation_restores_when_the_complete_prefix_is_proved",
    "tests/diagnostics/test_regime_joint_context.py::test_legacy_confirmation_with_possible_lost_support_requires_raw_replay",
    "tests/meta_selection/test_literal_label_intervals.py::test_unreviewed_archive_preserves_correction_lineage_without_training",
    "tests/meta_selection/test_qms03_history.py::test_q3_t08_chunk_requires_source_and_restored_revision_ids_to_agree",
    "tests/carry_q12105/test_native_carry.py::test_effective_apy_half_period_boundary_survives_cross_product_overflow",
    "tests/carry_q12105/test_native_carry.py::test_large_full_apy_period_cancels_time_ratio_before_multiplying",
    "tests/q12116/test_r3_b_chronology.py::test_cau13_registered_static_tape_matches_raw_v4_and_cold_custody",
    "tests/q12116/test_r3_b_chronology.py::test_cau13_future_market_mutation_keeps_prefix_and_rebinds_whole_tape",
    "tests/q12116/test_r3_b_chronology.py::test_cau13_rejects_future_cutoff_tape_rewrite_and_wrong_profile_before_account",
    "tests/meta_selection/test_literal_label_intervals.py::test_cau10_target_interval_purge_gap",
    "tests/meta_selection/test_literal_label_intervals.py::test_cau10_protected_interval_endpoint_ties_and_publication",
    "tests/meta_selection/test_qms04_ridge.py::test_cau10_protected_history_binds_model_and_portable_handoff",
    "tests/q12116/test_r3_d_tape.py::test_clock_identity_cannot_alias_an_interior_close_or_command_timestamp",
    "tests/q12115/test_next05_retained_mode4.py",
    "tests/q12116/test_financial_metric_join.py::test_metric_join_preserves_dispatch_but_cannot_certify_incomplete_native_custody",
    "tests/meta_selection/test_qms06_prepared.py::test_active_scalar_observers_bind_original_strategy_and_native_work",
    "tests/test_perf_01_traceability_and_computation.py::test_public_endpoint_forwards_opt_in_perf01_profile",
)
RI_READBACK_ROSTER = (
    "tests/diagnostics/test_quick_native_cash.py::test_native_cash_reads_complete_appended_and_restored_stream_chain",
    "tests/diagnostics/test_quick_native_cash.py::test_native_cash_reads_opt_in_one_shot_stream",
    "tests/liquidity_q12109/test_public_depth.py::test_contiguous_close_bars_accept_delayed_receipt_without_reusing_closed_capacity",
    "tests/q12116/test_oma_bar1m_cross_pool_delayed_maintenance.py::test_apf_reads_the_committed_fill_at_the_client_cutoff",
    "tests/diagnostics/test_regime_provider_vintages.py",
    "tests/diagnostics/test_regime_joint_context.py::test_confirmation_one_shot_chunk_and_cold_checkpoint_are_identical",
    "tests/diagnostics/test_regime_joint_context.py::test_confirmation_checkpoint_caps_serialization_without_changing_state",
    "tests/diagnostics/test_regime_joint_context.py::test_stale_and_corrected_inputs_cannot_advance_original_checkpoint",
    "tests/diagnostics/test_quick_preflight.py::test_quick_rights_rechecked_after_apf_numeric_cache_fill",
    "tests/diagnostics/test_quick_preflight.py::test_quick_authorizes_before_duplicate_archive_loads",
    "tests/diagnostics/test_dossier_publication.py",
    "tests/diagnostics/test_regime_forward_comparison.py::test_literal_paired_summary_retains_every_registered_origin",
    "tests/apf_q12114/test_regime_cohort_audit.py::test_cli_keeps_audit_and_legacy_result_scope",
)
RI_PREFLIGHT_ROSTER = (
    "tests/diagnostics/test_quick_populations.py::test_static_reporting_inventory_refuses_original_stream_requests",
    "tests/liquidity_q12109/test_public_depth.py::test_delayed_native_bar_availability_refuses_before_import",
)
NAUTILUS_DEPTH_ROSTER = (
    "tests/q12116/test_nautilus_package_authority.py",
    "tests/q12116/test_same_bar_bracket_ownership.py",
    "tests/q12116/test_nautilus_depth_lifecycle.py",
    "tests/q12116/test_nautilus_partial_liquidity.py",
    "tests/test_phase5_4_endpoint_depth.py",
    "tests/test_phase5_4_debt_domain_validation.py",
)
MAC_ROSTER = (
    "tests/test_mac_p09_native_reference.py",
    "tests/test_mac_p09_session.py",
    "tests/test_mac_p10_capital.py",
    "tests/test_mac_p10_capital_session.py",
    "tests/test_mac_p11_joint.py",
    "tests/test_mac_p12_scope.py",
    "tests/test_mac_p12_transit.py",
    "tests/test_mac_p13_parameters.py",
    "tests/test_mac_p13_evidence.py",
    "tests/test_mac_p13_wfo.py",
    "tests/test_mac_release_actor_lifetime.py",
    "tests/test_mac_release_policy_receipts.py",
)
ROSTER_SHARDS = {
    "execution": EXECUTION_ROSTER,
    "risk": RISK_ROSTER,
    "carry-readback": CARRY_AND_READBACK_ROSTER,
    "follow-up": FOLLOWUP_ROSTER,
    "nautilus-depth": NAUTILUS_DEPTH_ROSTER,
    "ri-readback": RI_READBACK_ROSTER,
    "ri-preflight": RI_PREFLIGHT_ROSTER,
    "mac": MAC_ROSTER,
}
ROSTER = EXECUTION_ROSTER + RISK_ROSTER + CARRY_AND_READBACK_ROSTER + FOLLOWUP_ROSTER


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def record(path: Path, value: dict) -> None:
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def installed_member(module, wheel: Path, member: str) -> dict:
    path = Path(module.__file__).resolve()
    if not path.is_relative_to(Path(sys.prefix).resolve()):
        raise RuntimeError(f"module escaped the isolated consumer: {path}")
    with ZipFile(wheel) as archive:
        expected = sha256(archive.read(member)).hexdigest()
    if digest(path) != expected:
        raise RuntimeError(f"installed module differs from its wheel: {member}")
    return {"origin": str(path), "sha256": expected}


def worker(core: Path, native: Path, output: Path, selectors: tuple[str, ...] = ROSTER, *,
           without_native: bool = False) -> int:
    from importlib.abc import MetaPathFinder

    native_import_attempts = []

    class RejectNativeImport(MetaPathFinder):
        def find_spec(self, fullname, path=None, target=None):
            if fullname.partition(".")[0] == "_quantbt_native":
                native_import_attempts.append(fullname)
                raise AssertionError(f"RI preflight attempted to import {fullname}")
            return None

    if without_native:
        if "_quantbt_native" in sys.modules:
            raise RuntimeError("RI preflight requires a fresh process without native")
        sys.meta_path.insert(0, RejectNativeImport())

    import pytest
    import quantbt

    bindings = {"core": installed_member(quantbt, core, "quantbt/__init__.py")}
    if not without_native:
        from _quantbt_native import _quantbt_native as elf

        bindings["elf"] = installed_member(elf, native, "_quantbt_native/" + Path(elf.__file__).name)
    if selectors == NAUTILUS_DEPTH_ROSTER:
        from importlib import import_module
        from importlib.metadata import version

        bindings["nautilus_trader"] = {"version": version("nautilus-trader")}
        for name in ("adapters.nautilus.backend", "adapters.nautilus.package_admission",
                     "core.event_chronology_contract", "core.execution_depth", "engines",
                     "reporting.depth_reconciliation"):
            module = import_module(f"quantbt.{name}")
            bindings[name] = installed_member(module, core, f"quantbt/{name.replace('.', '/')}.py")
    record(output.with_suffix(".origins.json"), bindings)
    # Only add the checkout after both production packages are bound.
    sys.path.insert(0, str(ROOT))

    class Roster:
        def pytest_collection_finish(self, session):
            self.node_ids = [item.nodeid for item in session.items]

    roster = Roster()
    result = pytest.main(["-q", "--noconftest", "-p", "no:cacheprovider", "--junitxml",
                          str(output.with_suffix(".xml")), *selectors], plugins=[roster])
    native_imported = any(name.partition(".")[0] == "_quantbt_native" for name in sys.modules)
    if without_native and (native_imported or native_import_attempts):
        raise RuntimeError("RI preflight attempted to load native")
    record(output.with_suffix(".result.json"), {
        "nodes": getattr(roster, "node_ids", []), "exit_code": int(result),
        "native_imported": native_imported,
    })
    return int(result)


def verify_shard(python, wheel, native, destination, shard, env):
    import xml.etree.ElementTree as ET

    log_path = destination.with_suffix(".log")
    with log_path.open("x") as log:
        try:
            result = subprocess.run(
                [python, "-I", "-B", __file__, "--worker", wheel, native, destination, "--shard", shard],
                cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=240, check=False,
            )
        except subprocess.TimeoutExpired:
            log.write(f"\n{destination.name} exceeded 240 seconds\n")
            print(f"{destination.name} exceeded 240 seconds", file=sys.stderr, flush=True)
            return None
    if result.returncode != 0:
        print(log_path.read_text(), file=sys.stderr, flush=True)
        return None
    origins = json.loads(destination.with_suffix(".origins.json").read_text())
    receipt = json.loads(destination.with_suffix(".result.json").read_text())
    nodes = receipt["nodes"]
    native_expected = shard != "ri-preflight"
    if receipt["native_imported"] is not native_expected or ("elf" in origins) is not native_expected:
        raise RuntimeError(f"{destination.name} used the wrong native import scope")
    suites = ET.parse(destination.with_suffix(".xml")).getroot().findall("testsuite")
    if not nodes or len(nodes) != sum(int(s.attrib["tests"]) for s in suites) or any(
            int(s.attrib[key]) for s in suites for key in ("failures", "errors", "skipped")):
        raise RuntimeError(f"{destination.name} lacks a complete passing JUnit roster")
    print(f"{destination.name}: {len(nodes)} installed tests passed", flush=True)
    return origins["elf"]["sha256"] if native_expected else None, nodes


def verify(core_dir: Path, native_dir: Path, rebuilt_dir: Path, output: Path) -> int:
    sys.path.insert(0, str(ROOT))
    from tools.verify_wheels import core_wheel_source_differences, find_artifact

    output.mkdir(parents=True, exist_ok=True)
    core = find_artifact(core_dir, "quantbt-engine", ".whl")
    sdist = find_artifact(core_dir, "quantbt-engine", ".tar.gz")
    rebuilt = find_artifact(rebuilt_dir, "quantbt-engine", ".whl")
    native = find_artifact(native_dir, "quantbt-native", ".whl")
    for wheel in (core, rebuilt):
        differences = core_wheel_source_differences(wheel)
        if any(differences.values()):
            raise RuntimeError(f"wheel does not match this checkout: {differences}")

    source = subprocess.check_output(["git", "rev-parse", "HEAD", "HEAD^{tree}"], cwd=ROOT, text=True).splitlines()
    artifacts = {str(path): digest(path) for path in (core, sdist, rebuilt, native)}
    record(output / "inputs.json", {"commit": source[0], "tree": source[1], "artifacts": artifacts})
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
               NUMBA_NUM_THREADS="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    env.pop("PYTHONPATH", None)
    successes = []
    for role, wheel in (("direct", core), ("rebuilt", rebuilt)):
        qualified = {}
        with TemporaryDirectory(prefix="hedge-consumer-") as scratch_path:
            scratch = Path(scratch_path)
            subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(scratch)], check=True)
            python = scratch / "bin/python"
            site = subprocess.check_output([python, "-I", "-c", "import sysconfig; print(sysconfig.get_path('purelib'))"],
                                           text=True).strip()
            (Path(site) / "locked-test-dependencies.pth").write_text(sysconfig.get_path("purelib") + "\n")
            subprocess.run(["uv", "--offline", "--no-cache", "pip", "install", "--no-deps", "--link-mode", "copy",
                            "--python", python, wheel, native], check=True, cwd=ROOT, env=env)
            for shard in ROSTER_SHARDS:
                evidence = verify_shard(python, wheel, native, output / f"{role}-{shard}", shard,
                                        {**env, "NUMBA_CACHE_DIR": str(scratch / "numba")})
                if evidence is not None:
                    qualified[shard] = evidence
        if qualified.keys() != ROSTER_SHARDS.keys():
            continue
        elf_hashes = {elf for elf, _ in qualified.values() if elf is not None}
        nodes = [node for _, group in qualified.values() for node in group]
        if len(elf_hashes) != 1 or len(nodes) != len(set(nodes)):
            raise RuntimeError(f"{role} shard identity or roster is inconsistent")
        successes.append(qualified)
    if len(successes) != 2 or successes[0] != successes[1]:
        return 1
    if artifacts != {str(path): digest(path) for path in (core, sdist, rebuilt, native)}:
        raise RuntimeError("artifact identity changed during certification")
    shards = {name: len(nodes) for name, (_, nodes) in successes[0].items()}
    elf = next(elf for elf, _ in successes[0].values() if elf is not None)
    record(output / "qualification.json", {"status": "PASS", "commit": source[0], "tree": source[1],
                                            "elf_sha256": elf, "cases": sum(shards.values()), "shards": shards})
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", nargs=3, type=Path)
    parser.add_argument("--shard", choices=ROSTER_SHARDS)
    parser.add_argument("--core-dir", type=Path)
    parser.add_argument("--native-dir", type=Path)
    parser.add_argument("--rebuilt-dir", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.worker:
        raise SystemExit(worker(*(path.resolve() for path in args.worker),
                                selectors=ROSTER_SHARDS.get(args.shard, ROSTER),
                                without_native=args.shard == "ri-preflight"))
    if not all((args.core_dir, args.native_dir, args.rebuilt_dir, args.output)):
        parser.error("--core-dir, --native-dir, --rebuilt-dir and --output are required")
    raise SystemExit(verify(*(path.resolve() for path in
                              (args.core_dir, args.native_dir, args.rebuilt_dir, args.output))))
