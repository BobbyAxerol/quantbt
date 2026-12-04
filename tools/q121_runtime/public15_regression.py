"""Explicit source-only Q12115 regressions, never a remote/artifact certificate."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-15/attempt-001"
GROUPS = {
    "native": ["tests/native_event", "tests/families_q12112", "tests/packages_q12111"],
    "wfo": ["tests/q12115/test_wfo_contracts.py", "tests/test_phase74_public_wfo_native.py",
            "tests/mode5/test_public_calibration.py", "tests/mode5/test_public_lifecycle.py",
            "tests/mode5/test_continuous_event_runtime.py",
            "tests/meta_selection/test_c03_schedulers.py", "tests/meta_selection/test_c04_continuation.py",
            "tests/meta_selection/test_c04_checkpoint_safety.py", "tests/meta_selection/test_c04_financial_replay.py",
            "tests/meta_selection/test_qms05_public.py"],
    "reporting": ["tests/q12115/test_domain_views.py", "tests/q12115/test_domain_layout.py",
            "tests/q12115/test_public_plots.py", "tests/q12115/test_apf_work_reuse.py",
            "tests/q12115/test_observed_counters.py", "tests/apf_q12113", "tests/apf_q12114",
            "tests/diagnostics", "tests/metrics"],
    "diagnostics": ["tests/diagnostics", "tests/q12115/test_source_scope.py"],
    "metrics": ["tests/metrics"],
}


def historical_locks():
    original = ROOT / ".maturin/q121-13/attempt-001/boundary-rights-regression-v3/junit.xml"
    permitted = {"test_t01_t08_every_existing_production_byte_is_unchanged",
                 "test_current_source_is_exact_final_reviewed_blob",
                 "test_met02_t08_t10_protected_sources_privacy_no_hot_consumer_or_oracle_import"}
    nodes = []
    for case in ET.parse(original).getroot().iter("testcase"):
        if case.find("failure") is None and case.find("error") is None:
            continue
        if case.attrib["name"].split("[", 1)[0] not in permitted:
            raise ValueError("unreviewed historical source-lock disposition")
        nodes.append(case.attrib["classname"].replace(".", "/") + ".py::" + case.attrib["name"])
    if len(nodes) != 31:
        raise ValueError("historical non-PASS inventory changed")
    current = LANE / "metrics-regression-current/junit.xml"
    if current.exists():
        approved = {"src/quantbt/" + name for name in (
            "backtester.py", "core/results.py", "core/types.py", "portfolio.py",
            "viz/__init__.py", "viz/plots.py", "wfo_execution.py")}
        failed = [case for case in ET.parse(current).getroot().iter("testcase")
                  if case.find("failure") is not None or case.find("error") is not None]
        expected = {"test_t01_t08_every_existing_production_byte_is_unchanged[" + name + "]"
                    for name in approved}
        if {case.attrib["name"] for case in failed} != expected:
            raise ValueError("unreviewed current metrics failures; refuse historical disposition")
        from public15_source import verify
        scope = verify()
        if not approved <= scope["members"].keys():
            raise ValueError("byte-lock successor is not covered by current source scope")
        nodes.extend(case.attrib["classname"].replace(".", "/") + ".py::" + case.attrib["name"]
                     for case in failed)
    return nodes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--group", choices=GROUPS, required=True)
    parser.add_argument("--receipt-name", required=True)
    parser.add_argument("--current-scope", action="store_true",
                        help="Reconcile only the exact historical Q12114 byte lock; retain its failing receipt")
    args = parser.parse_args()
    if not args.receipt_name.replace("-", "").isalnum():
        raise ValueError("explicit immutable receipt name required")
    options = []
    if args.group in {"reporting", "metrics"}:
        options.extend("--deselect=" + node for node in historical_locks())
    if args.group == "diagnostics":
        original = LANE / "diagnostics-regression-plain-v1/junit.xml"
        cases = list(ET.parse(original).getroot().iter("testcase"))
        name = "test_existing_endpoint_and_result_code_ast_is_unchanged_except_new_accessors"
        if len(cases) != 1 or cases[0].attrib.get("name") != name or cases[0].find("failure") is None:
            raise ValueError("historical diagnostics AST failure must be retained")
        from public15_source import verify
        verify()
        options.extend(("--deselect=tests/diagnostics/test_completed_research_reporting.py::" + name,
                        "--assert=plain", "--tb=short"))
    if args.current_scope:
        if args.group != "reporting":
            parser.error("current source reconciliation is only a reporting-group option")
        old = LANE / "historical-phase14-byte-lock"
        receipt = json.loads((old / "receipt.json").read_text())
        cases = list(ET.parse(old / "junit.xml").getroot().iter("testcase"))
        if (receipt["status"] != "FAIL_RETAINED" or not receipt["source_unchanged"] or
            len(cases) != 1 or cases[0].find("failure") is None or
            cases[0].attrib["name"] != "test_financial_and_wfo_authorities_are_unchanged_from_q12113_exit"):
            raise ValueError("historical byte-lock failure must be retained explicitly")
        from public15_source import verify
        verify()
        options.append("--deselect=tests/apf_q12114/test_source_contract.py::test_financial_and_wfo_authorities_are_unchanged_from_q12113_exit")
        options.append("tests/q12115/test_source_scope.py")
        prior = LANE / "reporting-regression-current/junit.xml"
        if prior.exists():
            cases = list(ET.parse(prior).getroot().iter("testcase"))
            if not any(c.attrib.get("name") == "test_raw_financial_sources_and_legacy_scientific_contracts_are_unchanged"
                       and c.find("failure") is not None for c in cases):
                raise ValueError("Q12113 historical byte-lock disposition needs its retained failure")
            options.append("--deselect=tests/apf_q12113/test_current_source.py::test_raw_financial_sources_and_legacy_scientific_contracts_are_unchanged")
    return subprocess.call([sys.executable, "tools/q121_runtime/pytest_runner.py", "-q",
        *GROUPS[args.group], *options,
        "--junitxml=" + str(LANE / args.receipt_name / "junit.xml")], cwd=ROOT)


if __name__ == "__main__":
    raise SystemExit(main())
