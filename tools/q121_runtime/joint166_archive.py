"""Create-only, bounded multi-packet custody; never a financial qualification.

The old four-MiB packet codec is unchanged. One account may span many packets;
every segment, the combined global header/manifest, and aggregate raw storage
have independent finite limits. A failure leaves durable partial custody.
"""
from dataclasses import asdict, dataclass
import hashlib
import io
import math
import os
import re
import stat
import zipfile

import numpy as np

from . import campaign164_store as store
from .cold164.packets import decode_arrays
from .joint166_archive_columns import Capture, unpack_root
from .limited165.packets import ColdPacket, _exception, _publish
from .limited165.output_tree import validate_depth

SCHEMA = "quantbt.q121166.joint.full_output.v1"
INTENT, MANIFEST, COMMIT, FAILURE = "intent.json", "manifest.json", "COMMIT", "failure.json"
FAILURE_INTENT = "failure-intent.json"
HEADER_CAP, PACKET_CAP, ARRAY_CAP = 256*1024, 4*1024**2, 256


def _need(ok, message):
    store.require(ok, "joint archive: " + message)


@dataclass(frozen=True)
class Limits:
    max_raw_bytes: int = 128*1024**2
    max_encoded_bytes: int = 128*1024**2
    max_segments: int = 1024
    chunk_bytes: int = 1024**2

    def validate(self):
        for name, ceiling in (("max_raw_bytes", store.MAX_DECODED),
                              ("max_encoded_bytes", store.MAX_ENCODED),
                              ("max_segments", 1024), ("chunk_bytes", 1024**2)):
            value = getattr(self, name)
            _need(type(value) is int and 0 < value <= ceiling, name + " finite limit")
        return self


def _inventory(root, *, blobs=False):
    with store.directory(root) as parent:
        names = set(os.listdir(parent))
        for name in names:
            info = os.stat(name, dir_fd=parent, follow_symlinks=False)
            _need(stat.S_ISDIR(info.st_mode) if not blobs and name == "blobs"
                  else stat.S_ISREG(info.st_mode), "unsafe archive member")
            if name == ".campaign164-store.lock":
                _need(blobs and info.st_size == 0, "unsafe blob lock")
        return names


def _actual(native_class, provenance):
    _need(type(provenance) is dict and provenance.get("kind") in {"synthetic_test", "actual_native"},
          "explicit provenance kind required")
    if provenance["kind"] == "actual_native":
        _need(native_class == "_quantbt_native.FinancialReplayOutputCore", "exact actual native root required")


def _json_keys(value, depth=0):
    _need(depth <= 24, "binding/provenance nesting cap")
    if type(value) is dict:
        _need(all(type(key) is str for key in value), "binding/provenance string keys required")
        for child in value.values():
            _json_keys(child, depth+1)
    elif type(value) in (list, tuple):
        for child in value:
            _json_keys(child, depth+1)


def _name(index):
    return "segment-" + str(index).zfill(4) + ".json"


def _decode(raw, specs):
    arrays = decode_arrays(raw, specs)
    with zipfile.ZipFile(io.BytesIO(raw)) as source:
        expanded = sum(member.file_size for member in source.infolist())
    return arrays, max(len(raw), expanded)


