"""Explicit packed custody dialect; shared getters/store/decoder, no execution."""
from dataclasses import dataclass
import hashlib
import io
import math

import numpy as np

from . import campaign164_store as store
from . import joint166_archive as base
from . import joint166_archive_v2 as v2

SCHEMA = "quantbt.q121167.packed.full_output.v1"
PACKED_BYTES = 2 * 1024**2


@dataclass(frozen=True)
class Limits(v2.Limits):
    pass


class _Writer(base._Writer):
    def __init__(self, root, limits, schema=SCHEMA):
        super().__init__(root, limits, schema)
        self.pending, self.pending_bytes, self.publication_failed = {}, 0, False

    def pending_custody(self):
        return dict(original_owner_required=bool(self.pending), raw_bytes=self.pending_bytes,
            chunks=[dict(field=key, **item[1]) for key, item in self.pending.items()],
            publication_failed=self.publication_failed)

    def flush(self):
        if not self.pending:
            return
        base._need(not self.publication_failed, "failed packed publication cannot retry")
        arrays = {key: item[0] for key, item in self.pending.items()}
        specs = {key: dict(dtype=a.dtype.str, shape=list(a.shape), fortran_order=False) for key, a in arrays.items()}
        header = dict(schema=self.schema + ".packed", chunks={key: item[1] for key, item in self.pending.items()})
        try:
            with io.BytesIO() as stream:
                np.savez_compressed(stream, **arrays)
                self._segment_payload(header, specs, stream.getvalue())
        except BaseException:
            self.publication_failed = True
            raise
        self.pending, self.pending_bytes = {}, 0

    def segment(self, header, arrays=None):
        base._need(not self.publication_failed, "failed packed publication cannot retry")
        base._need(arrays is None, "packed root segment cannot contain legacy array layout")
        self.flush()
        try:
            return super().segment(header)
        except BaseException:
            self.publication_failed = True
            raise

    def array(self, value):
        base._need(not self.publication_failed, "failed packed publication cannot retry")
        base._need(type(value) is np.ndarray and not np.ma.isMaskedArray(value)
            and value.dtype.kind in "biuf" and not value.dtype.hasobject and value.ndim <= 8,
            "unmasked primitive array required")
        base._need(self.array_count < base.ARRAY_CAP * self.limits.max_segments, "array logical count budget")
        base._need(value.nbytes <= self.limits.max_raw_bytes
            and all(d <= self.limits.max_raw_bytes for d in value.shape), "array shape/raw budget")
        base._need(value.dtype.itemsize <= self.limits.chunk_bytes, "chunk smaller than scalar")
        order = "F" if value.flags.f_contiguous and not value.flags.c_contiguous else "C"
        flat, pieces, digest = value.ravel(order=order), [], hashlib.sha256()
        identity = self.array_count
        self.array_count += 1
        self.active_array = dict(array_id=identity, dtype=value.dtype.str, shape=list(value.shape),
            fortran_order=order == "F", raw_bytes=value.nbytes, segments=pieces)
        step = self.limits.chunk_bytes // value.dtype.itemsize
        for start in range(0, flat.size, step):
            raw = flat[start:start + step].tobytes()
            if self.pending and (len(self.pending) >= base.ARRAY_CAP or self.pending_bytes + len(raw) > PACKED_BYTES):
                self.flush()
            field = f"native__a{identity:06d}_p{len(pieces):06d}"
            # Freeze at getter time, before a later getter can mutate its owner.
            array = np.frombuffer(raw, dtype=value.dtype)
            chunk = dict(array_id=identity, offset=start, raw_sha256=store.digest(raw))
            self.pending[field] = (array, chunk)
            self.pending_bytes += len(raw)
            pieces.append(dict(segment=len(self.refs), field=field, offset=start))
            digest.update(raw)
        result = {"$joint_array": dict(self.active_array, sha256=digest.hexdigest())}
        self.active_array = None
        return result


