"""Reconcile immutable Q121-06 execution evidence, without financial simulation."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-06/attempt-001"
DOCS = ROOT / "docs/upgrades/q121-06"


def read(path):
    return json.loads(path.read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if read(path) == value:
            return
        raise ValueError(f"refuse to overwrite different evidence: {path}")
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def retained_source_matches(path, expected):
    if digest(ROOT/path) == expected:
        return True
    # The report renderer failed after qualification due to an output-name
    # collision. Keep its original pinned bytes; never waive runtime/test pins.
    amendment = read(DOCS/"report_renderer_amendment.json")
    return (path == "tools/q121_runtime/product_report.py"
        and expected == amendment["before_sha256"]
        and digest(ROOT/path) == amendment["after_sha256"]
        and digest(ROOT/amendment["archived_source"]) == expected)


def junit(name):
    cases = ET.parse(LANE/f"{name}.xml").findall(".//testcase")
    assert cases and not any(c.find(tag) is not None for c in cases for tag in ("skipped", "failure", "error"))
    return {"passed": len(cases), "failed": 0, "skipped": 0}


def main():
    commands = {}
    names = {"nativebuild-003": "nativebuild-003", "native-qualified": "native-final",
        "product-rust-qualified-final": "rust-final", "regression-qualified": "regression-final",
        **{n: n for n in ("product-cost", "product-traces", "architecture", "api-inventory")}}
    for name, actual in names.items():
        directory = LANE/actual
        receipt = read(directory/"receipt.json")
        assert receipt["status"] == "PASS" and receipt["source_unchanged"]
        assert digest(directory/"command.log") == receipt["log_sha256"]
        assert digest(directory/"source-pins.json") == receipt["source_pins_sha256"]
        for path, sha in read(directory/"source-pins.json").items():
            assert retained_source_matches(path, sha), path
        commands[name] = receipt
        save(DOCS/"evidence"/f"{name}.json", receipt)
    cleanup = read(LANE/"cleanup.json")
    assert cleanup["status"] == "PASS"
    for path, sha in read(LANE/"cleanup-protected-pins.json").items():
        assert retained_source_matches(path, sha), path
    candidate = read(LANE/"native-candidate-v3.json")
    assert digest(ROOT/candidate["wheel"]) == candidate["wheel_sha256"]
    save(DOCS/"evidence/native-candidate.json", candidate)
    save(DOCS/"evidence/cleanup.json", cleanup)
    rust = (LANE/"rust-final/command.log").read_text()
    rust_count = sum(map(int, re.findall(r"test result: ok\. (\d+) passed", rust)))
    benchmark = read(LANE/"product-cost.json")
    save(DOCS/"evidence/product-cost-values.json", benchmark)
    trace = read(LANE/"product-traces.json")
    save(DOCS/"settlement_delta_traces/linear-pending.json", trace)
    packs = []
    for path in sorted((ROOT/"tests/products_q12106/fixtures").glob("*.json")):
        data = read(path)
        packs.append({"pack_id": data["pack_id"], "path": str(path.relative_to(ROOT)),
            "sha256": digest(path), "cases": len(data["cases"])})
    save(DOCS/"settlement_fixture_catalog.json", {"schema": "quantbt.q12106.fixture_catalog.v1",
        "classification": "PUBLIC_SYNTHETIC", "packs": packs,
        "oracle": "tests/products_q12106/reference_oracle.py", "oracle_sha256": digest(ROOT/"tests/products_q12106/reference_oracle.py"),
        "scope": "Independent hand calculations plus separately executed native/public assertions; not every analytical fixture state is a native representation"})
    failures = {p.parent.name: read(p) for p in sorted(LANE.glob("*/receipt.json")) if read(p)["status"] != "PASS"}
    retained = sum(p.stat().st_size for p in LANE.rglob("*") if p.is_file())
    assert retained <= read(DOCS/"test_execution_plan.json")["limits"]["retained_bytes"]
    report = {"schema": "quantbt.phase_report.v1_3", "phase_id": "Q121-06",
        "captured_at": datetime.now(ZoneInfo("Asia/Saigon")).isoformat(),
        "status": "SOURCE_READY_LOCAL_PRODUCT_FINANCIAL_SLICE_QUALIFIED",
        "source": {"baseline": "fcc6f05", "candidate_sha": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            "core_version": "1.2.0", "native_version": "0.4.3", "approved_future_pair": ["1.2.1", "0.4.4"], "artifact": candidate,
            "rust_test_manifest": commands["product-rust-qualified-final"]["source_pins_sha256"], "rust_build_manifest": commands["nativebuild-003"]["source_pins_sha256"]},
        "tests": {"native_python": junit("native-final"), "affected_python": junit("regression-final"), "pure_rust_passed": rust_count,
            "affected_deselected": ["Historical QMS source-certificate test: FAIL_RETAINED at entry",
                "test_nautilus_option_two_leg_spread_and_settlement: FAIL_RETAINED on installed baseline",
                "test_nautilus_option_underlying_delta_hedge_is_labelled_future_work: FAIL_RETAINED on installed baseline"]},
        "commands": commands, "failed_receipts_retained": failures,
        "work_packages": [{"id": f"Q121-06-W{i:02d}", "status": "IMPLEMENTED_QUALIFIED_SUPPLIED_FINANCIAL_SLICE"} for i in range(1, 7)],
        "validity": {"financial": "DECLARED_PRODUCT_PROFILE_ONLY", "causality": "LOCAL_CLOCK_FUTURE_MUTATION_AND_KNOWN_AT", "data": "PUBLIC_SYNTHETIC_ONLY", "public_route": "EXPLICIT_EXISTING_FINANCIAL_REPLAY", "observed_venue": "NOT_EVALUATED"},
        "remaining_gates": ["07/08/11/12/15 actual margin/matching/package/family/WFO integration", "16 historical source certificate, legacy Nautilus validation tests, exact lock/installed/remote/public release", "Q12103 deferred generic/static performance NOT_MET unchanged"],
        "preexisting_external_gaps": {"proof": "legacy-nautilus-baseline-control/receipt.json",
            "tests": 2, "status": "FAIL_RETAINED_NOT_A_PASS", "scope": "Old optional quote-surrogate validation adapter/tests, unchanged at phase entry; not product replay or real Nautilus-engine parity"},
        "open_in_scope_defects": [], "performance": benchmark, "cleanup": cleanup,
        "resources": {"retained_bytes": retained, "new_environments": 0, "private_alpha_runs": 0, "optimizer_runs": 0},
        "claims_not_allowed": ["All option styles or venue-exact lifecycle", "Automatic hedge flattening/roll", "Rust-owned Black76 pricing or strategy logic", "All public evaluators/whole-WFO promoted", "Installed/public release or WFO speedup"],
        "report_renderer_amendment": read(DOCS/"report_renderer_amendment.json"),
        "publication": "NOT_AUTHORIZED_NOT_RUN", "next_decision": "OWNER_REVIEW_AND_SEPARATE_Q121_07_APPROVAL"}
    save(DOCS/"phase-report.json", report)
    print(json.dumps({"status": report["status"], "tests": report["tests"], "retained_bytes": retained}, sort_keys=True))


if __name__ == "__main__":
    main()
