"""Lossless archive controls are storage fixtures, never optimizer evidence."""
import gzip
import hashlib
import json
import lzma

import numpy as np
import pandas as pd
import pytest

from quantbt.core.research_audit import ColumnarResearchTableV1, _canonical_bytes
from tools.q121_runtime.wfo163_study_archive import StudyEvidenceArchive, chunk_payload
from tools.q121_runtime import wfo163_study_archive as archive_module


def chunk(records, key="attempt:0"):
    return ColumnarResearchTableV1.from_records(table_name="attempts", chunk_id=key, records=records)


@pytest.mark.parametrize("codec", ["gzip", "xz"])
def test_roundtrip_preserves_status_nan_timestamps_arrays_and_negative_zero(tmp_path, codec):
    rows = [dict(attempt=1, status="PRUNED", objective=-float("inf"), mean=float("nan"),
        at=pd.Timestamp("2022-01-01T00:00:00Z"), details=dict(nav=np.array([20000., -0.]),
        reason="ZERO_VARIANCE", params={"period": 24})),
        dict(attempt=2, status="COMPLETE", objective=1.25, mean=-0.,
        at=pd.Timestamp("2022-01-02T00:00:00Z"), details=None)]
    original = chunk(rows)
    store = StudyEvidenceArchive(tmp_path/"archive", maximum_bytes=1024**2, codec=codec)
    record = store.append(original)
    restored = store.read(original.chunk_id)
    assert _canonical_bytes(chunk_payload(restored)) == _canonical_bytes(chunk_payload(original))
    assert restored.row_count == 2 and restored.logical_digest == original.logical_digest
    assert record["allocated_bytes"] >= record["compressed_bytes"]
    assert json.dumps(store.manifest(), allow_nan=False)


def test_identical_retry_is_idempotent_but_conflict_rejected(tmp_path):
    store = StudyEvidenceArchive(tmp_path/"archive", maximum_bytes=1024**2)
    original = chunk([dict(score=1.)])
    store.append(original)
    store.append(original)
    assert len(list(store.root.iterdir())) == 1
    with pytest.raises(ValueError, match="conflicting"):
        store.append(chunk([dict(score=2.)]))
    assert store.manifest()["row_count"] == 1


def test_manifest_snapshot_does_not_follow_later_archive_appends(tmp_path):
    store = StudyEvidenceArchive(tmp_path/"archive", maximum_bytes=1024**2)
    store.append(chunk([dict(score=1.)]))
    before = store.manifest()
    store.append(chunk([dict(score=2.)], key="attempt:1"))
    assert set(before["chunks"]) == {"attempt:0"} and before["row_count"] == 1
    assert before["allocated_bytes"] == sum(r["allocated_bytes"] for r in before["chunks"].values())
    final = store.manifest()
    assert final["row_count"] == 2 and len(final["chunks"]) == 2
    assert final["allocated_bytes"] == sum(r["allocated_bytes"] for r in final["chunks"].values())
    before["chunks"]["attempt:0"]["rows"] = 99
    assert store.manifest()["row_count"] == 2


def test_rejects_budget_without_dropping_prior_evidence(tmp_path):
    store = StudyEvidenceArchive(tmp_path/"archive", maximum_bytes=4096)
    store.append(chunk([dict(score=1.)]))
    with pytest.raises(ValueError, match="budget"):
        store.append(chunk([dict(score=2.)], key="attempt:1"))
    assert store.read("attempt:0").to_records() == [dict(score=1.)]


def test_corruption_is_not_a_passing_readback(tmp_path):
    store = StudyEvidenceArchive(tmp_path/"archive", maximum_bytes=1024**2)
    record = store.append(chunk([dict(score=1.)]))
    (store.root/record["file"]).write_bytes(gzip.compress(b"{}"))
    with pytest.raises(ValueError, match="compressed bytes"):
        store.read("attempt:0")


def test_cannot_overwrite_or_follow_symlink_root(tmp_path):
    root = tmp_path/"archive"
    StudyEvidenceArchive(root, maximum_bytes=4096)
    with pytest.raises(FileExistsError):
        StudyEvidenceArchive(root, maximum_bytes=4096)
    link = tmp_path/"link"
    link.symlink_to(root)
    with pytest.raises(ValueError, match="canonical"):
        StudyEvidenceArchive(link, maximum_bytes=4096)