class _Writer:
    def __init__(self, root, limits, schema=SCHEMA):
        self.root, self.limits, self.schema, self.refs = root, limits, schema, []
        self.raw_bytes, self.encoded_bytes = 0, 0
        self.active_array, self.array_count = None, 0
        self.store = store.BlobStore(root / "blobs", max_store_bytes=limits.max_encoded_bytes)

    def segment(self, header, arrays=None):
        _need(len(self.refs) < self.limits.max_segments, "segment count overflow")
        header_raw = store.json_bytes(header)
        _need(len(header_raw) <= HEADER_CAP, "segment header overflow")
        specs, array_payload = {}, None
        if arrays is not None:
            specs = {"native__chunk": dict(dtype=arrays.dtype.str, shape=list(arrays.shape), fortran_order=False)}
            with io.BytesIO() as stream:
                np.savez_compressed(stream, native__chunk=arrays)
                array_payload = stream.getvalue()
        return self._segment_payload(header, specs, array_payload, header_raw=header_raw)

    def _segment_payload(self, header, specs, array_payload, *, header_raw=None):
        _need(len(self.refs) < self.limits.max_segments, "segment count overflow")
        header_raw = store.json_bytes(header) if header_raw is None else header_raw
        _need(len(header_raw) <= HEADER_CAP, "segment header overflow")
        payloads, expanded = {"header": (header_raw, "gzip")}, 0
        if array_payload is not None:
            payloads["arrays"] = (array_payload, "gzip+npz")
            _, expanded = _decode(array_payload, specs)
        raw_bytes = len(header_raw) + expanded
        _need(raw_bytes <= PACKET_CAP and self.raw_bytes + raw_bytes <= self.limits.max_raw_bytes,
              "packet/aggregate raw byte overflow")
        index = len(self.refs)
        publication = {}
        def admit(refs):
            encoded = sum(ref["encoded_bytes"] for ref in refs.values())
            _need(encoded <= PACKET_CAP and self.encoded_bytes + encoded <= self.limits.max_encoded_bytes,
                  "packet/aggregate encoded byte overflow")
            record = dict(schema=self.schema + ".segment", index=index, arrays=specs, payloads=refs,
                          previous_sha256=None if index == 0 else self.refs[-1]["sha256"])
            raw = store.json_bytes(record)
            _need(len(raw) + len(header_raw) <= HEADER_CAP, "segment record/header overflow")
            _need(raw_bytes + len(raw) <= PACKET_CAP and encoded + len(raw) <= PACKET_CAP
                  and self.raw_bytes + raw_bytes + len(raw) <= self.limits.max_raw_bytes
                  and self.encoded_bytes + encoded + len(raw) <= self.limits.max_encoded_bytes,
                  "packet/aggregate record byte overflow")
            publication.update(refs=refs, raw=raw, encoded=encoded)
        actual = self.store.put_many(payloads, admit=admit)
        _need(actual == publication["refs"], "blob publication differs from admitted encoding")
        raw, encoded = publication["raw"], publication["encoded"]
        _publish(self.root, _name(index), raw)
        self.refs.append(dict(sha256=store.digest(raw), bytes=len(raw)))
        self.raw_bytes += raw_bytes + len(raw)
        self.encoded_bytes += encoded + len(raw)
        return index

    def array(self, value):
        _need(type(value) is np.ndarray and not np.ma.isMaskedArray(value)
              and value.dtype.kind in "biuf" and not value.dtype.hasobject and value.ndim <= 8,
              "unmasked primitive array required")
        _need(self.array_count < ARRAY_CAP*self.limits.max_segments, "array logical count budget")
        _need(value.nbytes <= self.limits.max_raw_bytes
              and all(d <= self.limits.max_raw_bytes for d in value.shape), "array shape/raw budget")
        _need(value.dtype.itemsize <= self.limits.chunk_bytes, "chunk smaller than scalar")
        order = "F" if value.flags.f_contiguous and not value.flags.c_contiguous else "C"
        flat, refs, digest = value.ravel(order=order), [], hashlib.sha256()
        self.active_array = dict(array_id=self.array_count, dtype=value.dtype.str, shape=list(value.shape),
                                 fortran_order=order == "F", raw_bytes=value.nbytes, segments=refs)
        self.array_count += 1
        step = self.limits.chunk_bytes // value.dtype.itemsize
        for start in range(0, value.size, step):
            chunk = flat[start:start+step]
            raw = chunk.tobytes()
            digest.update(raw)
            refs.append(self.segment(dict(schema=self.schema + ".array", offset=start, raw_sha256=store.digest(raw)), chunk))
        result = {"$joint_array": dict(self.active_array, sha256=digest.hexdigest())}
        self.active_array = None
        return result


