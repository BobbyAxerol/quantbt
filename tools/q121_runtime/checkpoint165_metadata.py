"""Authenticated plain metadata and payload stat custody; no payload reads."""
import json
from pathlib import Path
import re
import stat

from .campaign164_store import read_file, require
from .limited165.checkpoint_inventory import CheckpointPlan, digest, preflight

DOC = "docs/upgrades/q121-16-5/"
DATA = DOC + "limited_pilot_data_manifest.json"
NORMALIZED = DOC + "normalized_read_execution_result.json"
DATA_SHA = "fa32e47dd5aa7b768ef9b4c45c14998b9b054518d2db1a1699bff3a964ee8e8c"
NORMALIZED_SHA = "8b26ad072ae77c37f8ab0d2df8ff1bf9b241ece9f9d6b776a4bbb581286e7f67"
JOURNAL = ".maturin/q121-16-5/attempt-001/preparation-successor-05/normalize/progress/"
NORMALIZED_SCHEMA = "quantbt.q121165.normalized_read_execution_result.v1"


def normalized_pins(value):
    require(type(value) is dict and value.get("schema") == NORMALIZED_SCHEMA,
            "CHECKPOINT_NORMALIZED_SCHEMA")
    pins = value.get("delta_pins")
    require(type(pins) is dict and 0 < len(pins) <= 256
            and JOURNAL + "progress.json" in pins
            and all(type(n) is str and type(h) is str and re.fullmatch(r"[0-9a-f]{64}", h)
                    for n, h in pins.items()), "CHECKPOINT_NORMALIZED_DELTA_PINS")
    return dict(pins)


def _read(root, name, sha, pins):
    require(name.endswith(".json") and (name in {DATA, NORMALIZED}
            or name == JOURNAL + "progress.json" or re.fullmatch(re.escape(JOURNAL) + r"event-[0-9]{4}\.json", name)),
            "CHECKPOINT_METADATA_ALLOWLIST")
    path = root / name
    raw = read_file(path.parent, path.name, 2 * 1024**2 if name == NORMALIZED else 32 * 1024)
    import hashlib
    require(hashlib.sha256(raw).hexdigest() == sha, "CHECKPOINT_METADATA_HASH")
    pins[name] = sha
    return json.loads(raw)


def _stat(root, name, expected_bytes):
    path = root / name
    require(not path.is_symlink() and path.resolve() == path and stat.S_ISREG(path.lstat().st_mode),
            "CHECKPOINT_PAYLOAD_STAT_PATH")
    value = path.stat()
    require(value.st_size == expected_bytes, "CHECKPOINT_PAYLOAD_STAT_SIZE")
    return [value.st_size, value.st_mtime_ns, value.st_ino, value.st_dev, value.st_mode]


def prepare(root):
    root = Path(root).resolve()
    pins = {}
    data = _read(root, DATA, DATA_SHA, pins)
    old = _read(root, NORMALIZED, NORMALIZED_SHA, pins)
    expected = normalized_pins(old)
    require(old["status"] == "NORMALIZED_READ_PASS_SOURCE_REQUESTS_HELD"
            and old["progress"]["cumulative_decompression_upper_debit"] == 1_806_944_841,
            "CHECKPOINT_NORMALIZED_PREDECESSOR")
    header = _read(root, JOURNAL + "progress.json", expected[JOURNAL + "progress.json"], pins)
    head, completed = digest(header), {}
    names = sorted(n for n in expected if re.fullmatch(re.escape(JOURNAL) + r"event-[0-9]{4}\.json", n))
    require(names and len(names) <= 128, "CHECKPOINT_JOURNAL_EVENT_CAP")
    active = {}
    for index, name in enumerate(names):
        require(name == JOURNAL + f"event-{index:04d}.json", "CHECKPOINT_JOURNAL_GAP")
        event = _read(root, name, expected[name], pins)
        require(event["sequence"] == index and event["previous_sha256"] == head
                and event["sha256"] == digest({k: v for k, v in event.items() if k != "sha256"}),
                "CHECKPOINT_JOURNAL_CHAIN")
        head = event["sha256"]
        if event["phase"] != "normalized-read":
            continue
        key = event["identity"]["window"]["window_id"]
        if event["state"] == "STARTED":
            require(key not in active and key not in completed, "CHECKPOINT_DUPLICATE_READ")
            active[key] = digest(event["identity"])
        else:
            require(event["state"] == "SEALED" and active.pop(key, None) == digest(event["identity"])
                    and key not in completed, "CHECKPOINT_UNSEALED_READ")
            completed[key] = event
    require(not active and set(completed) == {"W0", "W1"}
            and head == old["progress"]["journal_head_sha256"], "CHECKPOINT_JOURNAL_COMPLETION")
    require([w["window_id"] for w in data["windows"]] == ["W0", "W1"], "CHECKPOINT_MANIFEST_PAIR")
    plans = tuple(CheckpointPlan.from_event(w, completed[w["window_id"]]) for w in data["windows"])
    admission = preflight(plans)
    payload_stats = {}
    for item in admission["windows"]:
        payload_stats[item["checkpoint_path"]] = _stat(root, item["checkpoint_path"], item["checkpoint_ref"]["encoded_bytes"])
        boot = item["bootstrap_ref"]
        payload_stats[boot["path"]] = _stat(root, boot["path"], boot["bytes"])
    return dict(admission=admission, admission_sha256=digest(admission), metadata_pins=pins,
        payload_stat_identities=payload_stats, payload_integrity="HISTORICAL_DIGEST_AND_CURRENT_STAT_ONLY_NO_OPEN",
        checkpoint_payload_opens=0, bootstrap_payload_opens=0)
