"""Current candidate regressions with explicit historical source-lock receipts."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

from source16 import verify

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-16/attempt-001"
GROUPS = {
    "financial": ["tests/contracts", "tests/accounting_q12104", "tests/carry_q12105",
        "tests/products_q12106", "tests/risk_q12107", "tests/orders_q12108",
        "tests/liquidity_q12109", "tests/algorithms_q12110", "tests/test_q12105_funding_clock.py"],
    "reporting": ["tests/apf_q12113", "tests/apf_q12114", "tests/metrics", "tests/diagnostics"],
    "legacy": ["tests/test_phase30a_native_event_lifecycle_contract.py", "tests/test_phase30b_native_event_lifecycle_kernel.py",
        "tests/test_phase30c_native_event_endpoint_lifecycle.py", "tests/test_phase30d_native_event_reactive_runner.py",
        "tests/test_phase30e_native_event_incremental_runner.py", "tests/test_phase11_portfolio_institutional_scenarios.py",
        "tests/test_portfolio_account_review_fixes.py", "tests/test_portfolio_legacy_review_fixes.py",
        "tests/test_portfolio_repair_native_parity.py"],
    "wfo": ["tests/q12115/test_wfo_contracts.py", "tests/test_phase74_public_wfo_native.py",
        "tests/mode5/test_public_calibration.py", "tests/mode5/test_public_lifecycle.py",
        "tests/mode5/test_continuous_event_runtime.py", "tests/meta_selection/test_c03_schedulers.py",
        "tests/meta_selection/test_c04_continuation.py", "tests/meta_selection/test_c04_checkpoint_safety.py",
        "tests/meta_selection/test_c04_financial_replay.py", "tests/meta_selection/test_qms05_public.py"],
    "mature": ["tests/meta_selection/test_e07_mature.py", "tests/meta_selection/test_e08_v3_mature.py",
        "tests/meta_selection/test_pre_e06_02_conformance.py", "tests/meta_selection/test_e06_intrabar_meta.py"],
    "visual": ["tests/q12116", "tests/test_version_pair_120.py", "tests/q12115/test_closeout_evidence.py", "tests/q12115/test_domain_views.py", "tests/q12115/test_domain_layout.py",
        "tests/q12115/test_public_plots.py", "tests/q12115/test_actual_route_rendering.py",
        "tests/q12115/test_review_producer_gaps.py", "tests/q12115/test_acceptance_composition.py",
        "tests/q12115/test_apf_work_reuse.py", "tests/q12115/test_step_access.py"],
}


SOURCE_LOCK_TESTS = frozenset({"test_t01_t08_every_existing_production_byte_is_unchanged",
        "test_current_source_is_exact_final_reviewed_blob",
        "test_met02_t08_t10_protected_sources_privacy_no_hot_consumer_or_oracle_import",
        "test_existing_endpoint_and_result_code_ast_is_unchanged_except_new_accessors",
        "test_financial_and_wfo_authorities_are_unchanged_from_q12113_exit",
        "test_raw_financial_sources_and_legacy_scientific_contracts_are_unchanged"})


def source_lock_node(case, path):
    if case.find("failure") is None and case.find("error") is None:
        return None
    if (path.parent.name == "reporting-regression-current" and
            case.attrib["name"] == "test_unavailable_panel_renders_reason_without_fake_artists"):
        return None  # Functional successor is executed in the visual group.
    if case.attrib["name"].split("[", 1)[0] not in SOURCE_LOCK_TESTS:
        raise ValueError("unknown failed test cannot become a historical disposition")
    return case.attrib["classname"].replace(".", "/") + ".py::" + case.attrib["name"]


def historical_locks():
    paths = [ROOT / ".maturin/q121-13/attempt-001/boundary-rights-regression-v3/junit.xml"]
    paths += [ROOT / ".maturin/q121-15/attempt-001" / name / "junit.xml" for name in
              ("metrics-regression-current", "diagnostics-regression-plain-v1",
               "historical-phase14-byte-lock", "reporting-regression-current")]
    rows = {}
    for path in paths:
        for case in ET.parse(path).getroot().iter("testcase"):
            node = source_lock_node(case, path)
            if node is not None:
                rows[node] = str(path.relative_to(ROOT))
    if len(rows) != 41:
        raise ValueError("historical source-lock inventory changed: " + str(len(rows)))
    current = LANE / "reporting.xml"
    if current.exists():
        allowed_metadata = {"pyproject.toml", "rust/Cargo.lock", "rust/native_event/Cargo.toml",
            "rust/native_event/pyproject.toml", "rust/crates/quantbt-domain/src/generated_product_contracts.rs",
            "src/quantbt/core/generated_product_contracts.py"}
        failures = [case for case in ET.parse(current).getroot().iter("testcase")
                    if case.find("failure") is not None or case.find("error") is not None]
        expected = {"test_t01_t08_every_existing_production_byte_is_unchanged[" + name + "]" for name in allowed_metadata}
        if {case.attrib["name"] for case in failures} != expected:
            raise ValueError("unknown current reporting failure cannot be reconciled as metadata")
        for case in failures:
            node = case.attrib["classname"].replace(".", "/") + ".py::" + case.attrib["name"]
            rows[node] = str(current.relative_to(ROOT))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", choices=GROUPS)
    args = parser.parse_args()
    source = verify()
    options = []
    output = LANE / ((args.group + "-final" if args.group == "reporting" else args.group) + ".xml")
    if output.exists():
        raise ValueError("never overwrite an existing regression receipt")
    if args.group == "reporting":
        rows = historical_locks()
        options += ["--deselect=" + node for node in rows]
        target = "historical-source-locks-v2.json" if len(rows) == 47 else "historical-source-locks.json"
        with (LANE / target).open("x") as stream:
            json.dump(dict(status="HISTORICAL_NOT_PASS", rows=rows, successor=source), stream, sort_keys=True, indent=2)
            stream.write("\n")
    return subprocess.call([sys.executable, "tools/q121_runtime/pytest_runner.py", "-q",
        *GROUPS[args.group], *options, "-p", "no:cacheprovider", "--tb=short",
        "--basetemp=" + str(LANE / "scratch/pytest" / args.group),
        "--junitxml=" + str(output)], cwd=ROOT)


if __name__ == "__main__":
    raise SystemExit(main())
