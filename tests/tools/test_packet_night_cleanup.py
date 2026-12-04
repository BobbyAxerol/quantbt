from pathlib import Path
import hashlib
import tarfile

import pytest

from tools.q121_runtime.packet_public import night_closeout as c


def test_archive_readback_preserves_all_fixture_bytes_without_extracting(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "ROOT", tmp_path)
    root = tmp_path/"N06/round-01/scratch"
    root.mkdir(parents=True)
    (root/"data.bin").write_bytes(bytes(range(256))*32)
    (root/"negative.json").write_bytes(b'{"status":"FAIL_RETAINED"}\n')
    files = c.scratch_inventory(tmp_path)[str(root)]
    result = c.archive(root, files)
    assert result["files"] == 2 and root.is_dir()
    with tarfile.open(tmp_path/result["path"], "r:gz") as tar:
        assert set(tar.getnames()) == set(files)
    with pytest.raises(FileExistsError):
        c.archive(root, files)


def test_cleanup_rejects_symlink_instead_of_following_it(tmp_path):
    root = tmp_path/"N06/round-01/scratch"
    root.mkdir(parents=True)
    (root/"bad").symlink_to(tmp_path)
    with pytest.raises(ValueError, match="unreviewed scratch"):
        c.scratch_inventory(tmp_path)


def test_cleanup_requires_host_pid_view_before_custody_or_delete(monkeypatch):
    monkeypatch.setattr(Path, "read_text", lambda path: "sandbox\n")
    with pytest.raises(ValueError, match="host-only"):
        c.cleanup()


def test_cleanup_cannot_replace_an_old_receipt_or_escape_home(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "read_text", lambda path: "systemd\n")
    monkeypatch.setattr(c, "HOME", tmp_path)
    (tmp_path/"N09").mkdir()
    (tmp_path/"N09/cleanup-original.json").write_bytes(b"retained")
    with pytest.raises(ValueError, match="already retained"):
        c.cleanup(receipt_name="cleanup-original.json")
    with pytest.raises(ValueError, match="receipt name"):
        c.cleanup(receipt_name="../other.json")
    assert (tmp_path/"N09/cleanup-original.json").read_bytes() == b"retained"


def test_empty_scratch_generation_does_not_overwrite_previous_custody(tmp_path):
    previous = tmp_path/"scratch-custody.tar.gz"
    previous.write_bytes(b"protected earlier archive")
    assert c.archive(tmp_path/"scratch", {}) == dict(path=None, files=0, empty_no_payload=True)
    assert previous.read_bytes() == b"protected earlier archive"


def test_registered_negative_symlink_is_archived_without_following_target(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "ROOT", tmp_path)
    node = "tests/tools/test_packet_night_cleanup.py::test_cleanup_rejects_symlink_instead_of_following_it"
    outer = tmp_path/"N06/round-06/scratch"
    target = outer/"pytest"/hashlib.sha256(node.encode()).hexdigest()[:24]
    link = target/"N06/round-01/scratch/bad"
    link.parent.mkdir(parents=True)
    link.symlink_to(target)
    files = c.scratch_inventory(tmp_path)[str(outer)]
    assert len(files) == 1 and files[str(link.relative_to(outer))]["symlink"] == str(target)
    receipt = c.archive(outer, files)
    with tarfile.open(tmp_path/receipt["path"], "r:gz") as tar:
        item = tar.getmembers()[0]
        assert item.issym() and item.linkname == str(target)
    assert link.is_symlink() and target.is_dir()
    link.unlink()
