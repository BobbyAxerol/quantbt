"""Read actual receipts and publish a held, not promoted, cold-stage outcome."""
import json

from .campaign164_store import json_bytes, write_file
from .l2day165.control import digest, verify
from .limited165.control import ROOT, resources


def main():
    base = ROOT / ".maturin/q121-16-5/attempt-001"
    lane = base / "limited-adapter-02"
    entry = json.loads((lane / "entry.json").read_bytes())
    verify(entry["pins"])
    receipts = [json.loads((base / relative).read_bytes()) for relative in (
        "limited-adapter-01/tests/receipt.json", "limited-adapter-02/tests/receipt.json",
        "limited-adapter-02/prepare/receipt.json")]
    tests = json.loads((lane / "tests/result.json").read_bytes())
    if ([row["status"] for row in receipts] != ["FAIL_RETAINED", "PASS", "FAIL_RETAINED"]
            or tests["tests"] != 91 or tests["bad_reports"] or tests["native_calls"]
            or receipts[-1]["returncode"] != -9):
        raise ValueError("CURRENT_HELD_RECEIPT_IDENTITY")
    controls = []
    for name in ("K01", "K02"):
        path = lane / "prepare" / (name + ".json")
        row = json.loads(path.read_bytes())
        if row["case_id"] != name or row["native_execution"] != "NOT_RUN":
            raise ValueError("CONTROL_REQUEST_ONLY")
        controls.append(dict(case_id=name, path=str(path.relative_to(ROOT)), sha256=digest(path),
                             request_sha256=row["request_sha256"]))
    cleanup = json.loads((lane / "cleanup.json").read_bytes())
    if cleanup["status"] != "PASS":
        raise ValueError("OPERATIONAL_EXIT_REQUIRED")
    result = dict(schema="quantbt.q121165.limited_adapter_result.v1",
        status="PURE_PASS_SOURCE_PREPARATION_TIMEOUT_RETAINED", phase_status="OPEN_NOT_16_6",
        entry_sha256=digest(lane / "entry.json"), current_pins=len(entry["pins"]),
        tests=dict(cases=tests["tests"], named_tests=tests["named_tests"], bad_reports=tests["bad_reports"],
                   junit=str((lane / "tests/junit.xml").relative_to(ROOT))),
        receipts=receipts, charged_command_seconds=sum(r["elapsed_seconds"] for r in receipts),
        metadata_cleanup_allowance_seconds=60, maximum_command_budget_seconds=600,
        maximum_sampled_owned_rss_bytes=max(r["peak_sampled_owned_rss_bytes"] for r in receipts),
        control_request_seals=controls, source_case_seals=0, registered_source_cases=6,
        native_imports=0, financial_calls=0, native_execution_authorized=False,
        normalized_expansion_measured_bytes=None, normalized_expansion_upper_debit_bytes=32 * 1024**2,
        cumulative_decompression_upper_debit_bytes=1_765_380_253 + 32 * 1024**2,
        measured_decompression_status="UNKNOWN_INTERRUPTED_NO_FREE_RETRY",
        source_count_crc_admission="NOT_CERTIFIED_BY_THIS_COMMAND", strict_source_admissions="0/6_UNCHANGED",
        holds=["SOURCE_PREPARATION_TIMEOUT", "FX_INVALIDATION_UNREPRESENTABLE_CASES_REFUSED",
               "HOLD_OUTPUT_BOUND", "EXACT_WHEEL_EXECUTION_APPROVAL_REQUIRED"],
        production_core_or_rust_accounting_changed=False, cleanup=cleanup,
        resources_at_closeout=resources(), delegates_closed=[
            "01a1cc0a-41e3-7a81-a60a-3a010240f3f1", "01a1cc0e-051f-7460-8f22-b05b251c891a"])
    write_file(ROOT / "docs/upgrades/q121-16-5", "limited_adapter_result.json", json_bytes(result))
    pins = dict(entry["pins"])
    for path in lane.rglob("*"):
        if path.is_file():
            pins[str(path.relative_to(ROOT))] = digest(path)
    write_file(lane, "terminal.json", json_bytes(dict(status=result["status"],
        source_and_evidence_pins=pins, source_and_evidence_files=len(pins),
        result_sha256=digest(ROOT / "docs/upgrades/q121-16-5/limited_adapter_result.json"))))
    print(json.dumps({key: result[key] for key in ("status", "tests", "charged_command_seconds",
                       "maximum_sampled_owned_rss_bytes", "source_case_seals", "native_execution_authorized")}, sort_keys=True))


if __name__ == "__main__":
    main()
