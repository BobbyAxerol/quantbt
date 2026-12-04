"""Cold immutable-array overlap inventory; never an account or storage writer."""
from hashlib import sha256
from types import MappingProxyType, SimpleNamespace

import numpy as np


def _need(ok, reason):
    if not ok: raise ValueError("retained overlap: " + reason)


def arrays(value, *, max_nodes=100000, max_raw_bytes=256 * 1024**2):
    _need(type(max_nodes) is int and max_nodes > 0 and type(max_raw_bytes) is int and max_raw_bytes > 0,
        "positive finite inventory limits required")
    result, nodes, raw_bytes = [], 0, 0
    def walk(item, path, depth):
        nonlocal nodes, raw_bytes
        nodes += 1
        _need(depth <= 32 and nodes <= max_nodes, "tree node/depth budget")
        if type(item) is np.ndarray:
            _need(not item.dtype.hasobject and item.dtype.fields is None and item.dtype.subdtype is None
                and item.dtype.metadata is None, "primitive non-object dtype required")
            owner = item
            while isinstance(owner, np.ndarray):
                _need(not owner.flags.writeable, "mutable array owner")
                if owner.base is None: break
                owner = owner.base
            _need(type(owner) is bytes, "sealed immutable byte owner required")
            raw_bytes += item.nbytes
            _need(raw_bytes <= max_raw_bytes, "array raw byte budget")
            result.append(dict(path=list(path), dtype=item.dtype.str, shape=list(item.shape),
                raw_bytes=item.nbytes, sha256=sha256(item.tobytes(order="C")).hexdigest(), immutable_byte_owner=True))
        elif type(item) in (dict, MappingProxyType) or type(item) is SimpleNamespace:
            items = vars(item) if type(item) is SimpleNamespace else item
            _need(all(type(key) is str for key in items), "string tree field names required")
            for key in sorted(items): walk(items[key], (*path, key), depth + 1)
        elif type(item) in (tuple, list):
            for index, child in enumerate(item): walk(child, (*path, index), depth + 1)
        else:
            _need(item is None or type(item) in (str, bool, int, float, bytes),
                "unknown cold tree object: " + type(item).__module__ + "." + type(item).__qualname__)
    walk(value, (), 0)
    return result


def compare(native, wrapper):
    left, right = arrays(native), arrays(wrapper)
    exact, flat = {}, {}
    for row in left:
        key = (row["dtype"], row["raw_bytes"], row["sha256"])
        flat.setdefault(key, []).append(row)
        exact.setdefault((*key, tuple(row["shape"])), []).append(row)
    matched, reshape, distinct = 0, 0, {}
    records = []
    for row in right:
        key = (row["dtype"], row["raw_bytes"], row["sha256"])
        same, reinterpreted = exact.get((*key, tuple(row["shape"])), ()), flat.get(key, ())
        if same:
            matched += row["raw_bytes"]
            distinct[key] = row["raw_bytes"]
        elif reinterpreted:
            reshape += row["raw_bytes"]
        records.append(dict(**row, exact_native_path=None if not same else same[0]["path"],
            exact_native_candidates=len(same),
            flat_native_path=None if not reinterpreted else reinterpreted[0]["path"],
            flat_native_candidates=len(reinterpreted), reshape_required=bool(reinterpreted and not same)))
    return dict(schema="quantbt.q121167.retained_array_overlap.v1", status="COMPLETE_COLD_ARRAY_INVENTORY",
        native_arrays=len(left), native_logical_array_bytes=sum(r["raw_bytes"] for r in left),
        wrapper_arrays=len(right), wrapper_logical_array_bytes=sum(r["raw_bytes"] for r in right),
        exact_matched_arrays=sum(bool(r["exact_native_candidates"]) for r in records),
        empty_exact_matches=sum(r["raw_bytes"] == 0 and bool(r["exact_native_candidates"]) for r in records),
        exact_matched_logical_bytes=matched, distinct_exact_native_bytes=sum(distinct.values()),
        reshape_only_logical_bytes=reshape, native_fields=left, wrapper_fields=records,
        compressed_savings="NOT_MEASURED", reclaimed_bytes=0,
        reference_codec_qualified=False, full_study_admitted=False, new_native_accounts=0)


def analyze(case):
    from . import campaign164_store as store
    from . import carry167_packed_archive as packed
    from .carry167_study_archive import Limits, Objects, _binding
    from .carry167_score_supplement import decode
    case = store.absolute(case)
    result = store.json_object(store.read_file(case, "result.json", 256 * 1024))
    _need(result["status"] == "PASS_ONE_NEW_LIVE_WRITER_CONTROL" and result["native_invocations"] == 1,
        "one prior qualified original live writer account required")
    root = case / "archive"
    manifest_raw = store.read_file(root, "manifest.json", 256 * 1024)
    _need(store.digest(manifest_raw) == result["archive"]["manifest_sha256"], "original archive manifest differs")
    commit = store.json_object(store.read_file(root, "COMMIT", 256 * 1024))
    _need(commit["manifest_sha256"] == store.digest(manifest_raw), "original archive COMMIT differs")
    records = [store.json_object(store.read_file(root, f"record-{n:06d}.json", 256 * 1024)) for n in (3, 5, 7)]
    _need([r["kind"] for r in records] == ["account_intent", "native_packet", "supplement"]
        and all(r["payload"]["account"] == 0 for r in records), "original same-account journal bindings required")
    packet_ref = records[1]["payload"]
    _need(packet_ref["path"] == str(root / "native-000000"), "exact original native path required")
    packet = packed.read_output(packet_ref["path"], manifest_sha256=packet_ref["manifest_sha256"])
    _need(packet.manifest["complete_output"] and packet.manifest["capture_complete"]
        and packet.manifest["provenance"]["kind"] == "actual_native"
        and not packet.result.capture_errors and packet.result.exception is None
        and _binding(packet.manifest["binding"]) == records[0]["payload"]["native_binding_sha256"],
        "complete actual original native/account binding required")
    intent = store.json_object(store.read_file(root, "intent.json", 256 * 1024))
    limits = Limits(**intent["limits"])
    wrapper = decode(Objects(root / "objects", limits).get(records[2]["payload"]["object"]))
    inventory = compare(packet.result.native, wrapper)
    inventory.update(original_archive_manifest_sha256=store.digest(manifest_raw),
        original_native_manifest_sha256=packet_ref["manifest_sha256"],
        original_supplement_sha256=records[2]["payload"]["object"]["sha256"],
        financial_qualification="EXISTING_PILOT_ONLY_NOT_REEXECUTED", field_savings="LOGICAL_OVERLAP_NOT_ENCODED_SAVINGS")
    return inventory
