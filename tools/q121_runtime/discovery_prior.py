"""Verify completed discovery custody before spending the remaining budget."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re


def previous_usage(plan: dict, root: Path) -> tuple[int, int, dict[str, str]]:
    if "previous_discovery" not in plan:
        return 0, 0, {}
    previous = plan["previous_discovery"]
    if not isinstance(previous, dict) or set(previous) != {"receipt", "sha256"}:
        raise ValueError("exact previous discovery receipt binding required")
    path = root/previous["receipt"]
    expected = root/".maturin/q121-16-4/attempt-001/discovery-01/receipt.json"
    if path != expected or any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("only the completed initial discovery can supply budget")
    pins = {}

    def read_file(file):
        if not file.is_file() or file.is_symlink():
            raise ValueError("previous discovery member is missing or unsafe")
        body = file.read_bytes()
        pins[str(file.relative_to(root))] = hashlib.sha256(body).hexdigest()
        return body

    raw = read_file(path)
    if hashlib.sha256(raw).hexdigest() != previous["sha256"]:
        raise ValueError("previous discovery receipt hash changed")
    value = json.loads(raw)
    if (value.get("schema") != "quantbt.q121164.public_discovery.v1"
            or value.get("status") != "DISCOVERY_COMPLETE_NOT_DATA_ADMITTED"
            or value.get("source_unchanged") is not True
            or value.get("financial_executions") != 0 or value.get("optimizer_attempts") != 0):
        raise ValueError("incomplete/failed discovery is not resumable budget")
    requests, size, rows = value["request_count"], value["response_body_bytes_read"], value["objects"]
    if (type(requests) is not int or type(size) is not int or requests <= 0 or size < 0
            or len(rows) != requests or len({r["id"] for r in rows}) != requests):
        raise ValueError("previous request/body ledger is inconsistent")
    total = 0
    for ordinal, row in enumerate(rows, 1):
        if (not re.fullmatch(r"[a-z0-9-]{1,80}", row["id"])
                or row["request_ordinal"] != ordinal or type(row["body_bytes"]) is not int
                or type(row["maximum_body_bytes"]) is not int
                or not 0 <= row["body_bytes"] <= row["maximum_body_bytes"] <= 2*1024**2):
            raise ValueError("invalid previous object accounting")
        body = read_file(path.parent/(row["id"]+".body"))
        if len(body) != row["body_bytes"] or hashlib.sha256(body).hexdigest() != row["body_sha256"]:
            raise ValueError("previous discovery body changed")
        if json.loads(read_file(path.parent/(row["id"]+".json"))) != row:
            raise ValueError("previous response record differs from its receipt")
        total += len(body)
    if total != size:
        raise ValueError("previous aggregate bytes differ from actual bodies")
    limits = plan["limits"]
    if (requests+len(plan["planned_objects"]) > limits["maximum_http_requests_including_failed_and_redirects"]
            or size+sum(r["maximum_bytes"] for r in plan["planned_objects"]) > limits["maximum_response_body_bytes_read"]):
        raise ValueError("followup would exceed the cumulative owner budget")
    return requests, size, pins
