"""Pure checkpoint admission from sealed metadata; never opens a payload."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import PurePosixPath
import re

from ..campaign164_store import json_bytes, require, validate_ref
from .progress import _check_identity

SCHEMA = "quantbt.q121165.checkpoint_inventory_admission.v1"
BLOB_ROOT = ".maturin/q121-16-5/attempt-001/preparation-successor-05/normalize/progress/blobs"
BOOT_ROOT = ".maturin/q121-16-5/attempt-001/one-day-source-01/normalized"
PRIOR_READ_SECONDS = 556.9901464398718
PRIOR_EXPANDED_DEBIT = 1_806_944_841
EXPANSION_RESERVATION = 16 * 1024**2
HASH = re.compile(r"[0-9a-f]{64}")


def digest(value):
    return hashlib.sha256(json_bytes(value)).hexdigest()


def _path(value):
    require(type(value) is str and bool(value) and "\\" not in value
            and not PurePosixPath(value).is_absolute() and ".." not in value.split("/")
            and str(PurePosixPath(value)) == value, "CHECKPOINT_ADMISSION_PATH")


@dataclass(frozen=True, slots=True)
class CheckpointPlan:
    identity_json: str
    reference_json: str
    event_sha256: str

    def __post_init__(self):
        require(type(self.identity_json) is str and len(self.identity_json.encode()) <= 8192
                and type(self.reference_json) is str and len(self.reference_json.encode()) <= 1024,
                "CHECKPOINT_ADMISSION_METADATA_BOUND")
        identity, ref = json.loads(self.identity_json), json.loads(self.reference_json)
        require(type(identity) is dict and type(ref) is dict, "CHECKPOINT_ADMISSION_OBJECT_SCHEMA")
        require(json_bytes(identity).decode() == self.identity_json
                and json_bytes(ref).decode() == self.reference_json, "CHECKPOINT_ADMISSION_CANONICAL")
        require(type(self.event_sha256) is str and HASH.fullmatch(self.event_sha256), "CHECKPOINT_ADMISSION_EVENT_HASH")
        window = identity.get("window", {})
        _check_identity(window.get("window_id"), identity)
        require(window["window_id"] in {"W0", "W1"}, "CHECKPOINT_ADMISSION_WINDOW")
        validate_ref(ref, "request")
        require(ref["encoding"] == "gzip" and 0 < ref["raw_bytes"] <= EXPANSION_RESERVATION
                and 0 < ref["encoded_bytes"] <= 2 * 1024**2, "CHECKPOINT_ADMISSION_BLOB_BOUND")
        boot = window.get("bootstrap_state")
        require(type(boot) is dict and set(boot) == {"path", "bytes", "sha256"}, "CHECKPOINT_ADMISSION_BOOTSTRAP")
        _path(boot["path"])
        require(boot["path"] == BOOT_ROOT + "/bootstrap-" + window["window_id"][1] + ".json"
                and type(boot["bytes"]) is int and 0 < boot["bytes"] <= 64 * 1024
                and type(boot["sha256"]) is str and HASH.fullmatch(boot["sha256"])
                and boot["sha256"] == window["lineage_descriptor"].get("saved_state_sha256")
                and window["lineage_descriptor"].get("cutoff_ms") == window["start_ms"]
                and type(window["lineage_descriptor"].get("prefix_rows")) is int
                and window["lineage_descriptor"]["prefix_rows"] >= 0
                and window["first_in_window_source_row"] == window["lineage_descriptor"].get("prefix_rows", -1) + 1,
                "CHECKPOINT_ADMISSION_BOOTSTRAP_LINEAGE")

    @classmethod
    def from_event(cls, window, event):
        require(type(window) is dict and type(window.get("book_rows")) is int,
                "CHECKPOINT_ADMISSION_WINDOW_SCHEMA")
        require(type(event) is dict and set(event) == {"sequence", "previous_sha256", "sha256", "identity",
                "phase", "state", "time_ns", "elapsed_ns", "data"}, "CHECKPOINT_ADMISSION_EVENT_SCHEMA")
        require(event["sha256"] == digest({k: v for k, v in event.items() if k != "sha256"})
                and event["phase"] == "normalized-read" and event["state"] == "SEALED",
                "CHECKPOINT_ADMISSION_SEALED_EVENT")
        require(type(event["sequence"]) is int and 0 <= event["sequence"] < 128
                and type(event["time_ns"]) is int and event["time_ns"] > 0
                and type(event["elapsed_ns"]) is int and event["elapsed_ns"] >= 0
                and type(event["previous_sha256"]) is str and HASH.fullmatch(event["previous_sha256"]),
                "CHECKPOINT_ADMISSION_EVENT_CLOCK")
        data = event["data"]
        require(type(data) is dict and set(data) == {"rows_ref", "expanded_bytes", "row_count", "crc_validated",
                "count_validated", "cumulative_decompression_upper_debit"}
                and data["crc_validated"] is True and data["count_validated"] is True
                and type(data["row_count"]) is int and data["row_count"] == window["book_rows"]
                and type(data["expanded_bytes"]) is int and 0 < data["expanded_bytes"] <= EXPANSION_RESERVATION,
                "CHECKPOINT_ADMISSION_SEALED_DATA")
        require(type(event["identity"]) is dict and event["identity"].get("window") == window,
                "CHECKPOINT_ADMISSION_WINDOW_IDENTITY")
        return cls(json_bytes(event["identity"]).decode(), json_bytes(data["rows_ref"]).decode(), event["sha256"])

    def record(self):
        identity, ref = json.loads(self.identity_json), json.loads(self.reference_json)
        return dict(window_id=identity["window"]["window_id"], identity=identity,
            identity_sha256=digest(identity), checkpoint_ref=ref,
            checkpoint_path=BLOB_ROOT + "/" + ref["encoded_sha256"] + ".blob",
            source_event_sha256=self.event_sha256,
            bootstrap_ref=identity["window"]["bootstrap_state"], payload_fresh_integrity="NOT_CHECKED_NO_OPEN")


def preflight(plans):
    require(type(plans) is tuple and len(plans) == 2 and all(type(p) is CheckpointPlan for p in plans),
            "CHECKPOINT_ADMISSION_EXACT_PAIR")
    rows = [p.record() for p in plans]
    require([r["window_id"] for r in rows] == ["W0", "W1"], "CHECKPOINT_ADMISSION_EXACT_PAIR")
    require(rows[0]["identity"]["window"]["end_exclusive_ms"] <= rows[1]["identity"]["window"]["start_ms"],
            "CHECKPOINT_ADMISSION_WINDOW_OVERLAP")
    require(len({r["checkpoint_path"] for r in rows}) == 2, "CHECKPOINT_ADMISSION_DUPLICATE_BLOB")
    expanded = sum(r["checkpoint_ref"]["raw_bytes"] for r in rows)
    require(expanded <= EXPANSION_RESERVATION, "CHECKPOINT_ADMISSION_AGGREGATE_EXPANSION")
    return dict(schema=SCHEMA, status="SEALED_METADATA_PREPARATION_ONLY", windows=rows,
        decode_authorized=False, native_authorized=False, read_intents_now=0, reserved_bytes_now=0,
        future_read=dict(max_checkpoint_intents=2, expanded_reservation_bytes=EXPANSION_RESERVATION,
            exact_checkpoint_expanded_bytes=expanded, command_total_seconds=120, rss_bytes=512 * 1024**2,
            prior_read_seconds=PRIOR_READ_SECONDS, prior_expanded_debit=PRIOR_EXPANDED_DEBIT,
            reserved_cumulative_expanded_debit=PRIOR_EXPANDED_DEBIT + EXPANSION_RESERVATION,
            complete_exact_cumulative_expanded_debit=PRIOR_EXPANDED_DEBIT + expanded,
            no_retry=True, crc_eof_and_raw_hash_required=True),
        inventory_required={name: None for name in ("retained_keys_including_tombstones", "timestamp_groups",
            "invalidation_causes_and_dependencies", "arrival_depth_and_price_eligibility", "shifted_scheduler_fanout",
            "actual_getter_counts_and_encoded_bytes")},
        actual_source_certified=False, six_source_cases="HELD_NO_DECODE_NO_NATIVE")
