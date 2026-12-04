"""Lossless bounded JSON analysis custody, not a native financial certificate."""
import os

from . import campaign164_store as store
from .joint166_archive import _inventory, _json_keys
from .limited165.packets import _publish

SCHEMA = "quantbt.q121166.derived_document.v1"
ROLE = "DERIVED_COLD_ORACLE_ANALYSIS"
CAP, CHUNK, HEADER = 32*1024**2, 1024**2, 256*1024
INTENT, MANIFEST, COMMIT, FAILURE = "intent.json", "manifest.json", "COMMIT", "failure.json"


def _need(ok, reason):
    store.require(ok, "joint document: "+reason)


def _name(index):
    return "chunk-"+str(index).zfill(4)+".json"


def write_document(root, value, *, binding):
    """Publish complete derived facts, retaining intent/failure on any stop."""
    root = store.absolute(root)
    _need(type(value) is dict and type(binding) is dict, "plain document/binding dictionaries required")
    _json_keys(binding)
    binding = store.json_object(store.json_bytes(binding))
    with store.directory(root.parent, create=True) as parent:
        os.mkdir(root.name, dir_fd=parent)
        os.fsync(parent)
    refs, decoded, encoded = [], 0, 0
    try:
        intent = store.json_bytes(dict(schema=SCHEMA+".intent", role=ROLE, binding=binding,
                                      custody="NOT_FINANCIAL_QUALIFICATION"))
        _need(len(intent) <= HEADER, "intent header cap")
        _publish(root, INTENT, intent)
        _json_keys(value)
        raw = store.json_bytes(value)
        _need(0 < len(raw) <= CAP, "document decoded cap")
        blobs = store.BlobStore(root/"blobs", max_store_bytes=CAP)
        for index, start in enumerate(range(0, len(raw), CHUNK)):
            part = raw[start:start+CHUNK]
            ref, compressed = store._prepare(part, "gzip")
            row = dict(schema=SCHEMA+".chunk", index=index, offset=start, blob=ref,
                       previous_sha256=None if not refs else refs[-1]["sha256"])
            record = store.json_bytes(row)
            _need(len(record) <= HEADER and len(record)+len(part) <= 4*1024**2,
                  "chunk packet/header cap")
            decoded += len(part)+len(record)
            encoded += len(compressed)+len(record)
            _need(decoded <= CAP and encoded <= CAP, "document aggregate cap")
            _need(blobs.put(part) == ref, "chunk publication drift")
            _publish(root, _name(index), record)
            refs.append(dict(sha256=store.digest(record), bytes=len(record)))
        manifest = dict(schema=SCHEMA, role=ROLE, state="SEALED", binding=binding, chunks=refs,
            raw_bytes=len(raw), raw_sha256=store.digest(raw), decoded_bytes=decoded, encoded_bytes=encoded,
            custody="NOT_FINANCIAL_QUALIFICATION", intent_sha256=store.digest(intent))
        body = store.json_bytes(manifest)
        sha = store.digest(body)
        commit = store.json_bytes(dict(schema=SCHEMA+".commit", manifest_sha256=sha))
        overhead = len(intent)+len(body)+len(commit)
        _need(overhead <= HEADER and decoded+overhead <= CAP and encoded+overhead <= CAP,
              "document global envelope/aggregate cap")
        _publish(root, MANIFEST, body)
        _publish(root, COMMIT, commit)
        return dict(manifest_sha256=sha, raw_bytes=len(raw), decoded_bytes=decoded+overhead,
                    encoded_bytes=encoded+overhead, role=ROLE)
    except BaseException as error:
        failure = store.json_bytes(dict(schema=SCHEMA+".failure", state="INCOMPLETE",
            role=ROLE, custody="NOT_FINANCIAL_QUALIFICATION", published_chunks=len(refs),
            error_type=type(error).__module__+"."+type(error).__qualname__,
            source_financial_packet_required=True))
        _publish(root, FAILURE, failure)
        raise


