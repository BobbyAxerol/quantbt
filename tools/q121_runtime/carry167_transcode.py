"""Cold complete-packet conversion; no engine, metrics, selection or native IO."""
import hashlib
import json
from pathlib import Path
import struct
import time
from types import SimpleNamespace

import numpy as np

from . import campaign164_store as store
from . import joint166_archive as base
from . import joint166_archive_v2 as source_codec
from . import carry167_packed_archive as target_codec


def tree_identity(value):
    """Fingerprint every field and raw numeric bit; reject mutable array bases."""
    census = dict(arrays=0, array_bytes=0, scalars=0, objects=0)
    def walk(item, depth=0):
        base._need(depth <= 32, "cold comparison depth")
        if type(item) is np.ndarray:
            base._need(not item.dtype.hasobject and not item.flags.writeable, "immutable primitive cold array required")
            owner = item
            while isinstance(owner, np.ndarray) and owner.base is not None:
                base._need(not owner.flags.writeable, "mutable cold array base")
                owner = owner.base
            base._need(type(owner) is bytes, "sealed byte-backed cold array required")
            order = "F" if item.flags.f_contiguous and not item.flags.c_contiguous else "C"
            raw = item.tobytes(order=order)
            census["arrays"] += 1
            census["array_bytes"] += len(raw)
            return ["array", item.dtype.str, list(item.shape), order, store.digest(raw)]
        if type(item) is SimpleNamespace:
            census["objects"] += 1
            return ["object", [[key, walk(v, depth + 1)] for key, v in sorted(vars(item).items())]]
        if type(item) is dict:
            base._need(all(type(key) is str for key in item), "cold tree string keys required")
            return ["dict", [[key, walk(v, depth + 1)] for key, v in sorted(item.items())]]
        if type(item) in (tuple, list):
            return [type(item).__name__, [walk(v, depth + 1) for v in item]]
        census["scalars"] += 1
        if type(item) is float: return ["float64", struct.pack("<d", item).hex()]
        if item is None or type(item) in (str, bool, int): return [type(item).__name__, item]
        raise TypeError("unsupported cold comparison type: " + type(item).__name__)
    tree = walk(value)
    return dict(sha256=hashlib.sha256(json.dumps(tree, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest(), **census)


def footprint(root):
    root = Path(root)
    paths = [root, *root.rglob("*")]
    base._need(all(not p.is_symlink() for p in paths), "cold footprint cannot follow symlinks")
    return dict(allocated_bytes=sum(p.stat().st_blocks * 512 for p in paths),
        logical_bytes=sum(p.stat().st_size for p in paths if p.is_file()),
        files=sum(p.is_file() for p in paths), directories=sum(p.is_dir() for p in paths))


def transcode(source, target, *, manifest_sha256, binding, limits=target_codec.Limits()):
    """Save converted packet and comparison before asserting equality."""
    source, target = store.absolute(source), store.absolute(target)
    base._need(source != target and not target.is_relative_to(source) and not source.is_relative_to(target),
        "distinct nonnested cold source and target required")
    phases, started = {}, time.monotonic()
    cold = source_codec.read_output(source, manifest_sha256=manifest_sha256)
    phases["source_read_seconds"] = time.monotonic() - started
    base._need(cold.manifest["complete_output"] is True and cold.manifest["capture_complete"] is True
        and cold.result.native is not None and not cold.result.capture_errors and cold.result.exception is None,
        "only complete retained packets admitted")
    provenance = dict(kind="retained_packet", source_root=str(source), source_schema=cold.manifest["schema"],
        source_manifest_sha256=manifest_sha256, source_native_class=cold.manifest["native_class"])
    started = time.monotonic()
    manifest = target_codec.write_output(target, cold.result, binding=binding, provenance=provenance, limits=limits)
    phases["packed_write_seconds"] = time.monotonic() - started
    started = time.monotonic()
    restored = target_codec.read_output(target, manifest_sha256=manifest["manifest_sha256"])
    phases["packed_read_seconds"] = time.monotonic() - started
    started = time.monotonic()
    before, after = tree_identity(cold.result), tree_identity(restored.result)
    phases["comparison_seconds"] = time.monotonic() - started
    value = dict(schema="quantbt.q121167.retained_transcode.v1",
        status="PASS_FULL_CAPTURE_TREE_EQUAL" if before == after else "FAIL_RETAINED_TREE_MISMATCH",
        original_manifest_sha256=manifest_sha256, packed_manifest_sha256=manifest["manifest_sha256"],
        original_provenance=cold.manifest["provenance"], source=str(source), target=str(target),
        before=before, after=after, phases=phases, source_storage=footprint(source), packed_storage=footprint(target),
        source_encoded_bytes=cold.manifest["encoded_bytes"], packed_encoded_bytes=manifest["encoded_bytes"],
        source_segments=len(cold.manifest["segments"]), packed_segments=len(manifest["segments"]),
        new_native_accounts=0, new_optimizer_proposals=0, financial_qualification="NOT_PERFORMED_BY_TRANSCODE")
    raw = store.json_bytes(value)
    base._need(len(raw) <= base.HEADER_CAP, "bounded cold comparison sidecar required")
    store.write_file(target.parent, target.name + "-comparison.json", raw)
    base._need(before == after, "retained transcode field/bit/ownership mismatch")
    return value