def _failure(root, writer, capture, error, exception):
    """Available segments stay durable even when a complete tree cannot fit."""
    schema = writer.schema
    marker = dict(schema=schema + ".failure_intent", complete_output=False,
        financial_qualification="UNCERTIFIED", custody_status="PARTIAL_CAPTURE_OWNER_REQUIRED",
        published_segment_count=len(writer.refs), error_type=type(error).__module__ + "." + type(error).__qualname__)
    pending = getattr(writer, "pending_custody", None)
    if pending is not None:
        marker["pending_custody"] = pending()
    _publish(root, FAILURE_INTENT, store.json_bytes(marker))
    try:
        failure = dict(marker, published_segments=writer.refs, active_array=writer.active_array,
            partial_root={} if capture is None else capture.partial_root,
            exception=_exception(error), supplied_exception=_exception(exception),
            capture_errors=[] if capture is None else capture.errors)
        raw = store.json_bytes(failure)
        if len(raw) > HEADER_CAP:
            partial = store.json_bytes(failure.pop("partial_root"))
            failure["partial_root_status"] = "UNAVAILABLE_METADATA_OVERFLOW_OWNER_REQUIRED"
            if writer.active_array is None and len(partial) <= writer.limits.max_raw_bytes - writer.raw_bytes:
                try:
                    failure["partial_root_archive"] = writer.array(np.frombuffer(partial, dtype="uint8"))
                    failure["partial_root_status"] = "RETAINED_IN_BOUNDED_SEGMENTS_UNCERTIFIED"
                    failure["array_count"] = writer.array_count
                except BaseException as spill_error:
                    failure["partial_root_spill_error"] = type(spill_error).__name__
            raw = store.json_bytes(failure)
        _need(len(raw) <= HEADER_CAP, "failure metadata overflow; original owner required")
        _publish(root, FAILURE, raw)
    except BaseException as custody_error:
        minimal = dict(schema=schema + ".failure", complete_output=False,
            financial_qualification="UNCERTIFIED", custody_status="PARTIAL_CAPTURE_OWNER_REQUIRED",
            error_type=type(error).__module__ + "." + type(error).__qualname__,
            error_message_status="UNAVAILABLE_SERIALIZATION_ERROR_OWNER_REQUIRED",
            published_segment_count=len(writer.refs), metadata_error_type=type(custody_error).__name__)
        _publish(root, FAILURE, store.json_bytes(minimal))


def write_output(root, result, *, binding, provenance, exception=None, limits=Limits()):
    """Persist the explicit legacy V1 archive; never auto-upgrade the schema."""
    return _write_output(root, result, binding=binding, provenance=provenance,
                         exception=exception, limits=limits, schema=SCHEMA, limits_type=Limits)


