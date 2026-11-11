"""Metadata-only audit/cleanup for the one authorized normalized read."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess

from .campaign164_store import json_bytes, write_file
from .cleanup import host_owners
from .l2day165.control import digest, verify
from .limited165.progress import PreparationProgress
from .owner import runtime_owner
from .preparation165_control import ROOT, DOC, LANE, SCRATCH, resources, verify_entry


def load(path):
    return json.loads(path.read_bytes())


def audit():
    entry = load(LANE / "entry.json")
    verify_entry(entry)
    terminal = load(LANE / "terminal.json")
    verify(terminal["source_and_evidence_pins"])
    if digest(DOC / "preparation_successor_result.json") != terminal["result_sha256"]:
        raise ValueError("PREDECESSOR_RESULT_CHANGED")
    registration = load(LANE / "normalized-read-registration.json")
    expected = dict(schema="quantbt.q121165.normalized_read_approval.v1", owner_approved=True,
                    registration_sha256=digest(LANE / "normalized-read-registration.json"))
    if load(LANE / "normalized-read-approval.json") != expected:
        raise ValueError("OWNER_ACTIVATION_CHANGED")
    output = LANE / "normalize"
    receipt, result = load(output / "receipt.json"), load(output / "result.json")
    manifest = load(output / "request-manifest.json")
    if (receipt["status"] != "PASS" or receipt["returncode"] != 0
            or receipt["log_sha256"] != digest(output / "command.log")
            or receipt["elapsed_seconds"] > registration["maximum_source_seconds"]
            or any(result[k] != value for k, value in manifest.items())
            or any(result[k] != 0 for k in ("native_calls", "native_imports", "financial_calls",
                                          "raw_archive_decode_bytes", "public_trade_decode_bytes"))
            or result["guard"]["denied"]):
        raise ValueError("NORMALIZED_COMMAND_OR_AUTHORITY_MISMATCH")
    if not (output / "progress/progress.json").is_file():
        raise ValueError("MISSING_DURABLE_PROGRESS")
    progress = PreparationProgress(output / "progress")
    summary = progress.summary()
    if (summary != result["preparation_progress"] or summary["read_intents"] != 2
            or summary["completed_reads"] != 2 or summary["normalized_reserved_bytes"] != 0
            or result["real_normalized_reads"] != 2
            or summary["normalized_expanded_bytes"] > registration["combined_expansion_cap"]
            or len(result["cases"]) != 8):
        raise ValueError("NORMALIZED_DEBIT_OR_CASE_MISMATCH")
    stages = []
    for (_, phase), value in progress.stages.items():
        end = value.get("end")
        if end is None or end["state"] != "SEALED": raise ValueError("UNSEALED_PREPARATION_STAGE")
        identity = end["identity"]
        stages.append(dict(window_id=None if identity is None else identity["window"]["window_id"],
            phase=phase, elapsed_seconds=end["elapsed_ns"] / 1e9,
            source_data=end["data"] if phase == "normalized-read" else None))
    for window in registration["windows"]:
        rows = [r for r in stages if r["phase"] == "normalized-read" and r["window_id"] == window["window_id"]]
        if (len(rows) != 1 or rows[0]["source_data"]["row_count"] != window["rows"]
                or rows[0]["source_data"]["expanded_bytes"] > window["maximum_expanded_bytes"]):
            raise ValueError("SOURCE_WINDOW_COUNT_OR_BUDGET")
    # Verify encoded checkpoint/output refs without another gzip decode.
    refs = [event["data"][key] for event in progress.events if event["state"] == "SEALED"
            for key in ("rows_ref", "output_ref") if key in event["data"]]
    for ref in refs:
        path = output / "progress/blobs" / (ref["encoded_sha256"] + ".blob")
        if path.is_symlink() or path.stat().st_size != ref["encoded_bytes"] or digest(path) != ref["encoded_sha256"]:
            raise ValueError("CHECKPOINT_ENCODED_CUSTODY")
    for case in result["cases"]:
        refs = [case["lowering_ref"]] if "lowering_ref" in case else list(case["refs"].values())
        store = output / "blobs" if "lowering_ref" in case else ROOT / case["blob_store"]
        for ref in refs:
            path = store / (ref["encoded_sha256"] + ".blob")
            if path.is_symlink() or path.stat().st_size != ref["encoded_bytes"] or digest(path) != ref["encoded_sha256"]:
                raise ValueError("REQUEST_ENCODED_CUSTODY")
    pins = {str(p.relative_to(ROOT)): digest(p) for p in output.rglob("*") if p.is_file()}
    for path in (LANE / "normalized-read-registration.json", LANE / "normalized-read-approval.json",
                 DOC / "NORMALIZED_READ_EXECUTION_ADMISSION.md", Path(__file__).resolve()):
        pins[str(path.relative_to(ROOT))] = digest(path)
    value = dict(schema="quantbt.q121165.normalized_read_audit.v1", status="PASS_METADATA_COLD_ONLY",
        predecessor_terminal_sha256=digest(LANE / "terminal.json"), delta_pins=pins,
        registration_sha256=digest(LANE / "normalized-read-registration.json"),
        command_receipt=receipt, progress=summary, stage_timings=stages, cases=result["cases"],
        native_calls=0, new_source_decodes_during_audit=0, checkpoint_gzip_decodes_during_audit=0,
        cumulative_charged_command_seconds=registration["charged_seconds_before_source"] + receipt["elapsed_seconds"],
        source_reads_from_worker=result["real_normalized_reads"], resources=resources())
    write_file(LANE, "normalized-read-audit.json", json_bytes(value))
    print(json.dumps(dict(status=value["status"], stages=len(stages), progress=summary)))


def cleanup():
    value = load(LANE / "normalized-read-audit.json")
    if value["status"] != "PASS_METADATA_COLD_ONLY": raise ValueError("AUDIT_FIRST")
    if SCRATCH.is_symlink() or SCRATCH.resolve() != SCRATCH or not SCRATCH.is_dir():
        raise ValueError("CANONICAL_REGISTERED_SCRATCH_REQUIRED")
    subprocess.run(["git", "check-ignore", "-q", str(SCRATCH.relative_to(ROOT))], cwd=ROOT, check=True)
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="Q121-16.5-normalized-read-cleanup",
                       command=["tools.q121_runtime.normalized165_exit", "cleanup"]):
        entry = load(LANE / "entry.json")
        verify_entry(entry)
        if digest(LANE / "terminal.json") != value["predecessor_terminal_sha256"]:
            raise ValueError("PREDECESSOR_TERMINAL_CHANGED")
        pins = dict(load(LANE / "terminal.json")["source_and_evidence_pins"])
        pins.update(value["delta_pins"])
        verify(pins)
        checked, busy = host_owners([SCRATCH])
        if busy: raise ValueError("BUSY_SCRATCH_OWNERS")
        if list(SCRATCH.iterdir()): raise ValueError("UNREVIEWED_NONEMPTY_SCRATCH")
        before = os.statvfs(ROOT)
        shutil.rmtree(SCRATCH)
        verify(pins)
        after = os.statvfs(ROOT)
        result = dict(schema="quantbt.q121165.normalized_read_cleanup.v1", status="PASS",
            host_pids_checked=checked, busy_owners=busy, protected_files=len(pins), mismatches=[],
            removed_paths=[str(SCRATCH.relative_to(ROOT))], resources=resources(),
            before_free_bytes=before.f_bavail * before.f_frsize, after_free_bytes=after.f_bavail * after.f_frsize,
            observed_free_delta_bytes=(after.f_bavail - before.f_bavail) * after.f_frsize,
            audit_sha256=digest(LANE / "normalized-read-audit.json"), native_calls=0, new_source_decodes=0)
        write_file(LANE, "normalized-read-cleanup.json", json_bytes(result))
        print(json.dumps(result, sort_keys=True))


def finalize():
    value = load(LANE / "normalized-read-audit.json")
    cleanup_receipt = load(LANE / "normalized-read-cleanup.json")
    if cleanup_receipt["status"] != "PASS" or cleanup_receipt["audit_sha256"] != digest(LANE / "normalized-read-audit.json"):
        raise ValueError("CLEANUP_REQUIRED")
    verify_entry(load(LANE / "entry.json")); verify(value["delta_pins"])
    result = dict(value, schema="quantbt.q121165.normalized_read_execution_result.v1",
        status="NORMALIZED_READ_PASS_SOURCE_REQUESTS_HELD", phase_status="OPEN_NOT_16_6",
        native_execution="NOT_RUN_NOT_AUTHORIZED", financial_economics="NOT_EVALUATED",
        cleanup=cleanup_receipt, current_resources=resources(),
        prior_synthetic_result_unchanged_sha256=digest(DOC / "preparation_successor_result.json"),
        audit_sha256=digest(LANE / "normalized-read-audit.json"),
        notes=["Original registration/terminal remain historical, activation is append-only.",
               "Source gzip expansion differs from controller compressed-byte custody hashing.",
               "Partial historical timeout is not a matched runtime or a retroactive PASS."])
    write_file(DOC, "normalized_read_execution_result.json", json_bytes(result))
    write_file(LANE, "normalized-read-terminal.json", json_bytes(dict(
        schema="quantbt.q121165.normalized_read_terminal.v1", status=result["status"],
        result_sha256=digest(DOC / "normalized_read_execution_result.json"),
        predecessor_terminal_sha256=digest(LANE / "terminal.json"),
        audit_sha256=digest(LANE / "normalized-read-audit.json"),
        cleanup_sha256=digest(LANE / "normalized-read-cleanup.json"))))
    print(json.dumps(dict(status=result["status"], cumulative_seconds=value["cumulative_charged_command_seconds"],
                         current_resources=resources()), sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("audit", "cleanup", "finalize"))
    args = parser.parse_args()
    {"audit": audit, "cleanup": cleanup, "finalize": finalize}[args.action]()
