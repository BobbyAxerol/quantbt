"""Lossless limited-pilot custody and independent, cold spot accounting.

No account or endpoint is imported here. Publication is separate from validation:
call write_packet even on failure, retain its returned manifest hash, then call
read_packet/validate_spot. The shared codec's 4 MiB/256-array limits apply; this
module never trims a buffer to fit. Reserve that full allowance before a call.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import io
import os
from types import SimpleNamespace
import traceback
from uuid import uuid4

import numpy as np

from .. import campaign164_store as store
from ..cold164.packets import decode_arrays
from ..pilot164 import packet as codec

SCHEMA = "quantbt.q121165.limited.full_output.v1"
MANIFEST = "limited-output.json"
INTENT = "limited-output-intent.json"
FAILURE = "limited-output-failure.json"
COMMIT = "limited-output-commit.json"
MAX_BYTES = codec.MAX_RAW
MAX_HEADER = codec.MAX_HEADER
MAX_ARRAYS = 256
RESERVE_BYTES = 2 * MAX_BYTES + 3 * MAX_HEADER


def _need(condition, message):
    store.require(condition, "limited packet: " + message)


def _exception(error):
    if error is None:
        return None
    if isinstance(error, Mapping):
        return dict(error)
    _need(isinstance(error, BaseException), "exception or explicit exception metadata required")
    return dict(module=type(error).__module__, type=type(error).__qualname__,
                message=str(error), args=error.args, traceback="".join(traceback.format_exception(error)),
                attributes=dict(vars(error)))


def _capture(value, arrays, errors, path="result", depth=0, tree_codec=None):
    _need(depth <= 24, "output nesting budget exceeded")
    if tree_codec is not None and tree_codec.handles(path):
        return tree_codec.capture(value, lambda array: codec._capture(array, arrays, depth+1))
    if isinstance(value, Mapping):
        _need(all(type(k) is str and not k.startswith("$") for k in value), "plain string keys required")
        return {k: _capture(v, arrays, errors, path + "." + k, depth + 1, tree_codec) for k, v in value.items()}
    if type(value) in (list, tuple):
        return [_capture(v, arrays, errors, path + "[]", depth + 1, tree_codec) for v in value]
    if type(value) is SimpleNamespace or type(value).__module__.startswith("_quantbt_native"):
        fields = {}
        for name in sorted(n for n in dir(value) if not n.startswith("_")):
            try:
                member = getattr(value, name)
                if callable(member):
                    if name != "risk_summary":
                        continue
                    member = member()
            except Exception as error:
                index = len(errors)
                errors.append(dict(path=path + "." + name, exception=_exception(error)))
                fields[name] = {"$capture_error": index}
                continue
            fields[name] = _capture(member, arrays, errors, path + "." + name, depth + 1, tree_codec)
        _need(fields, "empty output object")
        return {"$object": fields}
    return codec._capture(value, arrays, depth)


def _publish(root, name, raw):
    """Fsync bytes before create-only hard-link publication, then fsync the dir."""
    pending = ".pending-" + uuid4().hex
    store.write_file(root, pending, raw)
    with store.directory(root, create=True) as parent:
        try:
            os.link(pending, name, src_dir_fd=parent, dst_dir_fd=parent, follow_symlinks=False)
            os.fsync(parent)
        finally:
            os.unlink(pending, dir_fd=parent)
            os.fsync(parent)


def admit_output_bound(*, array_bytes=None, array_count=None, archive_bytes=None,
                      expanded_archive_bytes=None, header_bytes=None, encoded_bytes=None,
                      complete_schema=False, reserved_bytes=None, certificate=None, capture_plan=None):
    """Actual-output admission requires verified emitter/codec/error evidence.

    Legacy integer declarations are arithmetic only, never proof of a complete
    schema. The current certificate registry has no actual native emitter, so
    actual source requests remain held even when a synthetic schema fits.
    """
    values = (array_bytes, array_count, archive_bytes, expanded_archive_bytes, header_bytes, encoded_bytes, reserved_bytes)
    known = complete_schema is True and all(type(v) is int and v >= 0 for v in values)
    fits = known and (array_count <= MAX_ARRAYS and array_bytes <= MAX_BYTES
                      and array_bytes <= expanded_archive_bytes <= MAX_BYTES and header_bytes <= MAX_HEADER
                      and encoded_bytes <= MAX_BYTES
                      and archive_bytes + header_bytes <= MAX_BYTES
                      and reserved_bytes >= RESERVE_BYTES)
    evidence = None
    if certificate is not None:
        from .output_bound import guard_output_bound
        evidence = guard_output_bound(certificate)
    wire = None
    if capture_plan is not None:
        from .wire_capture import CapturePlan
        _need(type(capture_plan) is CapturePlan, "typed closed capture plan required")
        wire = capture_plan.preflight()
    return dict(status="REJECT_OUTPUT_BOUND" if evidence is not None
                    and evidence.status == "REJECT_OUTPUT_BOUND" or wire is not None
                    and wire["status"] == "REJECT_OUTPUT_BOUND" else "HOLD_OUTPUT_BOUND",
                complete_output_bound=False, declared_integer_limits_fit=bool(fits),
                certificate_status=None if evidence is None else evidence.status,
                declared_wire_domain=wire,
                actual_source_certified=False, max_packet_bytes=MAX_BYTES,
                max_header_bytes=MAX_HEADER, max_arrays=MAX_ARRAYS,
                required_reserve_bytes=RESERVE_BYTES, native_execution="NOT_AUTHORIZED")


def _encode(result, exception, capture_plan=None, *, proof_kind="synthetic_test", tree_codec=None,
            capture_state=None):
    arrays, errors = {}, []
    if capture_state is not None:
        capture_state.update(arrays=arrays, capture_errors=errors)
    native = None if result is None else result.native
    error = _exception(exception) if tree_codec is None and capture_plan is None else None
    if tree_codec is not None:
        from .wire_capture import closed_exception
        error, partial = closed_exception(exception)
        _need(result is None or partial is None or native is partial, "conflicting partial/native owners")
        native = partial if result is None else native
    native_class = None if native is None else type(native).__module__ + "." + type(native).__qualname__
    history = None if result is None else result.observation_history
    if capture_plan is None:
        root = dict(native=_capture(native, arrays, errors, "native", tree_codec=tree_codec),
                    metadata=_capture(None if result is None else result.metadata, arrays, errors, "metadata"),
                    observation_history=None if history is None else {
                        "$object": dict(buffers=_capture(history.buffers, arrays, errors, "history.buffers"),
                                        header=_capture(history.header, arrays, errors, "history.header"))},
                    exception=_capture(error, arrays, errors, "exception"),
                    capture_errors=_capture(list(errors), arrays, [], "capture_errors"))
        complete = not errors and native is not None
    else:
        from .wire_capture import ClosedCapture
        root, arrays, complete = ClosedCapture(capture_plan, proof_kind=proof_kind).capture(result, exception)
        errors = root["capture_errors"]
        if native is None and exception is not None:
            native = getattr(exception, "quantbt_financial_partial", None)
            native_class = None if native is None else type(native).__module__ + "." + type(native).__qualname__
    if capture_state is not None:
        capture_state["root"] = root
        capture_state["arrays"] = arrays
    from .output_tree import validate_depth
    validate_depth(root)
    header = store.json_bytes(root)
    if capture_state is not None:
        capture_state["header"] = header
    _need(len(header) <= MAX_HEADER, "complete output header exceeds budget")
    specs = {name: dict(dtype=a.dtype.str, shape=list(a.shape),
                       fortran_order=bool(a.flags.f_contiguous and not a.flags.c_contiguous))
             for name, a in arrays.items()}
    payloads = {"header": header}
    if arrays:
        with io.BytesIO() as stream:
            np.savez_compressed(stream, **arrays)
            payloads["arrays"] = stream.getvalue()
        decode_arrays(payloads["arrays"], specs)
    _need(sum(map(len, payloads.values())) <= MAX_BYTES, "full output exceeds budget; no truncation")
    if capture_plan is not None:
        limits = capture_plan.preflight()
        _need(sum(a.nbytes for a in arrays.values()) <= limits["array_bytes"]
              and len(arrays) <= limits["array_count"] and len(header) <= limits["header_bytes"]
              and len(payloads.get("arrays", b"")) <= limits["archive_bytes"], "emission exceeds derived wire bound")
    return payloads, specs, native_class, complete


def write_packet(output, result, *, binding, provenance, exception=None, capture_plan=None, tree_codec=None,
                 failure_custody=False):
    """Seal the writer intent before encoding, then full output before assertions.

    result is the public wrapper (native, metadata, observation_history), or None
    when no result returned. provenance['kind'] is synthetic_test/actual_native.
    Caller must separately persist its financial call intent BEFORE calling the
    engine. This writer never executes it. Capture failure retains intent and a
    small failure receipt, NOT a claim to complete output. Returns the manifest
    plus manifest_sha256; pin that hash before cold readback.
    """
    output = store.absolute(output)
    with store.directory(output.parent, create=True) as parent:
        os.mkdir(output.name, dir_fd=parent)
        os.fsync(parent)
    intent_raw = store.json_bytes(dict(schema=SCHEMA + ".intent", status="CAPTURE_INTENT",
                                      complete_output=False, reserve_bytes=RESERVE_BYTES))
    _need(type(failure_custody) is bool, "explicit failure custody boolean required")
    capture_state = {} if tree_codec is not None or failure_custody else None
    try:
        _publish(output, INTENT, intent_raw)
        _need(isinstance(binding, Mapping) and isinstance(provenance, Mapping), "binding/provenance required")
        _need(provenance.get("kind") in ("synthetic_test", "actual_native"), "explicit proof kind required")
        binding = dict(binding)
        if tree_codec is not None:
            from ..packet_public.frontier_columns import FrontierColumnsV2
            _need(type(tree_codec) is FrontierColumnsV2 and capture_plan is None,
                  "registered opt-in tree codec without conflicting capture plan required")
            _need("frontier_codec_schema" not in binding and "frontier_codec_fingerprint" not in binding,
                  "caller cannot replace tree codec identity")
            binding.update(frontier_codec_schema=tree_codec.schema, frontier_codec_fingerprint=tree_codec.fingerprint)
        if capture_plan is not None:
            _need("closed_capture_schema" not in binding and "closed_capture_sha256" not in binding,
                  "caller cannot substitute closed capture identity")
            if provenance["kind"] == "actual_native":
                _need(binding.get("artifact_sha256") == capture_plan.wheel_sha256
                      and capture_plan.native.class_name == "FinancialReplayOutputCore", "actual artifact/root binding")
            binding.update(closed_capture_schema="quantbt.q121165.closed_capture.v1",
                           closed_capture_sha256=capture_plan.identity)
        payloads, specs, native_class, complete = _encode(result, exception, capture_plan,
            proof_kind=provenance["kind"], tree_codec=tree_codec, capture_state=capture_state)
        if provenance["kind"] == "actual_native" and native_class is not None:
            _need(native_class.startswith("_quantbt_native."), "actual proof requires actual native output")
        refs = store.BlobStore(output / "blobs", max_store_bytes=MAX_BYTES).put_many({
            role: (raw, "gzip+npz" if role == "arrays" else "gzip") for role, raw in payloads.items()})
        manifest = dict(schema=SCHEMA, binding=dict(binding), provenance=dict(provenance),
                        native_class=native_class, arrays=specs, payloads=refs,
                        intent_sha256=store.digest(intent_raw), complete_output=complete)
        manifest_raw = store.json_bytes(manifest)
        _need(len(manifest_raw) <= MAX_HEADER, "complete manifest exceeds budget")
        _publish(output, MANIFEST, manifest_raw)
        if capture_plan is not None or tree_codec is not None:
            _publish(output, COMMIT, store.json_bytes(dict(schema=SCHEMA + ".commit",
                manifest_sha256=store.digest(manifest_raw), intent_sha256=store.digest(intent_raw))))
    except BaseException as error:
        message = str(error).encode("utf-8")
        failure = dict(schema=SCHEMA + ".failure", status="FAIL_WRITER_CAPTURE", complete_output=False,
                       future_admission="HOLD_OUTPUT_BOUND", intent_sha256=store.digest(intent_raw),
                       error_module=type(error).__module__, error_type=type(error).__qualname__,
                       error_message_sha256=store.digest(message), error_message_bytes=len(message))
        if capture_state is not None:
            try:
                from ..packet_public.failure_custody import retain
                failure["failure_custody"] = retain(output, error, capture_state)
            except BaseException as custody_error:
                failure["failure_custody"] = dict(status="UNCERTIFIED_CUSTODY_UNAVAILABLE",
                    error_module=type(custody_error).__module__, error_type=type(custody_error).__qualname__,
                    message=str(custody_error))
        try:
            _publish(output, FAILURE, store.json_bytes(failure))
        except BaseException as receipt_error:
            error.add_note("Writer failure receipt unavailable: " + type(receipt_error).__name__)
        raise
    return dict(manifest, manifest_sha256=store.digest(manifest_raw))


@dataclass(frozen=True)
class ColdPacket:
    manifest_sha256: str
    manifest: dict
    result: SimpleNamespace


def read_packet(output, *, manifest_sha256, tree_codec=None):
    """Verify a caller-pinned manifest and every full payload before decoding."""
    output = store.absolute(output)
    _need(not (output / FAILURE).exists() and not (output / FAILURE).is_symlink(),
          "writer failure receipt prevents successful cold qualification")
    raw = store.read_file(output, MANIFEST, MAX_HEADER)
    _need(store.digest(raw) == manifest_sha256, "manifest hash mismatch")
    manifest = store.json_object(raw)
    _need(set(manifest) == {"schema", "binding", "provenance", "native_class", "arrays", "payloads", "intent_sha256", "complete_output"}
          and manifest["schema"] == SCHEMA and type(manifest["complete_output"]) is bool, "manifest schema mismatch")
    intent_raw = store.read_file(output, INTENT, MAX_HEADER)
    _need(store.digest(intent_raw) == manifest["intent_sha256"], "intent hash mismatch")
    _need(type(manifest["binding"]) is dict and type(manifest["provenance"]) is dict
          and manifest["provenance"].get("kind") in ("synthetic_test", "actual_native"), "invalid provenance")
    uses_tree = "frontier_codec_schema" in manifest["binding"]
    if uses_tree:
        from ..packet_public.frontier_columns import FrontierColumnsV2
        _need(type(tree_codec) is FrontierColumnsV2
              and manifest["binding"]["frontier_codec_schema"] == tree_codec.schema
              and manifest["binding"].get("frontier_codec_fingerprint") == tree_codec.fingerprint,
              "registered tree codec/schema/fingerprint required")
    if "closed_capture_schema" in manifest["binding"] or uses_tree:
        commit = store.json_object(store.read_file(output, COMMIT, MAX_HEADER))
        _need(commit == dict(schema=SCHEMA + ".commit", manifest_sha256=manifest_sha256,
                             intent_sha256=manifest["intent_sha256"]), "closed writer commit seal mismatch")
    specs, refs = manifest["arrays"], manifest["payloads"]
    _need(type(specs) is dict and type(refs) is dict
          and set(refs) == ({"header", "arrays"} if specs else {"header"}), "payload roster mismatch")
    payloads, total = {}, 0
    for role, ref in refs.items():
        store.validate_ref(ref, role)
        total += ref["raw_bytes"]
        _need(total <= MAX_BYTES and ref["encoded_bytes"] <= MAX_BYTES
              and (role != "header" or ref["raw_bytes"] <= MAX_HEADER), "payload budget exceeded")
        payloads[role] = store.get_blob(store.absolute(output) / "blobs", ref, role)
    arrays = decode_arrays(payloads["arrays"], specs) if specs else {}
    root, seen = store.json_object(payloads["header"]), set()
    _need(set(root) == {"native", "metadata", "observation_history", "exception", "capture_errors"}
          and type(root["capture_errors"]) is list
          and manifest["complete_output"] == (not root["capture_errors"] and root["native"] is not None),
          "output schema mismatch")

    def unpack(value, depth=0):
        _need(depth <= 24, "output nesting budget exceeded")
        if type(value) is dict:
            if "$frontier_columns_v2" in value:
                _need(uses_tree, "unregistered tree codec tag")
                return tree_codec.decode(value, lambda ref: unpack(ref, depth+1))
            if "$array" in value:
                name = value["$array"]
                _need(set(value) == {"$array"} and type(name) is str and name in arrays and name not in seen,
                      "unknown/reused array reference")
                seen.add(name)
                return arrays[name]
            if "$object" in value:
                _need(set(value) == {"$object"} and type(value["$object"]) is dict, "invalid object tag")
                return SimpleNamespace(**unpack(value["$object"], depth + 1))
            if "$capture_error" in value:
                index = value["$capture_error"]
                _need(set(value) == {"$capture_error"} and type(index) is int
                      and 0 <= index < len(root["capture_errors"]), "invalid capture error tag")
                return value
            _need(not any(k.startswith("$") for k in value), "unknown output tag")
            return {k: unpack(v, depth + 1) for k, v in value.items()}
        if type(value) is list:
            return [unpack(v, depth + 1) for v in value]
        return value

    result = SimpleNamespace(**unpack(root))
    _need(seen == set(arrays), "orphan output arrays")
    return ColdPacket(manifest_sha256, manifest, result)


def validate_spot(packet, *, units, expected_orders, zero_base_policy="require_explicit"):
    """Compatibility entry point; independent equations live in cold.py."""
    from .cold import validate_spot as validate
    return validate(packet, units=units, expected_orders=expected_orders, zero_base_policy=zero_base_policy)
