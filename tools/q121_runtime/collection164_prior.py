"""Verify completed archive custody before spending its remaining allowance."""
import hashlib
import json


def prior_usage(root):
    folder = root/".maturin/q121-16-4/attempt-001/collection-01"
    if any(p.is_symlink() for p in (folder, *folder.parents)):
        raise ValueError("prior custody cannot traverse symlinks")
    receipt = folder/"collection.json"
    value = json.loads(receipt.read_bytes())
    entry = json.loads((folder/"entry.json").read_bytes())
    if (value["status"] != "COLLECTION_COMPLETE_NOT_FINANCIAL_ADMITTED"
            or value["source_unchanged"] is not True or value["collection_requests"] != 144
            or value["financial_executions"] or value["optimizer_attempts"]
            or len(value["objects"]) != 144 or len(value["archive_catalog"]) != 72):
        raise ValueError("only completed exact first tranche supplies continuation cost")
    pins = {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (receipt, folder/"entry.json")}
    for name, digest in entry["source_pins"].items():
        if hashlib.sha256((root/name).read_bytes()).hexdigest() != digest:
            raise ValueError("first collection source/admission changed")
        pins[name] = digest
    total = 0
    for ordinal, (row, planned) in enumerate(zip(value["objects"], entry["prospective_objects"], strict=True), 1):
        if (row["collection_request_ordinal"] != ordinal or row["total_with_discovery_ordinal"] != ordinal+32
                or any(row[k] != v for k, v in planned.items()) or row["status"] != "COMPLETE"):
            raise ValueError("prior attempt registry or disposition differs")
        for suffix in (".body", ".json"):
            path = folder/(row["id"]+suffix)
            if path.is_symlink() or not path.is_file():
                raise ValueError("unsafe/missing prior source member")
            raw = path.read_bytes()
            pins[str(path.relative_to(root))] = hashlib.sha256(raw).hexdigest()
            if suffix == ".body" and (len(raw) != row["body_bytes"] or pins[str(path.relative_to(root))] != row["body_sha256"]):
                raise ValueError("prior body bytes changed")
            if suffix == ".json" and json.loads(raw) != row:
                raise ValueError("prior response record differs")
        total += row["body_bytes"]
    if total != value["collection_body_bytes"]:
        raise ValueError("prior cumulative body counter differs from actual files")
    return value, pins
