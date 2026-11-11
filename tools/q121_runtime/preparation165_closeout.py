"""Reconcile exact receipts; synthetic performance is not native certification."""
import json

from .campaign164_store import json_bytes, write_file
from .l2day165.control import digest
from .preparation165_control import ROOT, DOC, LANE, PRIOR_SECONDS, resources, verify_entry


def main():
    entry = json.loads((LANE / "entry.json").read_bytes()); verify_entry(entry)
    receipts = [json.loads((LANE / n / "receipt.json").read_bytes()) for n in ("tests", "profile")]
    if any(row["status"] != "PASS" for row in receipts): raise ValueError("SYNTHETIC_GATES_NOT_PASS")
    tests = json.loads((LANE / "tests/result.json").read_bytes())
    profile = json.loads((LANE / "profile/profile-result.json").read_bytes())
    cleanup = json.loads((LANE / "cleanup.json").read_bytes())
    registration = json.loads((LANE / "normalized-read-registration.json").read_bytes())
    if (cleanup["status"] != "PASS" or tests["bad_reports"] or registration["launch_authorized"]
            or (LANE / "normalize").exists() or (LANE / "normalized-read-approval.json").exists()):
        raise ValueError("SOURCE_READ_MUST_REMAIN_NOT_RUN")
    cells = {(r["view"], r["guard"]): r for r in profile["cells"]}
    old = cells["historical", "historical_all_calls"]["median_seconds"]
    new = cells["indexed", "monitoring"]["median_seconds"]
    result = dict(schema="quantbt.q121165.preparation_successor_result.v1",
        status="SYNTHETIC_PARITY_PROFILE_PASS_NORMALIZED_READ_REGISTERED_NOT_RUN",
        phase_status="OPEN_NOT_16_6", entry_sha256=digest(LANE / "entry.json"),
        tests=tests, profile=profile, receipts=receipts,
        cumulative_charged_command_seconds=PRIOR_SECONDS + sum(r["elapsed_seconds"] for r in receipts),
        descriptive_synthetic_old_over_new_median=old/new,
        matched_full_real_source_speedup="NOT_MEASURED_NOT_CLAIMED", native_speedup="NOT_MEASURED_NOT_CLAIMED",
        historical_timeout="FAIL_RETAINED_UNCHANGED", production_core_rust_api_changed=False,
        guard_monitoring_docs="https://docs.python.org/3.12/library/sys.monitoring.html",
        financial_calls=0, worker_real_payload_opens=0, real_normalized_decodes=0,
        controller_payload_custody_sha_hashing="PERFORMED_PRE_POST_SEPARATE_FROM_DECODING",
        current_decompression_upper_debit=1_798_934_685, future_source_registration=registration,
        cleanup=cleanup, resources=resources(), delegates_closed=[
            "01a1cc28-77db-7012-ae8b-0505ff486cad", "01a1cc2f-182c-7e52-ab9a-880595586f3c"])
    write_file(DOC, "preparation_successor_result.json", json_bytes(result))
    pins = dict(entry["pins"])
    for path in LANE.rglob("*"):
        if path.is_file(): pins[str(path.relative_to(ROOT))] = digest(path)
    write_file(LANE, "terminal.json", json_bytes(dict(status=result["status"], source_and_evidence_pins=pins,
        result_sha256=digest(DOC / "preparation_successor_result.json"))))
    print(json.dumps(dict(status=result["status"], tests=tests["tests"], named_tests=tests["named_tests"],
        charged_seconds=result["cumulative_charged_command_seconds"], synthetic_median_ratio=old/new,
        native_execution=False, real_normalized_decodes=0), sort_keys=True))


if __name__ == "__main__": main()
