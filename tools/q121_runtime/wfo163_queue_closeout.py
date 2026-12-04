"""Reconcile bounded receipts without rerunning finance or altering old evidence."""
import argparse
import hashlib
import json
from pathlib import Path

from tools.q121_runtime.qualify import retained_bytes
from tools.q121_runtime.wfo163_pilot import LANE
from tools.q121_runtime.wfo163_queue_forecast import storage_forecast


def reconcile(output):
    if output.exists() or output.is_symlink() or output.resolve().parent != LANE:
        raise ValueError("new closeout output must stay directly inside the retained lane")
    inputs = LANE/"queue-output-admission-v2"
    path = LANE/"queue-output-fixed-controls-02/receipt.json"
    receipt = json.loads(path.read_text())
    log = path.parent/"command.log"
    if (receipt["status"] != "PASS" or not receipt["source_unchanged"]
            or hashlib.sha256(log.read_bytes()).hexdigest() != receipt["log_sha256"]):
        raise ValueError("bounded measurement receipt custody failed")
    report = json.loads((inputs/"forecast.json").read_text())
    samples = json.loads((inputs/"storage-unit-samples.json").read_text())
    preflight = json.loads((inputs/"window-preflight.json").read_text())
    if len(preflight) != 112 or any(r["status"] != "PREPARATION_PASS_NOT_EXECUTION" for r in preflight):
        raise ValueError("all original calendars/source windows must remain visible")
    audits = [c["independent_accounting"] for c in report["measured_cells"] if "independent_accounting" in c]
    if len(audits) != 1 or audits[0]["daily_grids_checked"] != 730:
        raise ValueError("missing bounded original-account reconciliation")
    report["storage"] = storage_forecast(report["work"], report["measured_cells"], samples,
        existing_bytes=retained_bytes(LANE))
    report["native_peak_process_rss_bytes"] = receipt["child_high_water_rss_bytes"]
    report["bounded_financial_executions"] = sum(c["executed"] and not c.get("historical_receipt_reuse", False)
                                                  for c in report["measured_cells"])
    report["preparation_windows_passed_not_executed"] = len(preflight)
    report["native_accounting_status"] = audits[0]["status"]
    report["economic_profile_status"] = "NOT_QUALIFIED_INITIAL_ORDER_RISK_VINTAGE_STALES"
    report["carry_runtime_usable_as_target_study_eta"] = False
    report["planning_mode5_scope"] = "UPPER_BUDGET_TWO_256_STUDIES_NOT_NEW_OPTIMIZER_AUTHORIZATION"
    report["closure_scope"] = "WORK_AND_BOUNDED_MEASUREMENTS_RECONCILED_LONG_ADMISSION_BLOCKED"
    report["input_sha256"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in
        (inputs/"forecast.json", inputs/"storage-unit-samples.json", inputs/"window-preflight.json", path)}
    with output.open("x") as stream:
        json.dump(report, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(dict(status=report["status"], work=report["work"]["proposal_slots_total"],
        physical=report["work"]["physical_account_upper_bound_total"],
        calendars=len(preflight), financial_executions=report["bounded_financial_executions"],
        storage=report["storage"], actual_optimizer_proposals=0), sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    reconcile(parser.parse_args().output)
