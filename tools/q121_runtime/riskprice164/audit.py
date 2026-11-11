"""Cold source/artifact/test reconciliation, without loading native or accounts."""
import argparse
import json
import re
import xml.etree.ElementTree as ET

from . import CONTEXT, LANE, ROOT, q
from .candidate import verify
from ..pilot164 import control as historical


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--failed-qualification", action="store_true")
    parser.add_argument("--name", default="cold-qualification-01")
    parser.add_argument("--engine-name", choices=("rust-engine-01", "rust-engine-02"),
        default="rust-engine-01")
    args = parser.parse_args()
    if args.name not in {"cold-qualification-01", "cold-qualification-02"}:
        raise ValueError("named immutable cold readback required")
    required = ("rust-engine-02", "rust-dependents-01", "owner-contracts-03",
        "native-build-01", "stage-candidate-01", "native-identity-01",
        "native-risk-price-01", "native-domain-regression-01", "architecture-01")
    if CONTEXT.key == "carry-price-fee-v1":
        if args.failed_qualification:
            raise ValueError("successor acceptance cannot use historical failure exemption")
        required = (args.engine_name, "rust-dependents-01", "owner-contracts-01", "storage-01",
            "native-build-01", "stage-candidate-01", "native-identity-01",
            "native-risk-price-01", "native-carry-regression-01",
            "native-domain-regression-01", "architecture-01")
    rows = {}
    for folder in sorted((LANE/"commands").iterdir()):
        if folder.name == args.name:
            continue
        entry = json.loads((folder/"entry.json").read_text())
        receipt = json.loads((folder/"receipt.json").read_text())
        if (entry["command"] != receipt["command"]
                or q.digest(folder/"command.log") != receipt["log_sha256"]
                or q.digest(folder/"source-pins.json") != receipt["source_pins_sha256"]
                or q.digest(folder/"rust-pins.json") != receipt["rust_pins_sha256"]):
            raise ValueError("command/log/source receipt custody mismatch: "+folder.name)
        expected_failure = args.failed_qualification and folder.name == "native-domain-regression-01"
        if folder.name in required and not expected_failure and (receipt["status"] != "PASS" or not receipt["source_unchanged"]):
            raise ValueError("required command not qualified: "+folder.name)
        if expected_failure and (receipt["status"] != "FAIL_RETAINED" or not receipt["source_unchanged"]):
            raise ValueError("registered failed regression disposition differs")
        row = dict(status=receipt["status"], seconds=receipt["wall_seconds"], log_sha256=receipt["log_sha256"])
        if folder.name in (args.engine_name if CONTEXT.key == "carry-price-fee-v1" else "rust-engine-02", "rust-dependents-01", "native-build-01"):
            if json.loads((folder/"rust-pins.json").read_text()) != q.pins(rust_only=True):
                raise ValueError("executed/built Rust source is stale")
        if receipt["command"][0] == "cargo":
            log = (folder/"command.log").read_text()
            row["passed_test_executions"] = sum(map(int, re.findall(r"test result: (?:ok|FAILED)\. (\d+) passed;", log)))
            row["failed_test_executions"] = sum(map(int, re.findall(r"test result: (?:ok|FAILED)\. \d+ passed; (\d+) failed;", log)))
        junit = folder/"junit.xml"
        if junit.exists():
            cases = list(ET.parse(junit).getroot().iter("testcase"))
            failures = [case.attrib for case in cases if any(case.find(t) is not None for t in ("failure", "error", "skipped"))]
            if folder.name in required and failures and not expected_failure:
                raise ValueError("required pytest suite has failed/skipped witnesses")
            if expected_failure and (len(failures) != 1 or any(case.find(t) is not None for case in cases for t in ("error", "skipped"))):
                raise ValueError("failed regression must retain exactly one failure, no errors/skips")
            row["pytest_cases"] = len(cases)
            row["nonpass_cases"] = failures
        rows[folder.name] = row
    if not set(required) <= rows.keys():
        raise ValueError("required qualification commands missing")
    candidate = verify(require_output_seal=not args.failed_qualification)
    if CONTEXT.key == "carry-price-fee-v1":
        source = json.loads((ROOT/"docs/upgrades/q121-16-4/u04_carry_price_fee_source_result.json").read_text())
        historical.verify(source["source_pins"])
        historical.verify(source["unchanged_authority_pins"])
    build = json.loads((ROOT/candidate["build_receipt"]).read_text())
    historical.verify(json.loads((historical.LANE/"historical-pins.json").read_text()))
    prior = historical.read_entry(historical.LANE/"entry-revision-05.json")
    historical.verify(prior["financial_packet_pins"])
    delta = {n for n,h in prior["source_pins"].items() if historical.digest(ROOT/n)!=h}
    allowed = {"rust/crates/quantbt-engine/src/account/carry/orders/admission.rs",
        "rust/crates/quantbt-engine/src/account/carry/orders/risk.rs",
        "rust/crates/quantbt-engine/src/orders/execution_v1/effective_rules.rs",
        "tools/q121_runtime/dust164_candidate.py"}
    if delta != allowed:
        raise ValueError("unexpected existing source delta from original pilot: "+str(sorted(delta)))
    if len(list((historical.LANE/"native-session-intents").glob("*.json"))) != 1:
        raise ValueError("original native pilot intent count changed")
    result = dict(status="PASS_CUSTODY_OF_FAILED_QUALIFICATION" if args.failed_qualification else "PASS_LOCAL_SOURCE_ARTIFACT_AND_TEST_COLD_RECONCILIATION",
        native_qualification="FAIL_RETAINED" if args.failed_qualification else "PASS_LOCAL_SCOPE",
        build_output_wheel_sealed=bool(build.get("output_wheels")),
        scope="NOT_MARKET_PILOT_FULL_PHASE_OR_RELEASE", commands=rows,
        candidate=candidate, current_rust_pin_count=len(q.pins(rust_only=True)),
        approved_existing_source_delta=sorted(delta), new_market_pilot_intents=0,
        prior_native_case="FAIL_RETAINED", held_original_pilots=4, other_unadmitted=29,
        financial_packet_pins_preserved=len(prior["financial_packet_pins"]))
    q.save(LANE/("cold-result.json" if args.name.endswith("01") else "cold-result-02.json"), result)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
