"""Exact output custody survives compression; budget failure never publishes it."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tarfile

import pytest


@pytest.fixture
def archive(monkeypatch, tmp_path):
    runtime = Path(__file__).resolve().parents[2] / "tools/q121_runtime"
    monkeypatch.syspath_prepend(str(runtime))
    spec = importlib.util.spec_from_file_location("_archive16_test", runtime / "archive16.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module, "LANE", tmp_path / "lane")
    monkeypatch.setattr(module, "BASE", tmp_path / "consumers")
    monkeypatch.setattr(module, "WORK", ("consumer-wheel-final/probe-final",))
    (module.LANE / "scratch/pytest").mkdir(parents=True)
    root = module.BASE / module.WORK[0]
    root.mkdir(parents=True)
    for name in ("account-dark.png", "apf-dark.png", "mode5-report-light.page-001.png", "financed_carry-light.page-001.png"):
        (root / name).write_bytes(b"opaque synthetic output, intentionally identical")
    return module


def test_archive_preserves_original_paths_bytes_and_deduplicates_identical_content(archive):
    archive.main()
    receipt = json.loads((archive.LANE / "synthetic-output-archive.json").read_text())
    assert receipt["unique_content_blobs"] == 1
    with tarfile.open(archive.ROOT / receipt["archive"], "r:gz") as retained:
        assert sum(item.islnk() for item in retained.getmembers()) == 3
        for name, row in receipt["files"].items():
            assert hashlib.sha256(retained.extractfile(name).read()).hexdigest() == row["sha256"]
    with pytest.raises(ValueError, match="never replace"):
        archive.main()


def test_archive_over_budget_stays_in_scratch_without_a_published_receipt(archive, monkeypatch):
    monkeypatch.setattr(archive, "retained_bytes", lambda path: 70 * 1024**2)
    with pytest.raises(ValueError, match="retained budget"):
        archive.main()
    assert not (archive.LANE / "synthetic-consumer-outputs.tar.gz").exists()
    assert not (archive.LANE / "synthetic-output-archive.json").exists()


def test_archive_rejects_source_symlinks(archive):
    (archive.BASE / archive.WORK[0] / "alias").symlink_to("account-dark.png")
    with pytest.raises(ValueError, match="unsafe"):
        archive.main()


def test_retained_budget_excludes_build_scratch_without_subtracting_racy_scans(tmp_path):
    from tools.q121_runtime.qualify import retained_bytes
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    (scratch / "transient").write_bytes(b"x" * 100000)
    kept = tmp_path / "receipt"
    kept.write_bytes(b"retained")
    expected = kept.stat().st_blocks * 512
    assert retained_bytes(tmp_path) == expected
    (scratch / "transient").unlink()
    assert retained_bytes(tmp_path) == expected