def _write_output(root, result, *, binding, provenance, exception, limits, schema, limits_type,
                  encode_tree=None, writer_type=_Writer, provenance_validator=_actual, capture_type=Capture):
    """Persist all outputs before caller assertions; no engine call or finance PASS.

    Caller separately seals the account intent before executing finance. A
    supplied exception/getter failure is archived but explicitly uncertified.
    Writer overflow raises after retaining its intent, published segments and
    failure receipt; the caller must keep the original owner until reconciliation.
    """
    _need(type(limits) is limits_type, "typed limits required")
    limits.validate()
    root = store.absolute(root)
    with store.directory(root.parent, create=True) as parent:
        os.mkdir(root.name, dir_fd=parent)
        os.fsync(parent)
    writer, capture = writer_type(root, limits, schema), None
    try:
        _need(type(binding) is dict and type(provenance) is dict, "binding/provenance dictionaries required")
        _json_keys(binding)
        _json_keys(provenance)
        intent = store.json_bytes(dict(schema=schema + ".intent", state="CAPTURE_INTENT",
            limits=asdict(limits), binding=binding, provenance=provenance, financial_qualification="NOT_PERFORMED"))
        _need(len(intent) <= HEADER_CAP, "bounded binding/intent required")
        sealed = store.json_object(intent)
        binding, provenance = sealed["binding"], sealed["provenance"]
        _publish(root, INTENT, intent)
        native = None if result is None else result.native
        native_class = None if native is None else type(native).__module__ + "." + type(native).__qualname__
        provenance_validator(native_class, provenance)
        capture = capture_type(writer.array)
        tree = capture.root(result, exception)
        validate_depth(tree)
        tree_raw = store.json_bytes(tree)
        complete = native is not None and not capture.errors
        stored_tree = tree if encode_tree is None else encode_tree(writer, tree_raw)
        root_raw = tree_raw if encode_tree is None else store.json_bytes(stored_tree)
        root_segment = writer.segment(stored_tree)
        manifest = dict(schema=schema, state="SEALED", binding=binding, provenance=provenance,
            native_class=native_class, limits=asdict(limits), segments=writer.refs, root_segment=root_segment,
            array_count=writer.array_count,
            raw_bytes=writer.raw_bytes, encoded_bytes=writer.encoded_bytes, capture_complete=complete,
            complete_output=complete and exception is None, financial_qualification="NOT_PERFORMED",
            intent_sha256=store.digest(intent))
        raw = store.json_bytes(manifest)
        sha = store.digest(raw)
        commit = store.json_bytes(dict(schema=schema + ".commit", manifest_sha256=sha))
        global_bytes = len(raw) + len(intent) + len(commit)
        _need(global_bytes + len(root_raw) + writer.refs[root_segment]["bytes"] <= HEADER_CAP,
              "global header/manifest/intent overflow")
        _need(writer.raw_bytes + global_bytes <= limits.max_raw_bytes
              and writer.encoded_bytes + global_bytes <= limits.max_encoded_bytes, "aggregate global byte overflow")
        _publish(root, MANIFEST, raw)
        _publish(root, COMMIT, commit)
    except BaseException as error:
        try:
            _failure(root, writer, capture, error, exception)
        except BaseException as custody_error:
            error.add_note("Archive failure metadata unavailable: " + type(custody_error).__name__)
        raise
    return dict(manifest, manifest_sha256=sha)