def read_document(root, *, manifest_sha256, binding):
    """Read every chunk/hash/member; never execute finance or infer its validity."""
    root = store.absolute(root)
    names = _inventory(root)
    _need(FAILURE not in names, "failure prevents complete readback")
    raw = store.read_file(root, MANIFEST, HEADER)
    _need(store.digest(raw) == manifest_sha256, "manifest pin")
    manifest = store.json_object(raw)
    keys = {"schema", "role", "state", "binding", "chunks", "raw_bytes", "raw_sha256",
            "decoded_bytes", "encoded_bytes", "custody", "intent_sha256"}
    _need(set(manifest) == keys and manifest["schema"] == SCHEMA and manifest["role"] == ROLE
          and manifest["state"] == "SEALED" and manifest["custody"] == "NOT_FINANCIAL_QUALIFICATION",
          "manifest schema/role/custody")
    _need(type(binding) is dict and type(manifest["binding"]) is dict
          and store.json_bytes(manifest["binding"]) == store.json_bytes(binding), "binding mismatch")
    _json_keys(binding)
    _need(all(type(manifest[k]) is int and 0 < manifest[k] <= CAP
              for k in ("raw_bytes", "decoded_bytes", "encoded_bytes")), "document byte caps")
    refs = manifest["chunks"]
    _need(type(refs) is list and 0 < len(refs) <= CAP//CHUNK, "chunk count")
    intent = store.read_file(root, INTENT, HEADER)
    _need(store.digest(intent) == manifest["intent_sha256"] and intent == store.json_bytes(dict(
        schema=SCHEMA+".intent", role=ROLE, binding=binding, custody="NOT_FINANCIAL_QUALIFICATION")),
        "intent binding")
    commit = store.read_file(root, COMMIT, HEADER)
    _need(store.json_object(commit) == dict(schema=SCHEMA+".commit", manifest_sha256=manifest_sha256),
          "COMMIT mismatch")
    decoded, encoded, parts, seen = 0, 0, [], set()
    for index, ref in enumerate(refs):
        _need(type(ref) is dict and set(ref) == {"sha256", "bytes"}
              and type(ref["bytes"]) is int and 0 < ref["bytes"] <= HEADER, "chunk descriptor")
        record = store.read_file(root, _name(index), ref["bytes"])
        _need(len(record) == ref["bytes"] and store.digest(record) == ref["sha256"], "chunk pin")
        row = store.json_object(record)
        _need(set(row) == {"schema", "index", "offset", "blob", "previous_sha256"}
              and row["schema"] == SCHEMA+".chunk" and type(row["index"]) is int and row["index"] == index
              and type(row["offset"]) is int and row["offset"] == index*CHUNK
              and row["previous_sha256"] == (None if index == 0 else refs[index-1]["sha256"]),
              "chunk continuity")
        blob = row["blob"]
        store.validate_ref(blob, "request")
        expected = min(CHUNK, manifest["raw_bytes"]-index*CHUNK)
        _need(0 < expected == blob["raw_bytes"] <= CHUNK and blob["encoded_bytes"]+len(record) <= 4*1024**2,
              "chunk length/packet cap")
        decoded += expected+len(record)
        encoded += blob["encoded_bytes"]+len(record)
        _need(decoded <= CAP and encoded <= CAP, "aggregate cap")
        parts.append(store.get_blob(root/"blobs", blob, "request"))
        seen.add(blob["encoded_sha256"]+".blob")
    overhead = len(raw)+len(intent)+len(commit)
    _need(overhead <= HEADER and decoded == manifest["decoded_bytes"] and encoded == manifest["encoded_bytes"]
          and decoded+overhead <= CAP and encoded+overhead <= CAP, "global byte accounting")
    body = b"".join(parts)
    _need(len(body) == manifest["raw_bytes"] and store.digest(body) == manifest["raw_sha256"], "document whole hash/length")
    value = store.json_object(body)
    _json_keys(value)
    _need(store.json_bytes(value) == body, "canonical JSON document required")
    _need(names == {INTENT, MANIFEST, COMMIT, "blobs"}|{_name(i) for i in range(len(refs))}, "orphan document member")
    _need(_inventory(root/"blobs", blobs=True) == seen|{".campaign164-store.lock"}, "orphan document blob")
    return value
