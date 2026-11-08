"""Lossless cold-path storage of existing typed research chunks; no execution."""
from __future__ import annotations

import gzip
import hashlib
import json
import lzma
from pathlib import Path

from quantbt.core.research_audit import (
    ColumnarResearchTableV1, EncodedValueColumnV1, _canonical_bytes, _restore_value,
)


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
