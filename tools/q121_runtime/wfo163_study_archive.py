"""Lossless cold-path storage of existing typed research chunks; no execution."""
from __future__ import annotations

import gzip
import hashlib
import json
import lzma
import os
from pathlib import Path
import stat
from types import MappingProxyType
import zlib

from quantbt.core.research_audit import (
    ColumnarResearchTableV1, EncodedValueColumnV1, _canonical_bytes, _restore_value,
)


def _sha256(value):
    return (type(value) is str and len(value) == 64
            and all(c in "0123456789abcdef" for c in value))


def _canonical_file(path):
    if path.is_symlink() or path.resolve() != path or not path.is_file():
        raise ValueError("canonical non-symlink archive member required")
    return path


def _bounded_file(path, limit):
    _canonical_file(path)
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(path, flags), "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= limit:
            raise ValueError("archive member byte budget exceeded")
        raw = stream.read(limit + 1)
    if len(raw) != info.st_size or len(raw) > limit:
        raise ValueError("archive member size changed or byte budget exceeded")
    _canonical_file(path)
    return raw, info.st_blocks * 512


def _manifest_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate archive manifest field")
        result[key] = value
    return result


def _invalid_constant(value):
    raise ValueError("non-finite archive manifest number")


def chunk_payload(chunk):
    return dict(schema="quantbt.q121163.research_chunk.v1", table=chunk.table_name,
        chunk=chunk.chunk_id, rows=chunk.row_count, logical_digest=chunk.logical_digest,
        primitive=dict(chunk.primitive_columns), dictionary=dict(chunk.dictionary_columns),
        encoded={name: dict(offsets=column.offsets, data=column.data)
                 for name, column in chunk.encoded_columns.items()})


def restore_chunk(payload):
    expected = {"schema", "table", "chunk", "rows", "logical_digest", "primitive", "dictionary", "encoded"}
    if set(payload) != expected or payload["schema"] != "quantbt.q121163.research_chunk.v1":
        raise ValueError("invalid research chunk envelope")
    chunk = ColumnarResearchTableV1(table_name=payload["table"], chunk_id=payload["chunk"],
        row_count=payload["rows"], logical_digest=payload["logical_digest"],
        primitive_columns=payload["primitive"], dictionary_columns=payload["dictionary"],
        encoded_columns={name: EncodedValueColumnV1(**column)
                         for name, column in payload["encoded"].items()})
    checked = ColumnarResearchTableV1.from_records(table_name=chunk.table_name,
        chunk_id=chunk.chunk_id, records=chunk.to_records())
    if checked.logical_digest != chunk.logical_digest:
        raise ValueError("restored logical research identity differs")
    return chunk