def test_existing_storage_chunks_are_verified_not_financial_checkpoints(tmp_path):
    store = StudyEvidenceArchive(tmp_path/"archive", maximum_bytes=1024**2)
    original = chunk([dict(objective=-float("inf"), status="PRUNED")])
    store.append(original)
    loaded = StudyEvidenceArchive.inspect_existing(store.root, maximum_bytes=1024**2)
    assert loaded.manifest() == store.manifest()
    loaded.append(original)
    assert len(list(loaded.root.iterdir())) == 1
    assert loaded.manifest()["checkpoint_recovery"] == "NOT_PROVIDED"
    path = next(loaded.root.iterdir())
    path.rename(loaded.root/("0"*64+".json.gz"))
    with pytest.raises(ValueError, match="name differs"):
        StudyEvidenceArchive.inspect_existing(store.root, maximum_bytes=1024**2)


def indexed_archive(tmp_path, codec="gzip"):
    store = StudyEvidenceArchive(tmp_path/"archive", maximum_bytes=1024**2, codec=codec)
    store.append(chunk([dict(score=1., at=pd.Timestamp("2022-01-01T00:00:00Z"),
                             values=np.array([1., -0.]))]))
    store.append(chunk([dict(score=2.)], key="attempt:1"))
    index = tmp_path/"index.json"
    index.write_text(json.dumps(store.manifest()), encoding="utf-8")
    return store, index


def open_index(store, index, **overrides):
    # Synthetic fixture admission supplies the pin independently of the reader.
    options = dict(manifest_path=index, manifest_sha256=hashlib.sha256(index.read_bytes()).hexdigest(),
        maximum_bytes=1024**2, maximum_raw_bytes=1024**2, maximum_packed_bytes=1024**2,
        maximum_total_raw_bytes=2*1024**2, maximum_manifest_bytes=1024**2)
    options.update(overrides)
    return StudyEvidenceArchive.from_manifest(store.root, **options)


@pytest.mark.parametrize("codec", ["gzip", "xz"])
def test_manifest_reader_is_targeted_typed_and_read_only(tmp_path, codec, monkeypatch):
    store, index = indexed_archive(tmp_path, codec)
    expected = store.read("attempt:0")
    other = store.root/store.entries["attempt:1"]["file"]
    other.write_bytes(b"unrequested corrupt fixture")
    calls = []
    restore = archive_module.restore_chunk

    def observed(value):
        calls.append(value)
        return restore(value)

    monkeypatch.setattr(archive_module, "restore_chunk", observed)
    loaded = open_index(store, index)
    assert calls == []
    assert loaded.manifest() == store.manifest()
    actual = loaded.read("attempt:0")
    assert len(calls) == 1
    assert _canonical_bytes(chunk_payload(actual)) == _canonical_bytes(chunk_payload(expected))
    with pytest.raises(ValueError, match="read-only"):
        loaded.append(expected)
    with pytest.raises(TypeError):
        loaded.entries["attempt:0"]["raw_bytes"] = 1
    with pytest.raises(KeyError):
        loaded.read("unlisted")


@pytest.mark.parametrize("pin", [None, "", "0"*64, "A"*64, "z"*64, 1])
def test_manifest_reader_requires_explicit_matching_pin(tmp_path, pin):
    store, index = indexed_archive(tmp_path)
    with pytest.raises(ValueError, match="SHA256"):
        open_index(store, index, manifest_sha256=pin)
    with pytest.raises(TypeError, match="manifest_sha256"):
        StudyEvidenceArchive.from_manifest(store.root, manifest_path=index,
            maximum_bytes=1024**2, maximum_raw_bytes=1024**2,
            maximum_packed_bytes=1024**2, maximum_total_raw_bytes=1024**2)


@pytest.mark.parametrize("budget", ["maximum_bytes", "maximum_raw_bytes", "maximum_packed_bytes",
                                     "maximum_total_raw_bytes", "maximum_manifest_bytes"])
@pytest.mark.parametrize("value", [0, -1, True, 1.5, None])
def test_manifest_reader_requires_positive_integer_budgets(tmp_path, budget, value):
    store, index = indexed_archive(tmp_path)
    with pytest.raises(ValueError, match="positive integer"):
        open_index(store, index, **{budget: value})


@pytest.mark.parametrize("budget", ["maximum_bytes", "maximum_raw_bytes", "maximum_packed_bytes",
                                     "maximum_total_raw_bytes", "maximum_manifest_bytes"])
def test_manifest_reader_enforces_declared_budgets_before_restore(tmp_path, budget, monkeypatch):
    store, index = indexed_archive(tmp_path)
    monkeypatch.setattr(archive_module, "_restore_value", lambda _: pytest.fail("premature restore"))
    with pytest.raises(ValueError, match="budget"):
        open_index(store, index, **{budget: 1}).read("attempt:0")


