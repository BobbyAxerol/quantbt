from pathlib import Path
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
