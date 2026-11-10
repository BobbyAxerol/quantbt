"""Lossless numeric/getter transport; cold decoding never imports native code."""
from collections.abc import Mapping
import io
from types import SimpleNamespace

import numpy as np

from ..campaign164_store import BlobStore, json_bytes, json_object, read_file, write_file
from ..cold164.packets import decode_arrays

SCHEMA = "quantbt.q121164.u04_u07.full_output.v1"
MAX_RAW = 4 * 1024**2
MAX_HEADER = 256 * 1024


def _capture(value, arrays, depth=0):
    if depth > 24:
        raise ValueError("output nesting budget exceeded")
    if isinstance(value, np.ndarray):
        if np.ma.isMaskedArray(value) or value.dtype.kind not in "biuf":
            raise ValueError("unmasked primitive numeric output required")
        if len(arrays) >= 256 or sum(a.nbytes for a in arrays.values()) + value.nbytes > MAX_RAW:
            raise ValueError("full output array budget exceeded")
        name = "native__a" + str(len(arrays)).zfill(4)
        arrays[name] = value
        return {"$array": name}
    if value is None or type(value) in (str, int, float, bool):
        return value
    if isinstance(value, Mapping):
        if any(type(k) is not str or k.startswith("$") for k in value):
            raise ValueError("plain string output keys required")
        return {k: _capture(v, arrays, depth + 1) for k, v in value.items()}
    if type(value) in (list, tuple):
        return [_capture(v, arrays, depth + 1) for v in value]
    if not (type(value).__module__.startswith("_quantbt_native") or type(value) is SimpleNamespace):
        raise TypeError("unregistered native output object: " + type(value).__name__)
    fields = {}
    for key in sorted(n for n in dir(value) if not n.startswith("_")):
        member = getattr(value, key)
        if not callable(member):
            fields[key] = _capture(member, arrays, depth + 1)
    if hasattr(value, "risk_summary") and callable(value.risk_summary):
        fields["risk_summary"] = _capture(value.risk_summary(), arrays, depth + 1)
    if not fields:
        raise ValueError("empty output object cannot establish custody")
    return {"$object": fields}


def encode(result):
    arrays = {}
    history = result.observation_history
    root = dict(native=_capture(result.native, arrays), metadata=_capture(result.metadata, arrays),
        observation_history=None if history is None else {"$object": {
            "buffers": _capture(history.buffers, arrays), "header": _capture(history.header, arrays)}})
    header = json_bytes(root)
    if len(header) > MAX_HEADER or not arrays:
        raise ValueError("complete bounded header and numeric outputs required")
    specs = {n: dict(dtype=a.dtype.str, shape=list(a.shape),
        fortran_order=bool(a.flags.f_contiguous and not a.flags.c_contiguous)) for n, a in arrays.items()}
    with io.BytesIO() as stream:
        np.savez_compressed(stream, **arrays)
        raw = stream.getvalue()
    if len(raw) + len(header) > MAX_RAW:
        raise ValueError("full lossless packet exceeds admitted size")
    decode_arrays(raw, specs)
    return raw, header, specs


def write_packet(output, result, *, store_root, binding, emergency_root=None):
    raw, header, specs = encode(result)
    try:
        refs = BlobStore(store_root, max_store_bytes=2 * 1024**2).put_many({
            "arrays": (raw, "gzip+npz"), "header": (header, "gzip")})
    except BaseException:
        if emergency_root is not None:
            write_file(emergency_root, "full-arrays.npz", raw)
            write_file(emergency_root, "full-header.json", header)
            write_file(emergency_root, "binding.json", json_bytes(dict(binding=binding, arrays=specs)))
        raise
    manifest = dict(schema=SCHEMA, binding=binding, blobs=refs, arrays=specs)
    write_file(output, "full-output.json", json_bytes(manifest))
    return manifest


def read_packet(output, *, store_root, binding):
    manifest = json_object(read_file(output, "full-output.json", MAX_HEADER))
    if (set(manifest) != {"schema", "binding", "blobs", "arrays"} or manifest["schema"] != SCHEMA
            or manifest["binding"] != binding or set(manifest["blobs"]) != {"arrays", "header"}):
        raise ValueError("output schema or sealed request binding differs")
    refs = manifest["blobs"]
    if refs["header"]["raw_bytes"] > MAX_HEADER or sum(r["raw_bytes"] for r in refs.values()) > MAX_RAW:
        raise ValueError("cold payload budget exceeded")
    store = BlobStore(store_root)
    arrays = decode_arrays(store.get(refs["arrays"]), manifest["arrays"])
    root = json_object(store.get(refs["header"]))
    if set(root) != {"native", "metadata", "observation_history"}:
        raise ValueError("full public result roster required")
    seen = set()

    def unpack(v, depth=0):
        if depth > 24:
            raise ValueError("cold output nesting budget exceeded")
        if type(v) is dict:
            if "$array" in v:
                if set(v) != {"$array"} or v["$array"] not in arrays or v["$array"] in seen:
                    raise ValueError("unknown or reused array reference")
                seen.add(v["$array"])
                return arrays[v["$array"]]
            if "$object" in v:
                if set(v) != {"$object"} or type(v["$object"]) is not dict:
                    raise ValueError("invalid object output")
                return SimpleNamespace(**unpack(v["$object"], depth + 1))
            if any(k.startswith("$") for k in v):
                raise ValueError("unknown tagged output")
            return {k: unpack(x, depth + 1) for k, x in v.items()}
        if type(v) is list:
            return [unpack(x, depth + 1) for x in v]
        return v

    result = SimpleNamespace(**unpack(root))
    if seen != set(arrays):
        raise ValueError("orphan output arrays")
    return result