class _Reader:
    def __init__(self, root, manifest, limits, schema=SCHEMA):
        self.root, self.manifest, self.limits = root, manifest, limits
        self.schema = schema
        self.raw_bytes, self.encoded_bytes, self.seen = 0, 0, set()
        self.blobs, self.array_ids = set(), set()

    def segment(self, index):
        refs = self.manifest["segments"]
        _need(type(index) is int and 0 <= index < len(refs) and index not in self.seen,
              "missing/reused segment reference")
        ref = refs[index]
        _need(type(ref) is dict and set(ref) == {"sha256", "bytes"}
              and type(ref["bytes"]) is int and 0 < ref["bytes"] <= HEADER_CAP, "segment reference schema")
        raw = store.read_file(self.root, _name(index), ref["bytes"])
        _need(len(raw) == ref["bytes"] and store.digest(raw) == ref["sha256"], "segment manifest hash/length")
        item = store.json_object(raw)
        _need(set(item) == {"schema", "index", "arrays", "payloads", "previous_sha256"}
              and item["schema"] == self.schema + ".segment" and type(item["index"]) is int
              and item["index"] == index and item["previous_sha256"] ==
              (None if index == 0 else refs[index-1]["sha256"]), "segment chain/schema")
        specs, blobs = item["arrays"], item["payloads"]
        _need(type(specs) is dict and len(specs) <= ARRAY_CAP and type(blobs) is dict
              and set(blobs) == ({"header", "arrays"} if specs else {"header"}), "segment payload roster")
        raw_total, encoded_total, payloads = 0, 0, {}
        for role, blob in blobs.items():
            store.validate_ref(blob, role)
            raw_total += blob["raw_bytes"]
            encoded_total += blob["encoded_bytes"]
            _need(raw_total <= PACKET_CAP and encoded_total <= PACKET_CAP
                  and (role != "header" or blob["raw_bytes"] <= HEADER_CAP), "segment byte cap")
            _need(self.raw_bytes + raw_total <= self.limits.max_raw_bytes
                  and self.encoded_bytes + encoded_total <= self.limits.max_encoded_bytes, "aggregate byte cap")
            payloads[role] = store.get_blob(self.root / "blobs", blob, role)
            self.blobs.add(blob["encoded_sha256"] + ".blob")
        header = store.json_object(payloads["header"])
        arrays, expanded = _decode(payloads["arrays"], specs) if specs else ({}, 0)
        raw_total = len(payloads["header"]) + expanded
        _need(raw_total + len(raw) <= PACKET_CAP and encoded_total + len(raw) <= PACKET_CAP
              and self.raw_bytes + raw_total + len(raw) <= self.limits.max_raw_bytes
              and self.encoded_bytes + encoded_total + len(raw) <= self.limits.max_encoded_bytes,
              "aggregate record byte cap")
        self.raw_bytes += raw_total + len(raw)
        self.encoded_bytes += encoded_total + len(raw)
        self.seen.add(index)
        _need(len(payloads["header"]) + len(raw) <= HEADER_CAP, "segment combined header cap")
        return header, arrays, len(payloads["header"])

    def array(self, tag):
        _need(type(tag) is dict and set(tag) == {"$joint_array"}, "array tag")
        spec = tag["$joint_array"]
        _need(type(spec) is dict and set(spec) == {"array_id", "dtype", "shape", "fortran_order", "raw_bytes", "sha256", "segments"},
              "array descriptor")
        array_id = spec["array_id"]
        _need(type(array_id) is int and 0 <= array_id < self.manifest["array_count"]
              and array_id not in self.array_ids, "unknown/reused array reference")
        self.array_ids.add(array_id)
        _need(type(spec["dtype"]) is str, "array dtype")
        dtype, shape = np.dtype(spec["dtype"]), spec["shape"]
        _need(dtype.str == spec["dtype"] and dtype.kind in "biuf" and not dtype.hasobject
              and type(shape) is list and len(shape) <= 8 and all(type(d) is int and 0 <= d <= self.limits.max_raw_bytes for d in shape)
              and type(spec["fortran_order"]) is bool, "array dtype/shape/order")
        size = math.prod(shape)
        _need(type(spec["raw_bytes"]) is int and size*dtype.itemsize == spec["raw_bytes"]
              and 0 <= spec["raw_bytes"] <= self.limits.max_raw_bytes
              and type(spec["segments"]) is list, "array raw cap")
        parts, offset = [], 0
        for index in spec["segments"]:
            header, arrays, _ = self.segment(index)
            _need(set(header) == {"schema", "offset", "raw_sha256"}
                  and header["schema"] == self.schema + ".array" and type(header["offset"]) is int
                  and header["offset"] == offset and set(arrays) == {"native__chunk"}, "array segment continuity")
            chunk = arrays["native__chunk"]
            raw = chunk.tobytes()
            _need(chunk.dtype == dtype and chunk.ndim == 1 and 0 < chunk.nbytes <= self.limits.chunk_bytes
                  and store.digest(raw) == header["raw_sha256"], "array chunk dtype/size/hash")
            parts.append(raw)
            offset += chunk.size
            _need(offset <= size, "array segment overrun")
        raw = b"".join(parts)
        _need(offset == size and store.digest(raw) == spec["sha256"], "array bytes/shape/hash mismatch")
        return np.frombuffer(raw, dtype=dtype).reshape(shape, order="F" if spec["fortran_order"] else "C")

    def finish(self):
        """Specialized layouts may require a finer physical-field census."""


def read_output(root, *, manifest_sha256):
    """Read V1 only; opt-in storage dialects have their own explicit entry."""
    return _read_output(root, manifest_sha256=manifest_sha256, schema=SCHEMA, limits_type=Limits)


