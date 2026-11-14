"""Explicit lossless metadata chunks, sharing V1's capture and packet authority."""
from dataclasses import dataclass

import numpy as np

from . import campaign164_store as store
from . import joint166_archive as archive

SCHEMA = "quantbt.q121166.joint.full_output.v2"
ENCODING = "utf8-json-v1"


@dataclass(frozen=True)
class Limits(archive.Limits):
    max_metadata_bytes: int = 64*1024**2

    def validate(self):
        ceilings = dict(max_raw_bytes=512*1024**2, max_encoded_bytes=store.MAX_ENCODED,
                        max_segments=1024, chunk_bytes=1024**2, max_metadata_bytes=64*1024**2)
        for name, ceiling in ceilings.items():
            value = getattr(self, name)
            archive._need(type(value) is int and 0 < value <= ceiling, name + " finite V2 limit")
        return self


def _encode_tree(writer, raw):
    archive._need(0 < len(raw) <= writer.limits.max_metadata_bytes, "V2 metadata byte overflow")
    descriptor = writer.array(np.frombuffer(raw, dtype="uint8"))
    return dict(schema=SCHEMA + ".metadata", encoding=ENCODING, metadata_bytes=len(raw), tree=descriptor)


def _decode_tree(reader, tree):
    archive._need(type(tree) is dict and set(tree) == {"schema", "encoding", "metadata_bytes", "tree"}
                  and tree["schema"] == SCHEMA + ".metadata" and tree["encoding"] == ENCODING,
                  "V2 metadata schema/encoding")
    size, tag = tree["metadata_bytes"], tree["tree"]
    archive._need(type(size) is int and 0 < size <= reader.limits.max_metadata_bytes,
                  "V2 metadata decoded byte limit")
    archive._need(type(tag) is dict and set(tag) == {"$joint_array"}
                  and type(tag["$joint_array"]) is dict, "V2 metadata array descriptor")
    spec = tag["$joint_array"]
    archive._need(spec.get("dtype") == "|u1" and spec.get("shape") == [size]
                  and spec.get("raw_bytes") == size and spec.get("fortran_order") is False,
                  "V2 metadata dtype/shape/size/order")
    value = reader.array(tag)
    raw = value.tobytes()
    decoded = store.json_object(raw)
    archive._need(store.json_bytes(decoded) == raw, "V2 canonical metadata JSON required")
    return decoded


def write_output(root, result, *, binding, provenance, exception=None, limits=Limits()):
    """Persist complete V2 custody, not an accounting or financial certificate."""
    return archive._write_output(root, result, binding=binding, provenance=provenance,
        exception=exception, limits=limits, schema=SCHEMA, limits_type=Limits, encode_tree=_encode_tree)


def read_output(root, *, manifest_sha256):
    """Read V2 explicitly, preserving every original field and immutable array."""
    return archive._read_output(root, manifest_sha256=manifest_sha256, schema=SCHEMA,
                                limits_type=Limits, decode_tree=_decode_tree)
