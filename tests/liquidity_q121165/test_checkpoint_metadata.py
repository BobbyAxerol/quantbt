"""Synthetic metadata/path custody; no retained market or checkpoint read."""
import hashlib
import json

import pytest

from tools.q121_runtime import checkpoint165_metadata as metadata


@pytest.mark.parametrize("name", [
    metadata.JOURNAL + "blobs/" + "a" * 64 + ".blob",
    ".maturin/q121-16-5/attempt-001/one-day-source-01/normalized/bootstrap-0.json",
    metadata.JOURNAL + "../event-0000.json", "/outside.json", "outside.json",
])
def test_metadata_reader_rejects_payload_and_unregistered_paths_before_open(tmp_path, monkeypatch, name):
    calls = []
    monkeypatch.setattr(metadata, "read_file", lambda *args: calls.append(args))
    with pytest.raises(ValueError, match="ALLOWLIST"):
        metadata._read(tmp_path, name, "0" * 64, {})
    assert calls == []


@pytest.mark.parametrize("corrupt", [False, True])
def test_metadata_hash_checked_before_accepting_plain_json(tmp_path, corrupt):
    name = metadata.DATA
    path = tmp_path / name; path.parent.mkdir(parents=True)
    raw = json.dumps({"test": "synthetic"}).encode()
    path.write_bytes(raw)
    sha = hashlib.sha256(raw).hexdigest()
    pins = {}
    if corrupt:
        with pytest.raises(ValueError, match="METADATA_HASH"):
            metadata._read(tmp_path, name, "0" * 64, pins)
        assert not pins
    else:
        assert metadata._read(tmp_path, name, sha, pins) == {"test": "synthetic"}
        assert pins == {name: sha}


@pytest.mark.parametrize("mode", ["valid", "size", "symlink", "directory"])
def test_payload_binding_uses_only_stat_and_rejects_aliases(tmp_path, monkeypatch, mode):
    target = tmp_path / "synthetic.blob"
    if mode == "directory": target.mkdir()
    elif mode == "symlink":
        (tmp_path / "other").write_bytes(b"x")
        target.symlink_to(tmp_path / "other")
    else: target.write_bytes(b"x")
    monkeypatch.setattr(metadata, "read_file", lambda *args: pytest.fail("payload opened"))
    if mode == "valid":
        snapshot = metadata._stat(tmp_path, "synthetic.blob", 1)
        assert snapshot == [1, target.stat().st_mtime_ns, target.stat().st_ino,
                            target.stat().st_dev, target.stat().st_mode]
    else:
        with pytest.raises(ValueError, match="PAYLOAD_STAT"):
            metadata._stat(tmp_path, "synthetic.blob", 2 if mode == "size" else 1)
