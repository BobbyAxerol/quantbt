"""Admit only the owner-approved fresh Carry successor; never infer recovery."""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path

from . import qualify
from .wfo163_study_queue import previous_failure, save


ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT/".maturin/q121-16-3/attempt-001"


OPERATIONAL_DELTA = {
    "tools/q121_runtime/qualify.py", "tools/q121_runtime/wfo163_resources.py",
    "tools/q121_runtime/wfo163_study.py", "tools/q121_runtime/wfo163_oos_admit.py",
    "tools/q121_runtime/wfo163_carry_queue.py", "tests/tools/test_wfo163_carry_successor.py",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prior_carry_run(root):
    lane = root/".maturin/q121-16-3/attempt-001"
    prior = json.loads((lane/"public-study-queue-v2/terminal-receipt.json").read_text())
    first = json.loads((lane/"public-study-queue-v1/terminal-receipt.json").read_text())
    failure = json.loads((lane/"public-study-carry-mode4-v2/failure.json").read_text())
    completed = prior.get("completed", [])
    if (prior.get("status") != "STOPPED_FAILURE_RETAINED_NO_AUTOMATIC_RETRY"
            or prior.get("cleanup_exit_code") != 0 or first.get("cleanup_exit_code") != 0
            or [(r.get("study"), r.get("status"), r.get("child_exit_code")) for r in completed] != [
                ("ta-mode4", "PASS", 0), ("ta-mode5", "PASS", 0), ("carry-mode4", "FAIL_RETAINED", 1)]
            or failure.get("error_type") != "FinancialWfoMeasurementError"
            or failure.get("message") != "FINANCIAL_WFO_MEASUREMENT_ZERO_VARIANCE: ZERO_DAILY_RETURN_VARIANCE"
            or failure.get("archive", {}).get("row_count") != 9):
        raise ValueError("not the exact reviewed terminal Carry OOS failure")
    for key in ("elapsed_seconds", "prior_elapsed_seconds"):
        value = prior.get(key)
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError("missing/invalid prior queue work")
    carry = completed[-1].get("wall_seconds")
    if (type(carry) not in (int, float) or not math.isfinite(carry) or carry <= 0
            or prior["elapsed_seconds"] < carry or first.get("elapsed_seconds") != prior["prior_elapsed_seconds"]):
        raise ValueError("prior study/queue time accounting differs")
    cleanup = json.loads((lane/"cleanup-public-studies-02.json").read_text())
    if (cleanup.get("status") != "PASS" or cleanup.get("protected_mismatches")
            or cleanup.get("busy_owners") or cleanup.get("host_pid1") != "systemd"):
        raise ValueError("previous financial owners lack passing terminal host cleanup")
    return dict(prior_elapsed_seconds=prior["elapsed_seconds"]+prior["prior_elapsed_seconds"],
        prior_study_wall_seconds={"carry-mode4": carry, "carry-mode5": 0.},
        reused_studies=completed[:2], recovery="FRESH_CARRY_NOT_CHECKPOINT_RESTORE")


def checked_receipt(path, remember):
    value = remember(path)
    if value["status"] != "PASS" or not value["source_unchanged"]:
        raise ValueError("qualification is not passing/unchanged")
    pins = remember(path.parent/"source-pins.json")
    log = path.parent/"command.log"
    if sha(path.parent/"source-pins.json") != value["source_pins_sha256"] or sha(log) != value["log_sha256"]:
        raise ValueError("qualification pins/log custody differs")
    remember(log, decode=False)
    return pins


def admit():
    inputs = {}

    def remember(path, *, decode=True):
        if path.is_symlink() or path.resolve() != path or not path.is_file() or not path.is_relative_to(ROOT):
            raise ValueError("unsafe admission input")
        inputs[str(path.relative_to(ROOT))] = sha(path)
        return json.loads(path.read_text()) if decode else None

    qualify.LANE = LANE
    current = qualify.pins()
    regression = checked_receipt(LANE/"undefined-oos-final-regression-01/receipt.json", remember)
    changed = {name for name in current.keys()|regression.keys() if current.get(name) != regression.get(name)}
    if changed != OPERATIONAL_DELTA:
        raise ValueError("unreviewed production/test delta after full financial regression: "+str(sorted(changed)))
    for name in ("undefined-oos-successor-regression-01", "undefined-oos-successor-gates-01"):
        if checked_receipt(LANE/name/"receipt.json", remember) != current:
            raise ValueError("successor qualification is not exact current source")
    prior_carry_run(ROOT)
    first = previous_failure()
    prior = prior_carry_run(ROOT)
    if first["elapsed_seconds"] >= prior["prior_elapsed_seconds"]:
        raise ValueError("prior queue work reconciliation failed")
    for name in ("public-study-queue-v1/terminal-receipt.json", "public-study-queue-v2/terminal-receipt.json",
            "public-study-carry-mode4-v2/failure.json", "cleanup-public-studies-02.json",
            "cleanup-undefined-oos-01.json", "undefined-oos-real-v1/result.json"):
        remember(LANE/name)
    for label in ("public-study-ta-mode4-02", "public-study-ta-mode5-02", "undefined-oos-real-controls-01"):
        checked_receipt(LANE/label/"receipt.json", remember)
    for label, manifest_name in (("public-study-ta-mode4-v2", "archive.json"),
            ("public-study-ta-mode5-v2", "archive.json"), ("public-study-carry-mode4-v2", "failure.json")):
        archive = remember(LANE/label/manifest_name)
        if manifest_name == "failure.json":
            archive = archive["archive"]
        for member in archive["chunks"].values():
            path = LANE/label/"evidence"/member["file"]
            remember(path, decode=False)
            if inputs[str(path.relative_to(ROOT))] != member["compressed_sha256"]:
                raise ValueError("retained completed/failed study evidence changed")
    for ordinal in range(9):
        remember(LANE/f"public-study-carry-mode4-v2/origin-{ordinal:02d}.json")
    owner_path = ROOT/"docs/upgrades/q121-16-3/study_resource_amendment.json"
    owner = remember(owner_path)
    for filename in ("undefined_oos_amendment.md", "public_study_protocol.md", "P_TA_RECIPE.md",
            "P_CARRY_RECIPE.md", "test_execution_plan.json"):
        remember(ROOT/"docs/upgrades/q121-16-3"/filename, decode=False)
    native = remember(LANE/"native-candidate-v5.json")
    build = remember(ROOT/native["source_matched_reuse"]["build_receipt"])
    rust = remember((ROOT/native["source_matched_reuse"]["build_receipt"]).parent/"source-pins.json")
    rust_path = (ROOT/native["source_matched_reuse"]["build_receipt"]).parent/"source-pins.json"
    if (build["status"] != "PASS" or not build["source_unchanged"] or rust != qualify.pins(rust_only=True)
            or sha(rust_path) != build["source_pins_sha256"]
            or sha(rust_path) != native["source_matched_reuse"]["rust_source_pins_sha256"]):
        raise ValueError("native build no longer matches current Rust")
    remember(ROOT/native["wheel"], decode=False)
    if inputs[native["wheel"]] != native["wheel_sha256"]:
        raise ValueError("exact native artifact custody failed")
    output = remember(LANE/"study-admission-output-xz-v1/result.json")
    retained = qualify.retained_bytes(LANE)
    forecast = retained+2*output["measured_attempt_storage_bytes"]+32*1024**2
    fs = os.statvfs(ROOT)
    if (forecast > owner["retained_bytes"] or prior["prior_elapsed_seconds"] >= owner["queue_wall_seconds"]
            or fs.f_bavail*fs.f_frsize < 9*1024**3 or fs.f_favail < 10000):
        raise ValueError("successor budget/reserve admission failed")
    result = dict(schema="quantbt.q121163.final_study_admission.v1", status="ADMITTED_LOCAL_Q121163_ONLY",
        successor_policy="fresh_carry_undefined_oos_v1", **prior, input_sha256=inputs,
        source_pins=str((LANE/"undefined-oos-successor-regression-01/source-pins.json").relative_to(ROOT)),
        source_members=len(current), historical_full_regression_changed_paths=sorted(changed),
        historical_financial_unchanged_claim=False, owner_amendment_sha256=sha(owner_path),
        native_wheel_sha256=native["wheel_sha256"], retained_before_bytes=retained,
        forecast_retained_bytes=forecast, retained_forecast_is_not_worst_case=True,
        physical_work="Fresh Carry Mode4 28x128 + first Carry Mode5 256; old work separately retained",
        exact_full_wfo_recovery="NOT_CERTIFIED", later_phases_ci_publication="NOT_AUTHORIZED")
    save(LANE/"final-study-admission-v3.json", result)
    print(json.dumps({k:v for k,v in result.items() if k != "input_sha256"}, sort_keys=True))


if __name__ == "__main__":
    admit()
