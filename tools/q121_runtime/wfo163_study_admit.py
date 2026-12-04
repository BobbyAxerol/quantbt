"""Seal conditional study admission from completed receipts, never waive gates."""
import hashlib
import json
import os
from pathlib import Path

from tools.q121_runtime import qualify
from tools.q121_runtime.wfo163_queue_probe import save
from tools.q121_runtime.wfo163_pilot import LANE, ROOT


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_control_sources(root, production, amendment):
    source = "src/quantbt/walkforward.py"
    if (amendment["status"] != "OWNER_APPROVED_NARROW_PREFLIGHT_EXTENSION"
            or amendment["source"] != source or not production
            or production.get(source) != amendment["before_sha256"]):
        raise ValueError("control source successor lacks the approved exact predecessor")
    changed = {name for name, value in production.items() if sha(root/name) != value}
    if changed != {source} or sha(root/source) != amendment["after_sha256"]:
        raise ValueError("financial controls allow only the exact approved Mode5 preflight successor")
    return dict(unchanged_members=len(production)-1, approved_successor=source,
        before_sha256=amendment["before_sha256"], after_sha256=amendment["after_sha256"])


def main():
    inputs = {}

    def remember(path):
        inputs[str(path.relative_to(ROOT))] = sha(path)
        return json.loads(path.read_text())

    proofs = []
    for name in ("study-qualification-final-03", "study-architecture-final-02"):
        path = LANE/name/"receipt.json"
        receipt = remember(path)
        if receipt["status"] != "PASS" or not receipt["source_unchanged"]:
            raise ValueError("final source/qualification gate is not passing")
        pins_path = path.parent/"source-pins.json"
        proofs.append(remember(pins_path))
        if sha(pins_path) != receipt["source_pins_sha256"]:
            raise ValueError("final qualification source-pin bytes differ")
        if sha(path.parent/"command.log") != receipt["log_sha256"]:
            raise ValueError("final qualification log bytes differ")
        inputs[str((path.parent/"command.log").relative_to(ROOT))] = receipt["log_sha256"]
    qualify.LANE = LANE
    if any(proof != qualify.pins() for proof in proofs):
        raise ValueError("final study source is not the qualified source")
    owner_path = ROOT/"docs/upgrades/q121-16-3/study_resource_amendment.json"
    owner = remember(owner_path)
    for name in ("study-admission-forward-01", "study-admission-output-codec-01"):
        receipt_path = LANE/name/"receipt.json"
        receipt = remember(receipt_path)
        if (receipt["status"] != "PASS" or not receipt["source_unchanged"]
                or sha(receipt_path.parent/"command.log") != receipt["log_sha256"]):
            raise ValueError("measured admission receipt/log custody failed")
        inputs[str((receipt_path.parent/"command.log").relative_to(ROOT))] = receipt["log_sha256"]
    output = remember(LANE/"study-admission-output-xz-v1/result.json")
    measured = remember(LANE/"study-admission-forward-v1/result.json")
    if (not output["fits_approved_cap"] or output["planned_total_retained_bytes"] > owner["retained_bytes"]
            or measured["optimizer_proposals"] != 0 or output["optimizer_proposals"] != 0):
        raise ValueError("measured output/time admission failed")
    native = remember(LANE/"native-candidate-v5.json")
    if sha(ROOT/native["wheel"]) != native["wheel_sha256"]:
        raise ValueError("candidate005 artifact changed")
    inputs[native["wheel"]] = native["wheel_sha256"]
    previous = remember(LANE/"risk-observations-public-regression-02/source-pins.json")
    production = {name:value for name,value in previous.items()
                  if name.startswith(("src/", "rust/", "examples/"))}
    successor = remember(ROOT/"docs/upgrades/q121-16-3/price_logging_successor.json")
    parent = ROOT/"docs/upgrades/q121-16-3/mode5_price_policy_amendment.json"
    remember(parent)
    if sha(parent) != successor["parent_amendment_sha256"]:
        raise ValueError("original owner-approved policy amendment differs")
    source_reuse = verify_control_sources(ROOT, production, successor)
    for name in ("public-study-queue-v1/terminal-receipt.json",
                 "public-study-ta-mode4-01/receipt.json", "public-study-ta-mode4-v1/failure.json"):
        remember(LANE/name)
    for filename in ("public_study_protocol.md", "P_TA_RECIPE.md", "P_CARRY_RECIPE.md",
                     "test_execution_plan.json"):
        path = ROOT/"docs/upgrades/q121-16-3"/filename
        inputs[str(path.relative_to(ROOT))] = sha(path)
    fs = os.statvfs(ROOT)
    if fs.f_bavail*fs.f_frsize < 9*1024**3 or fs.f_favail < 10000:
        raise ValueError("study reserve/scratch admission failed")
    result = dict(schema="quantbt.q121163.final_study_admission.v1",
        status="ADMITTED_LOCAL_Q121163_ONLY", input_sha256=inputs,
        source_pins=str((LANE/"study-qualification-final-03/source-pins.json").relative_to(ROOT)),
        owner_amendment_sha256=sha(owner_path), native_wheel_sha256=native["wheel_sha256"],
        forecast_seconds=measured["runtime"]["serial_planning_seconds"],
        forecast_retained_bytes=output["planned_total_retained_bytes"],
        historical_control_source_reuse=source_reuse,
        physical_work="28x128 attempts/recipe plus registered labels/replays and256 Mode5 attempts/recipe",
        exact_full_wfo_recovery="NOT_CERTIFIED", economics="NOT_EVALUATED_UNTIL_STUDIES_COMPLETE",
        later_phases_ci_publication="NOT_AUTHORIZED")
    save(LANE/"final-study-admission-v2.json", result)
    print(json.dumps({k:v for k,v in result.items() if k != "input_sha256"}, sort_keys=True))


if __name__ == "__main__":
    main()
