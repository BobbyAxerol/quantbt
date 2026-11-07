"""A retention amendment never rewrites historical budgets or work evidence."""

import json
import shutil

import pytest

from tools.q121_runtime.public15_pin_reconcile import reconcile
from tools.q121_runtime.public15_resources import ROOT, resource_policy


def test_only_retention_limit_changes_and_plan_bytes_remain_frozen(tmp_path):
    source = ROOT / "docs/upgrades/q121-15"
    target = tmp_path / "docs/upgrades/q121-15"
    target.mkdir(parents=True)
    for name in ("test_execution_plan.json", "retention_amendment_v2.json"):
        shutil.copyfile(source / name, target / name)
    original = (target / "test_execution_plan.json").read_bytes()
    effective, amendment = resource_policy(tmp_path)
    expected = json.loads(original)["limits"]
    expected["retained_bytes"] = 96 * 1024**2
    assert effective == expected
    assert (target / "test_execution_plan.json").read_bytes() == original
    assert amendment["sha256"]
    path = target / "retention_amendment_v2.json"
    bad = json.loads(path.read_text())
    bad["approved_bytes"] += 1
    path.write_text(json.dumps(bad))
    with pytest.raises(ValueError, match="unrecognized"):
        resource_policy(tmp_path)


def test_dedup_preserves_all_paths_hashes_and_different_content(tmp_path):
    lane = tmp_path / "lane"
    for name, data in (("a", b"same" * 4096), ("b", b"same" * 4096), ("c", b"different" * 4096)):
        directory = lane / name
        directory.mkdir(parents=True)
        (directory / "source-pins.json").write_bytes(data)
        (directory / "junit.xml").write_bytes(b"historical failure")
    expected = {str(p.relative_to(lane)): p.read_bytes() for p in lane.glob("*/*")}
    result = reconcile(lane)
    assert result["relinked_paths"] == ["b/source-pins.json"]
    assert result["allocated_after_bytes"] < result["allocated_before_bytes"]
    assert all((lane / name).read_bytes() == data for name, data in expected.items())
    assert (lane / "a/source-pins.json").stat().st_ino == (lane / "b/source-pins.json").stat().st_ino
    assert reconcile(lane)["relinked_paths"] == []