class _Reader(base._Reader):
    def __init__(self, root, manifest, limits, schema=SCHEMA):
        super().__init__(root, manifest, limits, schema)
        self.pending_packets, self.consumed = {}, set()

    def chunk(self, index, field, identity, offset):
        base._need(type(index) is int and 0 <= index < len(self.manifest["segments"])
            and type(field) is str and (index, field) not in self.consumed, "duplicate/invalid packed chunk")
        if index not in self.pending_packets:
            header, arrays, _ = self.segment(index)
            base._need(set(header) == {"schema", "chunks"} and header["schema"] == self.schema + ".packed"
                and type(header["chunks"]) is dict and set(header["chunks"]) == set(arrays)
                and 0 < len(arrays) <= base.ARRAY_CAP, "packed header/array census")
            base._need(sum(a.nbytes for a in arrays.values()) <= PACKED_BYTES, "packed raw buffer budget")
            for key, item in header["chunks"].items():
                base._need(type(item) is dict and set(item) == {"array_id", "offset", "raw_sha256"}
                    and type(item["array_id"]) is int and 0 <= item["array_id"] < self.manifest["array_count"]
                    and type(item["offset"]) is int and item["offset"] >= 0,
                    "packed chunk identity schema")
            self.pending_packets[index] = (header["chunks"], dict(arrays))
        specs, arrays = self.pending_packets[index]
        base._need(field in arrays, "unknown packed field")
        item, array = specs[field], arrays[field]
        raw = array.tobytes()
        base._need(item["array_id"] == identity and item["offset"] == offset
            and item["raw_sha256"] == store.digest(raw), "packed chunk identity/hash")
        self.consumed.add((index, field))
        # Keep only unused chunks; already reconstructed arrays own sealed bytes.
        del arrays[field]
        if not arrays:
            del self.pending_packets[index]
        return array

    def array(self, tag):
        base._need(type(tag) is dict and set(tag) == {"$joint_array"}, "array tag")
        spec = tag["$joint_array"]
        base._need(type(spec) is dict and set(spec) == {"array_id", "dtype", "shape", "fortran_order", "raw_bytes", "sha256", "segments"},
            "packed array descriptor")
        identity = spec["array_id"]
        base._need(type(identity) is int and 0 <= identity < self.manifest["array_count"]
            and identity not in self.array_ids, "unknown/reused array reference")
        self.array_ids.add(identity)
        base._need(type(spec["dtype"]) is str, "array dtype")
        dtype, shape = np.dtype(spec["dtype"]), spec["shape"]
        base._need(dtype.str == spec["dtype"] and dtype.kind in "biuf" and not dtype.hasobject
            and type(shape) is list and len(shape) <= 8
            and all(type(d) is int and 0 <= d <= self.limits.max_raw_bytes for d in shape)
            and type(spec["fortran_order"]) is bool, "array dtype/shape/order")
        size = math.prod(shape)
        base._need(type(spec["raw_bytes"]) is int and spec["raw_bytes"] == size * dtype.itemsize
            and 0 <= spec["raw_bytes"] <= self.limits.max_raw_bytes and type(spec["segments"]) is list,
            "array raw cap")
        parts, offset = [], 0
        for piece in spec["segments"]:
            base._need(type(piece) is dict and set(piece) == {"segment", "field", "offset"}
                and type(piece["offset"]) is int and piece["offset"] == offset,
                "packed array segment continuity")
            array = self.chunk(piece["segment"], piece["field"], identity, offset)
            base._need(array.dtype == dtype and array.ndim == 1 and 0 < array.nbytes <= self.limits.chunk_bytes,
                "array chunk dtype/size")
            parts.append(array.tobytes())
            offset += array.size
            base._need(offset <= size, "array segment overrun")
        raw = b"".join(parts)
        base._need(offset == size and store.digest(raw) == spec["sha256"], "array bytes/shape/hash mismatch")
        return np.frombuffer(raw, dtype=dtype).reshape(shape, order="F" if spec["fortran_order"] else "C")

    def finish(self):
        base._need(not self.pending_packets, "orphan packed array field")


def _encode_tree(writer, raw):
    base._need(0 < len(raw) <= writer.limits.max_metadata_bytes, "packed metadata byte overflow")
    return dict(schema=SCHEMA + ".metadata", encoding=v2.ENCODING, metadata_bytes=len(raw),
        tree=writer.array(np.frombuffer(raw, dtype="uint8")))


def _decode_tree(reader, tree):
    base._need(type(tree) is dict and tree.get("schema") == SCHEMA + ".metadata", "packed metadata schema")
    # The envelope and byte-level metadata policy remain exactly the V2 contract.
    return v2._decode_tree(reader, dict(tree, schema=v2.SCHEMA + ".metadata"))


def write_output(root, result, *, binding, provenance, exception=None, limits=Limits()):
    return base._write_output(root, result, binding=binding, provenance=provenance,
        exception=exception, limits=limits, schema=SCHEMA, limits_type=Limits,
        encode_tree=_encode_tree, writer_type=_Writer)


def read_output(root, *, manifest_sha256):
    return base._read_output(root, manifest_sha256=manifest_sha256, schema=SCHEMA,
        limits_type=Limits, decode_tree=_decode_tree, reader_type=_Reader)