@pytest.mark.parametrize("field,value", [("schema", "unknown"), ("extra", 1),
    ("chunks", []), ("row_count", True), ("row_count", 999), ("allocated_bytes", -1),
    ("checkpoint_recovery", "PROVIDED"), ("financial_execution", "YES")])
def test_manifest_reader_rejects_manifest_schema_and_totals(tmp_path, field, value):
    store, index = indexed_archive(tmp_path)
    manifest = store.manifest()
    manifest[field] = value
    index.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="manifest"):
        open_index(store, index)


@pytest.mark.parametrize("field,value", [("extra", 1), ("codec", "zip"), ("rows", True),
    ("raw_bytes", 0), ("compressed_bytes", -1), ("allocated_bytes", 1.5),
    ("table", ""), ("sha256", "bad"), ("compressed_sha256", "bad"), ("logical_digest", None)])
def test_manifest_reader_rejects_record_schema(tmp_path, field, value):
    store, index = indexed_archive(tmp_path)
    manifest = store.manifest()
    manifest["chunks"]["attempt:0"][field] = value
    index.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="record"):
        open_index(store, index)


@pytest.mark.parametrize("scope", ["manifest", "record"])
def test_manifest_reader_rejects_missing_fields(tmp_path, scope):
    store, index = indexed_archive(tmp_path)
    manifest = store.manifest()
    target = manifest if scope == "manifest" else manifest["chunks"]["attempt:0"]
    target.pop("schema" if scope == "manifest" else "rows")
    index.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="schema|record"):
        open_index(store, index)


@pytest.mark.parametrize("text", ['{"schema":1,"schema":2}', '{"value":NaN}', '[]'])
def test_manifest_reader_rejects_ambiguous_json(tmp_path, text):
    store, index = indexed_archive(tmp_path)
    index.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError):
        open_index(store, index)


@pytest.mark.parametrize("name", ["../outside.json.gz", "/tmp/outside.json.gz", "sub/blob.json.gz",
                                  "..\\outside.json.gz", "0"*64+".json.gz"])
def test_manifest_reader_rejects_traversal_and_wrong_names(tmp_path, name):
    store, index = indexed_archive(tmp_path)
    manifest = store.manifest()
    manifest["chunks"]["attempt:0"]["file"] = name
    index.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="unsafe archive member"):
        open_index(store, index)


@pytest.mark.parametrize("target", ["root", "ancestor", "manifest", "member", "relative"])
def test_manifest_reader_rejects_noncanonical_paths(tmp_path, target):
    store, index = indexed_archive(tmp_path)
    if target == "root":
        link = tmp_path/"root-link"
        link.symlink_to(store.root, target_is_directory=True)
        store.root = link
    elif target == "ancestor":
        link = tmp_path/"parent-link"
        link.symlink_to(tmp_path, target_is_directory=True)
        store.root = link/"archive"
    elif target == "manifest":
        link = tmp_path/"index-link"
        link.symlink_to(index)
        index = link
    elif target == "member":
        path = store.root/store.entries["attempt:0"]["file"]
        moved = tmp_path/"moved-blob"
        path.rename(moved)
        path.symlink_to(moved)
    else:
        store.root = store.root/".."/"archive"
    with pytest.raises(ValueError, match="canonical"):
        open_index(store, index)


@pytest.mark.parametrize("codec", ["gzip", "xz"])
@pytest.mark.parametrize("failure", ["expansion", "trailing", "truncated", "raw_hash", "packed_hash"])
def test_manifest_reader_bounds_and_authenticates_before_json(tmp_path, codec, failure, monkeypatch):
    store, index = indexed_archive(tmp_path, codec)
    manifest = store.manifest()
    record = manifest["chunks"]["attempt:0"]
    path = store.root/record["file"]
    packed = path.read_bytes()
    if failure == "expansion":
        raw = b" "*(record["raw_bytes"]+4096)
        packed = lzma.compress(raw) if codec == "xz" else gzip.compress(raw)
    elif failure == "trailing":
        packed += packed
    elif failure == "truncated":
        packed = packed[:-1]
    elif failure == "raw_hash":
        record["sha256"] = "0"*64
        record["file"] = "0"*64+(".json.xz" if codec == "xz" else ".json.gz")
        path = path.rename(store.root/record["file"])
    else:
        damaged = bytearray(packed)
        damaged[-1] ^= 1
        packed = bytes(damaged)
    path.write_bytes(packed)
    if failure != "packed_hash":
        record["compressed_sha256"] = hashlib.sha256(packed).hexdigest()
    record["compressed_bytes"] = len(packed)
    record["allocated_bytes"] = path.stat().st_blocks*512
    manifest["allocated_bytes"] = sum(r["allocated_bytes"] for r in manifest["chunks"].values())
    index.write_text(json.dumps(manifest), encoding="utf-8")
    loaded = open_index(store, index)
    monkeypatch.setattr(archive_module.json, "loads", lambda *a, **k: pytest.fail("premature JSON decode"))
    monkeypatch.setattr(archive_module, "_restore_value", lambda _: pytest.fail("premature restore"))
    with pytest.raises(ValueError):
        loaded.read("attempt:0")


