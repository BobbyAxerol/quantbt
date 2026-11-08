"""Lossless archive controls are storage fixtures, never optimizer evidence."""
import gzip
import json

import numpy as np
import pandas as pd
import pytest

from quantbt.core.research_audit import ColumnarResearchTableV1, _canonical_bytes
from tools.q121_runtime.wfo163_study_archive import StudyEvidenceArchive, chunk_payload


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
