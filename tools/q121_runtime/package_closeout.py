"""Render Q121-11 local evidence indexes from immutable actual receipts."""
from __future__ import annotations
import hashlib
import json
import re
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[2]
LANE=ROOT/".maturin/q121-11/attempt-001"
DOC=ROOT/"docs/upgrades/q121-11"
EVIDENCE=LANE/"domain-evidence-v5"


def read(path):return json.loads(path.read_text())
def save(path,value):
    with path.open("x") as stream:
        json.dump(value,stream,sort_keys=True,indent=2,allow_nan=False);stream.write("\n")
def junit(name):
    root=ET.parse(LANE/name/"junit.xml").getroot()
    cases=list(root.iter("testcase"))
    failed=sum(c.find("failure") is not None or c.find("error") is not None for c in cases)
    skipped=sum(c.find("skipped") is not None for c in cases)
    if failed or skipped:raise ValueError("failed/skipped tests are not a final gate")
    return {"cases":len(cases),"failed":failed,"skipped":skipped}


def main():
    names=("rust-domain-certified","native-build-certified","candidate-extract-certified",
        "public-certified","regression-certified","architecture-certified","public-evidence-certified","package-cost-certified",
        "legacy-baseline-check")
    receipts={name:read(LANE/name/"receipt.json") for name in names}
    if any(v["status"]!="PASS" or not v["source_unchanged"] for v in receipts.values()):raise ValueError("missing passing final receipt")
    cleanup=read(LANE/"cleanup.json")
    if cleanup["status"]!="PASS" or cleanup["protected_mismatches"]:
        raise ValueError("cleanup has not passed exact protected-custody checks")
    candidate=read(LANE/"native-candidate-v5.json")
    evidence=read(EVIDENCE/"manifest.json")
    cost=read(LANE/"package-cost-v5.json")
    extension=next(digest for name,digest in candidate["files"].items() if name.endswith(".so"))
    if evidence["native_sha256"]!=extension or cost["native_sha256"]!=extension:
        raise ValueError("public traces/cost did not load the certified extension")
    if hashlib.sha256((ROOT/candidate["wheel"]).read_bytes()).hexdigest()!=candidate["wheel_sha256"]:
        raise ValueError("certified native wheel changed")
    for name,digest in evidence["files"].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest:raise ValueError("public evidence hash mismatch")
    packets={Path(name).stem:read(ROOT/name) for name in evidence["files"]}
    tests={"package":junit("public-certified"),"affected_regression":junit("regression-certified")}
    baseline=read(LANE/"legacy-baseline-comparison.json")
    rust_match=re.search(r"test result: ok\. (\d+) passed; 0 failed",(LANE/"rust-domain-certified/command.log").read_text())
    if rust_match is None:raise ValueError("missing Rust final test total")
    shared={"schema":"quantbt.q12111.local_contract_certificate.v1",
        "status":"PASS_WITHIN_GENERIC_MODELED_LOCAL_SCOPE","tests":tests,
        "rust_tests":int(rust_match.group(1)),"candidate":candidate,"cleanup":cleanup,
        "receipt_paths":{name:str((LANE/name/"receipt.json").relative_to(ROOT)) for name in receipts},
        "evidence_manifest":str((EVIDENCE/"manifest.json").relative_to(ROOT)),
        "observed_native_rfq":"NOT_CERTIFIED_NO_QUALIFIED_PACK",
        "empirical_calibration":"NOT_CERTIFIED","installed_remote_release":"NOT_RUN_NOT_AUTHORIZED",
        "broader_optional_regression":"TWO_REPRODUCED_BASELINE_FAILURES_NOT_PASS",
        "legacy_baseline_comparison":baseline,
        "private_data":False,"new_downloads":False,"new_environments":0}
    save(DOC/"local_qualification.json",shared)
    save(DOC/"package_policy_matrix.json",{"schema":"quantbt.q12111.policy_matrix.v1","policies":[
        {"policy":p,"status":"PASS_WITHIN_SCOPE","authority":"CarrySessionV1/FinancialAccountV1"}
        for p in ("sequential","concurrent_best_effort","hedge_after_primary","sim_account_atomic","modeled_native_spread","modeled_rfq")],"gates":shared["receipt_paths"]})
    save(DOC/"rfq_spread_capability_report.json",{"schema":"quantbt.q12111.quote_scope.v1",
        "status":"PASS_GENERIC_MODELED","actual":packets["firm_rfq_partial"]["summary"]["packages"],
        "venue_native_or_observed":"NOT_CERTIFIED","public_print_liquidity":"NOT_ACCEPTED_AS_FIRM_QUOTE"})
    save(DOC/"joint_risk_integration_report.json",{"schema":"quantbt.q12111.joint_risk.v1",
        "positive":packets["joint_risk_accepted"]["summary"],"negative":packets["joint_risk_rejected"]["summary"],
        "actual_recovery":packets["declared_risk_recovery"]["summary"],
        "financed_account":packets["financed5leg"]["summary"],"scope":"DECLARED_BOUNDED_POLICIES_NOT_UNIVERSAL_VENUE_LIQUIDATION"})
    for directory,selected in {
        "hedge_residual_traces":("hedge_partial_cancel_pending","hedge_partial_cancel_effective","hedge_100day_sparse"),
        "recovery_unwind_fixtures":("financed5leg","redemption4leg","declared_risk_recovery"),
        "package_first_divergence_traces":tuple(packets),
    }.items():
        target=DOC/directory;target.mkdir(exist_ok=False)
        save(target/"index.json",{"schema":"quantbt.q12111.trace_index.v1","packets":[
            {"fixture":name,"path":str((EVIDENCE/(name+".json")).relative_to(ROOT)),
             "sha256":evidence["files"][str((EVIDENCE/(name+".json")).relative_to(ROOT))]}
             for name in selected],"first_divergence":"NONE_ON_TESTED_PACKETS_NOT_ALL_POSSIBLE_INPUTS"})
    save(DOC/"hedge_leg_atomic_acceptance.json",{"schema":"quantbt.q12111.hda_leg_atm.v1",
        "public_packet_count":evidence["actual_account_invocations"],"tests":tests,
        "unit_fault_receipt":shared["receipt_paths"]["rust-domain-certified"],
        "physical_and_received_clocks_separate":True,"precommit_fault_stages":list(range(1,8)),
        "fault_lanes":["shared_book","modeled_firm_quote"],"postcommit_stage":8,
        "source_revisions":"CANONICAL_AS_OBSERVED_DELTAS_NO_AUTOMATIC_HISTORICAL_DEPENDENCY_REWRITE"})
    print(json.dumps({"status":shared["status"],"tests":tests,"public_packets":len(packets)}))


if __name__=="__main__":main()
