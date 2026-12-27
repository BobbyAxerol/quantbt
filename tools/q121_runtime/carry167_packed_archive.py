"""Explicit packed custody dialect; shared getters/store/decoder, no execution."""
from dataclasses import dataclass
import hashlib
import io
import math
import re

import numpy as np

from . import campaign164_store as store
from . import joint166_archive as base
from . import joint166_archive_v2 as v2

SCHEMA = "quantbt.q121167.packed.full_output.v1"
PACKED_BYTES = 2 * 1024**2


@dataclass(frozen=True)
class Limits(v2.Limits):
    pass


class _PackedCapture(base.Capture):
    """Detach the retained financial audit as data, never executable getters."""

    def capture(self, value, path, depth=0):
        tree = super().capture(value, path, depth)
        if path != "native" or not type(value).__module__.startswith("_quantbt_native"):
            return tree
        reader = getattr(value, "financial_audit_metadata_v1", None)
        if not callable(reader):
            return tree
        header = reader()
        if header is None:
            return tree
        fields = tree["$object"]
        fields["financial_audit_metadata_v1"] = self.capture(header, "audit.metadata", 1)
        fields["financial_audit_page_v1"] = self.capture(
            _retained_pages(value.financial_audit_page_v1, header), "audit.pages", 1)
        return tree


def _retained_pages(read, header):
    """Bound getter work before allocation. On overflow keep the native owner."""
    sections = header["sections"]
    base._need(header["schema"] == "quantbt.financial-audit.v1"
               and header["capture_status"] == "COMPLETE"
               and all(type(n) is int and n >= 0 for n in sections.values())
               and sum(max(1, n) for n in sections.values()) <= 4096,
               "incomplete or oversized financial audit")
    cells = header["page_limits"]["maximum_page_cells"]
    pages = {}
    used = 0
    for section, total in sections.items():
        pages[section] = []
        # One row even for wide native rows. Empty sections retain an identity page.
        for start in range(max(1, total)):
            page = read(section, start, 1, cells)
            done = start + 1 >= total
            base._need(page["schema"] == "quantbt.financial-audit-page.v1"
                       and page["section"] == section and page["start"] == start
                       and page["total_rows"] == total and len(page["rows"]) == min(1, total)
                       and page["observed_at"] == header["requested_as_of"]
                       and all(page[k] == header[k] for k in ("account_owner", "account_generation"))
                       and page["section_complete"] is done
                       and page["next_start"] == (None if done else start + 1),
                       "financial page identity or coverage mismatch")
            used += len(store.json_bytes(page))
            base._need(used <= 8 * 1024**2, "financial page byte budget")
            pages[section].append(page)
    return pages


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


def _retained_members(root, source, pin):
    """Authenticate encoded source custody without decoding its arrays again."""
    limits = v2.Limits(**source["limits"]).validate()
    refs, blobs, encoded_total = source["segments"], set(), 0
    base._need(type(refs) is list and 0 < len(refs) <= limits.max_segments, "retained source segment roster")
    for index, ref in enumerate(refs):
        base._need(type(ref) is dict and set(ref) == {"bytes", "sha256"}
            and type(ref["bytes"]) is int and 0 < ref["bytes"] <= base.HEADER_CAP,
            "retained source segment reference")
        raw = store.read_file(root, base._name(index), ref["bytes"])
        base._need(len(raw) == ref["bytes"] and store.digest(raw) == ref["sha256"], "segment manifest hash/length")
        row = store.json_object(raw)
        base._need(row.get("schema") == v2.SCHEMA + ".segment" and type(row.get("index")) is int
            and row["index"] == index and row.get("previous_sha256") == (None if index == 0 else refs[index-1]["sha256"]),
            "retained source segment chain")
        payloads = row.get("payloads")
        base._need(type(payloads) is dict and set(payloads) in ({"header"}, {"header", "arrays"}),
            "retained source payload roster")
        for role, blob in payloads.items():
            store.validate_ref(blob, role)
            base._need(blob["encoded_bytes"] <= base.PACKET_CAP and blob["raw_bytes"] <= base.PACKET_CAP,
                "retained source packet byte cap")
            name = blob["encoded_sha256"] + ".blob"
            raw = store.read_file(root / "blobs", name, blob["encoded_bytes"])
            store.require(len(raw) == blob["encoded_bytes"] and store.digest(raw) == blob["encoded_sha256"],
                "encoded payload hash/length mismatch")
            blobs.add(name)
            encoded_total += blob["encoded_bytes"]
            base._need(encoded_total <= limits.max_encoded_bytes, "retained source aggregate encoded cap")
    base._need(base._inventory(root) == {base.INTENT, base.MANIFEST, base.COMMIT, "blobs"}
        | {base._name(i) for i in range(len(refs))}, "retained source orphan member")
    base._need(base._inventory(root / "blobs", blobs=True) == blobs | {".campaign164-store.lock"},
        "retained source orphan blob")
    base._need(store.digest(store.read_file(root, base.INTENT, base.HEADER_CAP)) == source["intent_sha256"],
        "retained source intent hash")
    base._need(store.json_object(store.read_file(root, base.COMMIT, base.HEADER_CAP)) ==
        dict(schema=v2.SCHEMA + ".commit", manifest_sha256=pin), "retained source COMMIT")


def _provenance(native_class, provenance):
    if type(provenance) is not dict or provenance.get("kind") != "retained_packet":
        return base._actual(native_class, provenance)
    base._need(set(provenance) == {"kind", "source_root", "source_schema", "source_manifest_sha256", "source_native_class"},
        "retained provenance schema")
    pin = provenance["source_manifest_sha256"]
    base._need(type(pin) is str and re.fullmatch(r"[0-9a-f]{64}", pin), "retained source manifest pin")
    root = store.absolute(provenance["source_root"])
    base._need(str(root) == provenance["source_root"], "canonical retained source root required")
    raw = store.read_file(root, base.MANIFEST, base.HEADER_CAP)
    base._need(store.digest(raw) == pin, "retained source manifest hash")
    source = store.json_object(raw)
    base._need(source.get("schema") == provenance["source_schema"] == v2.SCHEMA
        and source.get("native_class") == provenance["source_native_class"]
        and source.get("capture_complete") is True and source.get("complete_output") is True,
        "complete retained V2 source metadata required")
    base._need(native_class == "types.SimpleNamespace", "retained owner must be a cold namespace, not a new native owner")
    _retained_members(root, source, pin)


def write_output(root, result, *, binding, provenance, exception=None, limits=Limits()):
    if type(provenance) is dict and provenance.get("kind") == "retained_packet":
        native = None if result is None else result.native
        _provenance(None if native is None else type(native).__module__ + "." + type(native).__qualname__, provenance)
    return base._write_output(root, result, binding=binding, provenance=provenance,
        exception=exception, limits=limits, schema=SCHEMA, limits_type=Limits,
        encode_tree=_encode_tree, writer_type=_Writer, provenance_validator=_provenance,
        capture_type=_PackedCapture)


def read_output(root, *, manifest_sha256):
    return base._read_output(root, manifest_sha256=manifest_sha256, schema=SCHEMA,
        limits_type=Limits, decode_tree=_decode_tree, reader_type=_Reader, provenance_validator=_provenance)
