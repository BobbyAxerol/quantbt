"""Executable bounded source-read registration; activation needs owner approval."""
import json

from .campaign164_store import json_bytes, write_file
from .l2day165.control import digest
from .preparation165_control import ROOT, DOC, LANE, PRIOR_SECONDS, resources, verify_entry


def register():
    entry = json.loads((LANE / "entry.json").read_bytes()); verify_entry(entry)
    receipts = [json.loads((LANE / name / "receipt.json").read_bytes()) for name in ("tests", "profile")]
    if any(r["status"] != "PASS" for r in receipts): raise ValueError("SUCCESSOR_PURE_PROFILE_GATES_REQUIRED")
    data = json.loads((DOC / "limited_pilot_data_manifest.json").read_bytes())
    charged = PRIOR_SECONDS + sum(r["elapsed_seconds"] for r in receipts)
    result = dict(schema="quantbt.q121165.normalized_read_registration.v1", status="REGISTERED_NOT_RUN",
        launch_authorized=False, native_execution_authorized=False, entry_sha256=digest(LANE / "entry.json"),
        command=["/root/bobby/pool_alpha/.venv/bin/python", "-B", "-m", "tools.q121_runtime.preparation165_control", "normalize"],
        activation_file=str((LANE / "normalized-read-approval.json").relative_to(ROOT)),
        data_manifest_sha256=digest(DOC / "limited_pilot_data_manifest.json"),
        windows=[dict(window_id=w["window_id"], source=w["book"], rows=w["book_rows"],
                      first_source_row=w["first_in_window_source_row"],
                      maximum_gzip_opens=1, maximum_expanded_bytes=16 * 1024**2) for w in data["windows"]],
        combined_expansion_cap=32 * 1024**2, prior_decompression_upper_debit=1_798_934_685,
        future_upper_debit_if_fully_reserved=1_832_489_117, charged_seconds_before_source=charged,
        maximum_source_seconds=min(120, 600 - charged), total_command_budget_seconds=600,
        normalized_open_intents_created=0, normalized_reads_executed=0,
        output=str((LANE / "normalize").relative_to(ROOT)), checkpoint=str((LANE / "normalize/progress").relative_to(ROOT)),
        reuse_controls=str((ROOT / ".maturin/q121-16-5/attempt-001/limited-adapter-02/prepare").relative_to(ROOT)),
        builder_identity={key: value for key, value in entry["pins"].items()
                          if key.startswith("tools/q121_runtime/limited165/")}, resources=resources())
    if result["maximum_source_seconds"] <= 0 or len(result["windows"]) != 2:
        raise ValueError("NO_FINITE_NORMALIZED_READ_BUDGET")
    write_file(LANE, "normalized-read-registration.json", json_bytes(result))
    return {key: result[key] for key in ("status", "launch_authorized", "maximum_source_seconds", "charged_seconds_before_source")}


def require_launch(entry):
    """Operator activation is recorded separately; registration alone cannot run."""
    path = LANE / "normalized-read-registration.json"
    value = json.loads(path.read_bytes())
    approval = LANE / "normalized-read-approval.json"
    if approval.is_symlink() or not approval.is_file(): raise ValueError("NORMALIZED_READ_OWNER_LAUNCH_APPROVAL_REQUIRED")
    grant = json.loads(approval.read_bytes())
    expected = dict(schema="quantbt.q121165.normalized_read_approval.v1", owner_approved=True,
                    registration_sha256=digest(path))
    if (grant != expected or type(grant.get("owner_approved")) is not bool
            or value["status"] != "REGISTERED_NOT_RUN"
            or value["entry_sha256"] != digest(LANE / "entry.json")
            or value["data_manifest_sha256"] != digest(DOC / "limited_pilot_data_manifest.json")
            or value["combined_expansion_cap"] != 32 * 1024**2):
        raise ValueError("NORMALIZED_READ_ACTIVATION_IDENTITY")
    for name in ("tests", "profile"):
        if json.loads((LANE / name / "receipt.json").read_bytes())["status"] != "PASS":
            raise ValueError("NORMALIZED_READ_PREREQUISITE_CHANGED")
    verify_entry(entry)
    return value
