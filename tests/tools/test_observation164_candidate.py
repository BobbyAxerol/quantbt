"""Pure fake-wheel custody tests; no extension import or native financial run."""
import json
import shutil
import sys
import zipfile

import pytest

from tools.q121_runtime import observation164_candidate as stage


@pytest.fixture
def candidate(tmp_path, monkeypatch):
    lane = tmp_path / ".maturin/q121-16-4/attempt-001"
    wheel_dir = lane / "native-wheel-observation-v2"
    wheel_dir.mkdir(parents=True)
    wheel = wheel_dir / "fake.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("_quantbt_native/__init__.py", b"# fake fixture")
        archive.writestr("_quantbt_native/fake.so", b"NOT AN EXTENSION")
    build_dir = lane / "observation-v2-native-build-01"
    build_dir.mkdir()
    source = build_dir / "source-pins.json"
    source.write_text('{"rust/example.rs": "synthetic"}')
    build = dict(status="PASS", source_unchanged=True,
        source_pins_sha256=stage.q.digest(source), command=["python", "-m", "maturin", "build",
            "--offline", "--release", "--out", str(wheel_dir.relative_to(tmp_path))])
    (build_dir / "receipt.json").write_text(json.dumps(build))
    monkeypatch.setattr(stage, "ROOT", tmp_path)
    monkeypatch.setattr(stage, "LANE", lane)
    monkeypatch.setattr(stage.q, "LANE", lane)
    monkeypatch.setattr(stage.q, "pins", lambda **kwargs: {"rust/example.rs": "synthetic"})
    (lane / "scratch").mkdir()
    return lane, wheel


def run(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["observation164_candidate", *args])
    stage.main()


def test_restore_preserves_sealed_receipt_and_exact_members(candidate, monkeypatch):
    lane, _ = candidate
    run(monkeypatch)
    receipt = lane / "native-candidate-observation-v2.json"
    sealed = receipt.read_bytes()
    target = lane / "scratch/observation-v2-import"
    members = {str(p.relative_to(target)): p.read_bytes() for p in target.rglob("*") if p.is_file()}
    shutil.rmtree(target)
    run(monkeypatch, "--restore")
    assert receipt.read_bytes() == sealed
    assert {str(p.relative_to(target)): p.read_bytes() for p in target.rglob("*") if p.is_file()} == members


def test_duplicate_staging_rejects_before_recreating_cleaned_target(candidate, monkeypatch):
    lane, _ = candidate
    run(monkeypatch)
    target = lane / "scratch/observation-v2-import"
    shutil.rmtree(target)
    with pytest.raises(ValueError, match="explicit --restore"):
        run(monkeypatch)
    assert not target.exists()


def test_changed_wheel_rejects_restore_before_writing_members(candidate, monkeypatch):
    lane, wheel = candidate
    run(monkeypatch)
    target = lane / "scratch/observation-v2-import"
    shutil.rmtree(target)
    with zipfile.ZipFile(wheel, "a") as archive:
        archive.writestr("_quantbt_native/extra.py", b"changed")
    with pytest.raises(ValueError, match="differs from sealed"):
        run(monkeypatch, "--restore")
    assert not target.exists()


def test_changed_source_rejects_restore_before_writing_members(candidate, monkeypatch):
    lane, _ = candidate
    run(monkeypatch)
    target = lane / "scratch/observation-v2-import"
    shutil.rmtree(target)
    monkeypatch.setattr(stage.q, "pins", lambda **kwargs: {"rust/example.rs": "changed"})
    with pytest.raises(ValueError, match="build/source/role mismatch"):
        run(monkeypatch, "--restore")
    assert not target.exists()


def test_missing_receipt_cannot_be_restored(candidate, monkeypatch):
    lane, _ = candidate
    with pytest.raises(FileNotFoundError):
        run(monkeypatch, "--restore")
    assert not (lane / "scratch/observation-v2-import").exists()
