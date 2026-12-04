"""Identical source witnesses share storage, not mutable execution state."""

import json

from tools.q121_runtime import qualify


def test_exact_pin_bytes_and_paths_survive_content_addressed_storage(tmp_path, monkeypatch):
    lane = tmp_path / "q121-15/attempt-001"
    lane.mkdir(parents=True)
    monkeypatch.setattr(qualify, "LANE", lane)
    paths = [lane / name for name in ("first.json", "second.json", "different.json")]
    original = {"src/quantbt/a.py": "a" * 64}
    qualify.save_source_pins(paths[0], original)
    qualify.save_source_pins(paths[1], original)
    qualify.save_source_pins(paths[2], {"src/quantbt/a.py": "b" * 64})
    assert json.loads(paths[0].read_text()) == original
    assert paths[0].read_bytes() == paths[1].read_bytes()
    assert paths[0].stat().st_ino == paths[1].stat().st_ino
    assert paths[0].stat().st_ino != paths[2].stat().st_ino
    assert paths[0].stat().st_mode & 0o222 == 0