class StudyEvidenceArchive:
    """Append-only local qualification blobs; not a resumable WFO checkpoint."""

    def __init__(self, root: Path, *, maximum_bytes: int, codec="gzip"):
        if root.is_symlink() or root.resolve() != root or maximum_bytes <= 0 or codec not in {"gzip", "xz"}:
            raise ValueError("canonical new archive root and positive limit required")
        root.mkdir(exist_ok=False)
        self.root, self.maximum_bytes = root, maximum_bytes
        self.codec = codec
        self.entries, self.blobs, self.allocated_bytes = {}, {}, 0

    @classmethod
    def inspect_existing(cls, root: Path, *, maximum_bytes: int):
        """Read verified chunk bytes, without inferring source authorization."""
        if root.is_symlink() or root.resolve() != root or not root.is_dir() or maximum_bytes <= 0:
            raise ValueError("canonical existing archive root and positive limit required")
        result = object.__new__(cls)
        result.root, result.maximum_bytes = root, maximum_bytes
        result.codec = "gzip"
        result.entries, result.blobs, result.allocated_bytes = {}, {}, 0
        for path in sorted(root.iterdir()):
            codec = "xz" if path.name.endswith(".json.xz") else "gzip"
            suffix = ".json.xz" if codec == "xz" else ".json.gz"
            if path.is_symlink() or not path.is_file() or not path.name.endswith(suffix):
                raise ValueError("unexpected existing archive member")
            packed = path.read_bytes()
            raw = lzma.decompress(packed) if codec == "xz" else gzip.decompress(packed)
            fingerprint = hashlib.sha256(raw).hexdigest()
            if path.name != fingerprint+suffix:
                raise ValueError("existing blob name differs from original bytes")
            chunk = restore_chunk(_restore_value(json.loads(raw)))
            if chunk.chunk_id in result.entries:
                raise ValueError("duplicate existing chunk identity")
            allocated = path.stat().st_blocks*512
            record = dict(file=path.name, sha256=fingerprint,
                compressed_sha256=hashlib.sha256(packed).hexdigest(), raw_bytes=len(raw), codec=codec,
                compressed_bytes=len(packed), allocated_bytes=allocated, rows=chunk.row_count,
                logical_digest=chunk.logical_digest, table=chunk.table_name)
            result.entries[chunk.chunk_id] = record
            result.blobs[fingerprint] = record
            result.allocated_bytes += allocated
        if result.allocated_bytes > maximum_bytes:
            raise ValueError("existing archive exceeds declared budget")
        return result

    @classmethod
    def from_manifest(cls, root: Path, *, manifest_path: Path,
                      manifest_sha256: str, maximum_bytes: int,
                      maximum_raw_bytes: int = 96*1024**2,
                      maximum_packed_bytes: int = 96*1024**2,
                      maximum_total_raw_bytes: int = 192*1024**2,
                      maximum_manifest_bytes: int = 1024**2):
        """Open a pinned, read-only index; decode only requested chunks.

        The supplied pin must come from the caller's admission, not this file.
        Hash agreement authenticates bytes, not source/financial authorization.
        Raw/packed limits are per selected blob; total raw counts unique selected
        keys, including failed decode attempts. This is not an RSS/work budget.
        """
        limits = (maximum_bytes, maximum_raw_bytes, maximum_packed_bytes,
                  maximum_total_raw_bytes, maximum_manifest_bytes)
        if any(type(n) is not int or n <= 0 for n in limits) or not _sha256(manifest_sha256):
            raise ValueError("explicit manifest SHA256 and positive integer budgets required")
        if root.is_symlink() or root.resolve() != root or not root.is_dir():
            raise ValueError("canonical existing archive root required")
        raw, _ = _bounded_file(manifest_path, maximum_manifest_bytes)
        if hashlib.sha256(raw).hexdigest() != manifest_sha256:
            raise ValueError("archive manifest SHA256 differs from supplied pin")
        manifest = json.loads(raw, object_pairs_hook=_manifest_object,
                              parse_constant=_invalid_constant)
        fields = {"schema", "chunks", "allocated_bytes", "row_count",
                  "checkpoint_recovery", "financial_execution"}
        if (type(manifest) is not dict or set(manifest) != fields
                or manifest["schema"] != "quantbt.q121163.study_archive.v1"
                or manifest["checkpoint_recovery"] != "NOT_PROVIDED"
                or manifest["financial_execution"] != "NONE"
                or type(manifest["chunks"]) is not dict
                or any(type(manifest[name]) is not int or manifest[name] < 0
                       for name in ("allocated_bytes", "row_count"))):
            raise ValueError("invalid archive manifest schema")
        fields = {"file", "sha256", "compressed_sha256", "raw_bytes", "codec",
                  "compressed_bytes", "allocated_bytes", "rows", "logical_digest", "table"}
        entries, blobs = {}, {}
        total_packed = allocated = rows = 0
        observed_allocations = {}
        for key, record in manifest["chunks"].items():
            if (not key.strip() or type(record) is not dict or set(record) != fields
                    or type(record["table"]) is not str or not record["table"].strip()
                    or any(not _sha256(record[name])
                           for name in ("sha256", "compressed_sha256", "logical_digest"))
                    or record["codec"] not in ("gzip", "xz")
                    or any(type(record[name]) is not int or record[name] < minimum
                           for name, minimum in (("raw_bytes", 1), ("compressed_bytes", 1),
                                                 ("allocated_bytes", 0), ("rows", 0)))):
                raise ValueError("invalid archive manifest record")
            suffix = ".json.xz" if record["codec"] == "xz" else ".json.gz"
            if record["file"] != record["sha256"] + suffix:
                raise ValueError("unsafe archive member or original byte name differs")
            path = _canonical_file(root / record["file"])
            observed_allocations[key] = path.stat().st_blocks*512
            total_packed += record["compressed_bytes"]
            allocated += record["allocated_bytes"]
            rows += record["rows"]
            if allocated > maximum_bytes or total_packed > maximum_bytes:
                raise ValueError("archive manifest byte budget exceeded")
            if record["sha256"] in blobs:
                raise ValueError("duplicate archive blob identity")
            entries[key] = blobs[record["sha256"]] = MappingProxyType(record)
        if allocated != manifest["allocated_bytes"] or rows != manifest["row_count"]:
            raise ValueError("archive manifest totals differ")
        if sum(observed_allocations.values()) > maximum_bytes:
            raise ValueError("actual archive allocation exceeds byte budget")
        result = object.__new__(cls)
        result.root, result.maximum_bytes, result.codec = root, maximum_bytes, "gzip"
        result.entries, result.blobs = MappingProxyType(entries), MappingProxyType(blobs)
        result.allocated_bytes = allocated
        result._read_limits = (maximum_raw_bytes, maximum_packed_bytes, maximum_total_raw_bytes)
        result._selected_keys, result._selected_raw_bytes = set(), 0
        result._observed_allocations = observed_allocations
        return result

    open_existing_manifest = from_manifest

    def append(self, chunk):
        raw = _canonical_bytes(chunk_payload(chunk))
        record = self.append_encoded(raw, key=chunk.chunk_id, table=chunk.table_name,
            rows=chunk.row_count, logical_digest=chunk.logical_digest)
        restored = self.read(chunk.chunk_id)
        if restored.logical_digest != chunk.logical_digest:
            raise ValueError("research archive readback failed")
        return record

    def append_encoded(self, raw, *, key, table, rows, logical_digest):
        """Store canonical bytes; callers bind any prior bytes to their receipt."""
        if hasattr(self, "_read_limits"):
            raise ValueError("manifest archive view is read-only")
        fingerprint = hashlib.sha256(raw).hexdigest()
        if key in self.entries:
            if self.entries[key]["sha256"] != fingerprint:
                raise ValueError("conflicting archive chunk retry")
            return self.entries[key]
        packed = (lzma.compress(raw, preset=6) if self.codec == "xz"
                  else gzip.compress(raw, compresslevel=6, mtime=0))
        # Account for filesystem blocks, not merely compressed payload length.
        block = 4096
        allocation = ((len(packed)+block-1)//block)*block
        if self.allocated_bytes+allocation > self.maximum_bytes:
            raise ValueError("archive byte budget exhausted; no rows dropped")
        path = self.root/(fingerprint+(".json.xz" if self.codec == "xz" else ".json.gz"))
        with path.open("xb") as stream:
            stream.write(packed)
        allocated = path.stat().st_blocks*512
        self.allocated_bytes += allocated
        if self.allocated_bytes > self.maximum_bytes:
            raise ValueError("actual archive allocation exceeded budget; retain failure")
        record = dict(file=path.name, sha256=fingerprint, compressed_sha256=hashlib.sha256(packed).hexdigest(),
            raw_bytes=len(raw), compressed_bytes=len(packed), allocated_bytes=allocated, codec=self.codec,
            rows=rows, logical_digest=logical_digest, table=table)
        self.blobs[fingerprint] = record
        self.entries[key] = record
        if self._read_bytes(key) != raw:
            raise ValueError("archive did not retain exact original bytes")
        return record

    def _read_bytes(self, key):
        record = self.entries[key]
        path = self.root/record["file"]
        if hasattr(self, "_read_limits"):
            if self.root.is_symlink() or self.root.resolve() != self.root or not self.root.is_dir():
                raise ValueError("canonical existing archive root required")
            if (record["raw_bytes"] > self._read_limits[0]
                    or record["compressed_bytes"] > self._read_limits[1]):
                raise ValueError("selected archive member byte budget exceeded")
            if key not in self._selected_keys:
                if self._selected_raw_bytes + record["raw_bytes"] > self._read_limits[2]:
                    raise ValueError("selected archive total raw byte budget exceeded")
                self._selected_keys.add(key)
                self._selected_raw_bytes += record["raw_bytes"]
            packed, allocated = _bounded_file(path, min(record["compressed_bytes"], self._read_limits[1]))
            self._observed_allocations[key] = allocated
            if sum(self._observed_allocations.values()) > self.maximum_bytes:
                raise ValueError("actual archive allocation exceeds byte budget")
            if (len(packed) != record["compressed_bytes"]
                    or hashlib.sha256(packed).hexdigest() != record["compressed_sha256"]):
                raise ValueError("research archive compressed bytes or allocation differ")
            limit = min(record["raw_bytes"], self._read_limits[0])
            decoder = (lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=64*1024**2)
                       if record["codec"] == "xz" else zlib.decompressobj(wbits=31))
            try:
                raw = decoder.decompress(packed, max_length=limit + 1)
            except (lzma.LZMAError, zlib.error) as exc:
                raise ValueError("invalid research archive compressed stream") from exc
            if len(raw) > limit:
                raise ValueError("research archive expanded byte budget exceeded")
            if not decoder.eof or decoder.unused_data:
                raise ValueError("research archive incomplete or trailing compressed stream")
            if len(raw) != record["raw_bytes"] or hashlib.sha256(raw).hexdigest() != record["sha256"]:
                raise ValueError("research archive original bytes differ")
            return raw
        if path.is_symlink() or not path.is_file():
            raise ValueError("research archive blob missing or symlinked")
        packed = path.read_bytes()
        if hashlib.sha256(packed).hexdigest() != record["compressed_sha256"]:
            raise ValueError("research archive compressed bytes differ")
        raw = lzma.decompress(packed) if record["codec"] == "xz" else gzip.decompress(packed)
        if len(raw) != record["raw_bytes"] or hashlib.sha256(raw).hexdigest() != record["sha256"]:
            raise ValueError("research archive original bytes differ")
        return raw

    def read(self, key):
        raw = self._read_bytes(key)
        chunk = restore_chunk(_restore_value(json.loads(raw)))
        record = self.entries[key]
        if (chunk.chunk_id != key or chunk.table_name != record["table"]
                or chunk.row_count != record["rows"] or chunk.logical_digest != record["logical_digest"]):
            raise ValueError("archive manifest binding differs from logical chunk")
        return chunk

    def manifest(self):
        return dict(schema="quantbt.q121163.study_archive.v1",
            chunks={key: dict(record) for key, record in self.entries.items()},
            allocated_bytes=self.allocated_bytes, row_count=sum(r["rows"] for r in self.entries.values()),
            checkpoint_recovery="NOT_PROVIDED", financial_execution="NONE")
