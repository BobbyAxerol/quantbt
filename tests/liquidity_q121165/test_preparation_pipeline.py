"""Synthetic end-to-end preparation checkpoints and exact control reuse."""
import hashlib
import json
from pathlib import Path

import pytest

from test_preparation_progress import fixture
from tools.q121_runtime.campaign164_store import json_bytes
from tools.q121_runtime.limited165 import prepare
from tools.q121_runtime.limited165 import source
from tools.q121_runtime.limited165.progress import PreparationProgress, identity


def pack(root):
    doc = root / "docs/upgrades/q121-16-5"
    doc.mkdir(parents=True)
    windows = []
    for name in ("W0", "W1"):
        window, _, rows, _ = fixture(root, window_id=name)
        window["end_exclusive_ms"] = window["start_ms"] + 180_000
        saved = dict(cutoff_ms=window["start_ms"], rows_processed=17,
                     last_source_ms=window["start_ms"] - 1, bids=[], asks=[])
        raw = json_bytes(saved)
        path = root / (name + "-bootstrap.json"); path.write_bytes(raw)
        window["bootstrap_state"] = dict(path=path.name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        windows.append(window)
    source_doc = Path(__file__).resolve().parents[2] / "docs/upgrades/q121-16-5"
    tasks = json.loads((source_doc / "limited_pilot_task_manifest.json").read_bytes())
    (doc / "limited_pilot_task_manifest.json").write_bytes(json_bytes(tasks))
    (doc / "limited_pilot_data_manifest.json").write_bytes(json_bytes(dict(windows=windows)))
    return windows


def test_pipeline_checkpoints_precede_lowering_and_reuse_exact_controls(tmp_path, monkeypatch):
    windows = pack(tmp_path)
    old, output = tmp_path / "old", tmp_path / "new"
    old.mkdir(); output.mkdir()
    first = prepare.execute(tmp_path, old)
    journal = PreparationProgress(tmp_path / "progress")
    original, seen = prepare.lower, []
    def checked(*args, **kwargs):
        current = PreparationProgress(journal.root)
        assert current.events[-1]["state"] == "STARTED" and current.events[-1]["phase"].startswith("lower.")
        assert current.summary()["completed_reads"] >= 1
        seen.append(args[2]["case_id"])
        return original(*args, **kwargs)
    monkeypatch.setattr(prepare, "lower", checked)
    second = prepare.execute(tmp_path, output, progress=journal, builder_identity="1"*64, reuse_controls=old)
    assert len(seen) == 6 and journal.summary()["completed_reads"] == 2
    assert second["typed_request_count"] == first["typed_request_count"]
    for a, b in zip(first["cases"], second["cases"], strict=True):
        if "request_sha256" in a: assert a["request_sha256"] == b["request_sha256"]
    assert all("reused_manifest_sha256" in row for row in second["cases"][:2])
    assert journal.load_rows("W0", identity(windows[0], "1"*64)) is not None


def test_pipeline_failure_retains_validated_rows_without_free_read_retry(tmp_path, monkeypatch):
    windows = pack(tmp_path)
    output = tmp_path / "output"; output.mkdir()
    journal = PreparationProgress(tmp_path / "progress")
    def stop(*args, **kwargs): raise RuntimeError("synthetic expensive-stage failure")
    monkeypatch.setattr(prepare, "lower", stop)
    with pytest.raises(RuntimeError, match="expensive-stage"):
        prepare.execute(tmp_path, output, progress=journal, builder_identity="2"*64)
    restored = PreparationProgress(journal.root)
    assert restored.summary()["completed_reads"] == 1 and restored.summary()["read_intents"] == 1
    assert restored.events[-1]["state"] == "FAILED"
    assert restored.load_rows("W0", identity(windows[0], "2"*64)) is not None
    with pytest.raises(ValueError, match="NO_RETRY"):
        restored.reserve_read("W0", identity(windows[0], "2"*64))


def test_reader_never_requests_past_remaining_expansion_budget(tmp_path, monkeypatch):
    window, bound, _, _ = fixture(tmp_path)
    journal = PreparationProgress(tmp_path / "progress")
    original = source.zlib.decompressobj
    sizes = []
    class Checked:
        def __init__(self, decoder): self.decoder = decoder
        def __getattr__(self, name): return getattr(self.decoder, name)
        def decompress(self, encoded, size):
            assert 0 < size <= 7
            sizes.append(size)
            return self.decoder.decompress(encoded, size)
    monkeypatch.setattr(source.zlib, "decompressobj", lambda *args, **kwargs: Checked(original(*args, **kwargs)))
    meter = dict(expanded_bytes=32 * 1024**2 - 7)
    with pytest.raises(ValueError):
        source.read_window(tmp_path, window, meter, progress=journal, identity=bound)
    assert sizes == [7] and meter["expanded_bytes"] == 32 * 1024**2
    assert journal.summary()["normalized_reserved_bytes"] == 16 * 1024**2