def _read_output(root, *, manifest_sha256, schema, limits_type, decode_tree=None, reader_type=_Reader,
                 provenance_validator=_actual):
    """Reconstruct all fields without native imports; no financial PASS implied."""
    root = store.absolute(root)
    _need(type(manifest_sha256) is str and re.fullmatch(r"[0-9a-f]{64}", manifest_sha256), "manifest pin required")
    names = _inventory(root)
    _need(not {FAILURE, FAILURE_INTENT} & names, "writer failure prevents qualification")
    raw = store.read_file(root, MANIFEST, HEADER_CAP)
    _need(store.digest(raw) == manifest_sha256, "manifest hash mismatch")
    manifest = store.json_object(raw)
    keys = {"schema", "state", "binding", "provenance", "native_class", "limits", "segments", "root_segment", "array_count",
            "raw_bytes", "encoded_bytes", "capture_complete", "complete_output", "financial_qualification", "intent_sha256"}
    _need(set(manifest) == keys and manifest["schema"] == schema and manifest["state"] == "SEALED"
          and type(manifest["binding"]) is dict and manifest["financial_qualification"] == "NOT_PERFORMED",
          "manifest schema/state")
    _need((manifest["native_class"] is None or type(manifest["native_class"]) is str)
          and type(manifest["raw_bytes"]) is int and type(manifest["encoded_bytes"]) is int,
          "manifest native class/byte types")
    _need(type(manifest["limits"]) is dict and set(manifest["limits"]) == set(asdict(limits_type())), "limits schema")
    limits = limits_type(**manifest["limits"]).validate()
    refs = manifest["segments"]
    _need(type(refs) is list and 0 < len(refs) <= limits.max_segments
          and type(manifest["root_segment"]) is int and manifest["root_segment"] == len(refs)-1
          and type(manifest["array_count"]) is int and 0 <= manifest["array_count"] <= ARRAY_CAP*limits.max_segments,
          "segment roster/root/array count")
    provenance_validator(manifest["native_class"], manifest["provenance"])
    _json_keys(manifest["binding"])
    _json_keys(manifest["provenance"])
    intent_raw = store.read_file(root, INTENT, HEADER_CAP)
    _need(store.digest(intent_raw) == manifest["intent_sha256"], "intent hash mismatch")
    intent = store.json_object(intent_raw)
    _need(intent_raw == store.json_bytes(dict(schema=schema + ".intent", state="CAPTURE_INTENT", limits=manifest["limits"],
          binding=manifest["binding"], provenance=manifest["provenance"], financial_qualification="NOT_PERFORMED")), "intent binding")
    commit_raw = store.read_file(root, COMMIT, HEADER_CAP)
    _need(store.json_object(commit_raw) ==
          dict(schema=schema + ".commit", manifest_sha256=manifest_sha256), "missing/mismatched COMMIT")
    reader = reader_type(root, manifest, limits, schema)
    tree, arrays, header_bytes = reader.segment(manifest["root_segment"])
    global_bytes = len(raw) + len(intent_raw) + len(commit_raw)
    _need(not arrays and global_bytes + header_bytes + refs[manifest["root_segment"]]["bytes"] <= HEADER_CAP,
          "global header/manifest/intent cap")
    if decode_tree is not None:
        tree = decode_tree(reader, tree)
    if manifest["provenance"]["kind"] == "actual_native":
        _need(type(tree.get("native")) is dict and set(tree["native"]) == {"$object"},
              "actual native object tree required")
    validate_depth(tree)
    result = unpack_root(tree, reader.array)
    reader.finish()
    _need((result.native is None) == (manifest["native_class"] is None), "native class presence mismatch")
    complete = result.native is not None and not result.capture_errors
    _need(type(manifest["capture_complete"]) is bool and manifest["capture_complete"] == complete
          and type(manifest["complete_output"]) is bool
          and manifest["complete_output"] == (complete and result.exception is None), "capture status mismatch")
    _need(reader.seen == set(range(len(refs))) and reader.array_ids == set(range(manifest["array_count"]))
          and reader.raw_bytes == manifest["raw_bytes"]
          and reader.encoded_bytes == manifest["encoded_bytes"], "orphan segment/aggregate mismatch")
    _need(names == {INTENT, MANIFEST, COMMIT, "blobs"} | {_name(i) for i in range(len(refs))}, "orphan archive member")
    _need(_inventory(root / "blobs", blobs=True) == reader.blobs | {".campaign164-store.lock"}, "orphan blob member")
    _need(reader.raw_bytes + global_bytes <= limits.max_raw_bytes
          and reader.encoded_bytes + global_bytes <= limits.max_encoded_bytes, "aggregate global byte cap")
    return ColdPacket(manifest_sha256, manifest, result)