@pytest.mark.parametrize("field,value", [("table", "other"), ("rows", 2),
                                       ("logical_digest", "0"*64), ("key", "other")])
def test_manifest_reader_retains_logical_binding_checks(tmp_path, field, value):
    store, index = indexed_archive(tmp_path)
    manifest = store.manifest()
    record = manifest["chunks"]["attempt:0"]
    key = "attempt:0"
    if field == "key":
        manifest["chunks"][value] = manifest["chunks"].pop(key)
        key = value
    else:
        record[field] = value
        manifest["row_count"] = sum(r["rows"] for r in manifest["chunks"].values())
    index.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="logical chunk"):
        open_index(store, index).read(key)


@pytest.mark.parametrize("target", ["root", "member"])
def test_manifest_reader_rechecks_paths_on_each_read(tmp_path, target):
    store, index = indexed_archive(tmp_path)
    loaded = open_index(store, index)
    path = store.root if target == "root" else store.root/store.entries["attempt:0"]["file"]
    moved = tmp_path/"moved"
    path.rename(moved)
    path.symlink_to(moved, target_is_directory=target == "root")
    with pytest.raises(ValueError, match="canonical"):
        loaded.read("attempt:0")


def test_manifest_reader_recomputes_payload_logical_identity(tmp_path):
    store = StudyEvidenceArchive(tmp_path/"archive", maximum_bytes=1024**2)
    payload = chunk_payload(chunk([dict(score=1.)]))
    payload["logical_digest"] = "0"*64
    store.append_encoded(_canonical_bytes(payload), key="attempt:0", table="attempts",
                         rows=1, logical_digest="0"*64)
    index = tmp_path/"index.json"
    index.write_text(json.dumps(store.manifest()), encoding="utf-8")
    with pytest.raises(ValueError, match="restored logical research identity"):
        open_index(store, index).read("attempt:0")


def test_manifest_reader_total_raw_budget_counts_unique_selected_chunks(tmp_path):
    store, index = indexed_archive(tmp_path)
    limit = max(r["raw_bytes"] for r in store.entries.values())
    loaded = open_index(store, index, maximum_total_raw_bytes=limit)
    assert loaded.read("attempt:0").row_count == 1
    assert loaded.read("attempt:0").row_count == 1
    with pytest.raises(ValueError, match="total raw byte budget"):
        loaded.read("attempt:1")


def test_manifest_reader_historical_allocation_is_not_content_identity(tmp_path):
    store, index = indexed_archive(tmp_path)
    manifest = store.manifest()
    manifest["chunks"]["attempt:0"]["allocated_bytes"] += 4096
    manifest["allocated_bytes"] += 4096
    index.write_text(json.dumps(manifest), encoding="utf-8")
    loaded = open_index(store, index)
    assert loaded.read("attempt:0").logical_digest == store.read("attempt:0").logical_digest
    assert loaded.manifest() == manifest
    assert sum(loaded._observed_allocations.values()) == store.allocated_bytes


def test_manifest_reader_checks_actual_allocation_independently(tmp_path):
    store, index = indexed_archive(tmp_path)
    manifest = store.manifest()
    for row in manifest["chunks"].values():
        row["allocated_bytes"] = 0
    manifest["allocated_bytes"] = 0
    index.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="actual archive allocation"):
        open_index(store, index, maximum_bytes=sum(r['compressed_bytes'] for r in store.entries.values()))


@pytest.mark.parametrize("opener", ["from_manifest", "open_existing_manifest"])
def test_manifest_reader_unselected_raw_sizes_do_not_consume_decode_budget(tmp_path, opener):
    store, index = indexed_archive(tmp_path)
    manifest = store.manifest()
    manifest["chunks"]["attempt:1"]["raw_bytes"] = 1024**4
    index.write_text(json.dumps(manifest), encoding="utf-8")
    loaded = getattr(StudyEvidenceArchive, opener)(store.root, manifest_path=index,
        manifest_sha256=hashlib.sha256(index.read_bytes()).hexdigest(), maximum_bytes=1024**2)
    assert loaded.read("attempt:0").row_count == 1
    with pytest.raises(ValueError, match="member byte budget"):
        loaded.read("attempt:1")
