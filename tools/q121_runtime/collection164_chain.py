"""Cold verification of sequential collection receipts and exact remaining cost."""
import hashlib
import json
from pathlib import Path


def usage(root, receipts):
    lane = root/".maturin/q121-16-4/attempt-001"
    objects, pins, count, size = [], {}, 0, 0
    for ordinal, ref in enumerate(receipts, 1):
        path = root/ref["path"]
        if path != lane/f"collection-{ordinal:02}"/"collection.json" or any(p.is_symlink() for p in (path, *path.parents)):
            raise ValueError("exact sequential collection custody required")
        def read(p):
            raw = p.read_bytes();pins[str(p.relative_to(root))] = hashlib.sha256(raw).hexdigest();return raw
        raw = read(path)
        if hashlib.sha256(raw).hexdigest() != ref["sha256"]:
            raise ValueError("prior collection receipt changed")
        receipt = json.loads(raw);entry = json.loads(read(path.parent/"entry.json"))
        if (receipt["status"] != "COLLECTION_COMPLETE_NOT_FINANCIAL_ADMITTED"
                or receipt["source_unchanged"] is not True or receipt["financial_executions"] or receipt["optimizer_attempts"]):
            raise ValueError("failed/incomplete collection cannot reset or resume a budget")
        for name, value in entry["source_pins"].items():
            if hashlib.sha256((root/name).read_bytes()).hexdigest() != value:
                raise ValueError("prior producer/source changed")
            pins[name] = value
        for row in receipt["objects"]:
            count += 1
            if row["collection_request_ordinal"] != count or row["total_with_discovery_ordinal"] != count+32:
                raise ValueError("request chain is not contiguous")
            body = read(path.parent/(row["id"]+".body"))
            record = json.loads(read(path.parent/(row["id"]+".json")))
            if (record != row or len(body) != row["body_bytes"]
                    or hashlib.sha256(body).hexdigest() != row["body_sha256"]):
                raise ValueError("prior response/body accounting differs")
            size += len(body);objects.append(row)
        if count != receipt["collection_requests"] or size != receipt["collection_body_bytes"]:
            raise ValueError("cumulative collection cost differs from actual records")
    if len({r["id"] for r in objects}) != count or len({r["url"] for r in objects}) != count:
        raise ValueError("duplicate request cannot be passed as distinct collection work")
    return objects, count, size, pins
