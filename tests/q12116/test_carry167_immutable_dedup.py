"""Only synthetic evidence; no real archive, native import or account execution."""
import copy
import hashlib
import os
from pathlib import Path
import stat
from types import SimpleNamespace

import pytest

from tools.q121_runtime import carry167_capacity_inventory as inventory
from tools.q121_runtime import carry167_immutable_dedup as dedup


@pytest.fixture(autouse=True)
def isolated_os(monkeypatch):
    monkeypatch.setattr(dedup, "os", SimpleNamespace(**vars(os)))


def fixture(root, names=("dossier.json", "dossier.json"), payload=b"sealed-private-bytes"):
    root.mkdir()
    paths = []
    for i, name in enumerate(names):
        path = root / str(i) / name
        path.parent.mkdir()
        path.write_bytes(payload)
        path.chmod(0o644)
        os.utime(path, ns=(1000+i, 2000+i))
        paths.append(path)
    data = inventory.inventory([str(root)], deadline=100, clock=lambda: 1, min_size=1)
    assert data["status"] == inventory.PASS
    return paths, data


def run(plan, **kwargs):
    events = []
    options = dict(emit=events.append, deadline=100, clock=lambda: 1)
    options.update(kwargs)
    return dedup.execute(plan, **options), events


def test_exact_bytes_paths_old_metadata_and_readonly_aliases(tmp_path):
    paths, data = fixture(tmp_path / "evidence")
    plan = dedup.build_plan(data, data["roots"])
    before = [p.stat() for p in paths]
    assert before[0].st_ino != before[1].st_ino
    assert before[0].st_mtime_ns != before[1].st_mtime_ns
    result, events = run(plan)
    assert result["status"] == "PASS_IMMUTABLE_EVIDENCE_DEDUP"
    assert result["paths_replaced"] == 1 and result["inodes_sealed"] == 2
    assert result["released_allocated_bytes"] == before[1].st_blocks * 512
    assert result["content_mutations"] == result["finance_calls"] == 0
    assert len({p.stat().st_ino for p in paths}) == 1
    assert all(stat.S_IMODE(p.stat().st_mode) == 0o444 for p in paths)
    assert all(p.read_bytes() == b"sealed-private-bytes" for p in paths)
    assert {r["stat_before"]["mtime_ns"] for r in plan["groups"][0]["inodes"]} == {2000, 2001}
    assert [e["event"] for e in events] == ["operation_start", "seal_intent", "seal_intent",
        "replace_intent", "replaced", "group_complete", "operation_terminal"]


def test_preserves_existing_internal_aliases(tmp_path):
    paths, _ = fixture(tmp_path / "evidence")
    alias = paths[1].with_name("paths.npz")
    os.link(paths[1], alias)
    root = str(paths[0].parents[1])
    data = inventory.inventory([root], deadline=100, clock=lambda: 1, min_size=1)
    plan = dedup.build_plan(data, [root])
    result, _ = run(plan)
    assert result["status"] == "PASS_IMMUTABLE_EVIDENCE_DEDUP"
    assert result["paths_replaced"] == 2
    assert len({p.stat().st_ino for p in (*paths, alias)}) == 1
    assert alias.stat().st_nlink == 3


@pytest.mark.parametrize("name", sorted(dedup.NAMES))
def test_only_explicit_closed_artifact_names_are_admitted(tmp_path, name):
    _, data = fixture(tmp_path / "evidence", names=(name, name))
    assert len(dedup.build_plan(data, data["roots"])["groups"]) == 1


@pytest.mark.parametrize("name", ["progress.json", "alpha.py", "current.json", "registration.json", "dossier.json.tmp"])
def test_other_artifacts_are_excluded_without_mutation(tmp_path, name):
    paths, data = fixture(tmp_path / "evidence", names=(name, name))
    plan = dedup.build_plan(data, data["roots"])
    assert plan["groups"] == []
    assert all(stat.S_IMODE(p.stat().st_mode) == 0o644 for p in paths)


def test_external_links_are_excluded(tmp_path):
    paths, _ = fixture(tmp_path / "evidence")
    os.link(paths[1], tmp_path / "external")
    root = str(paths[0].parents[1])
    data = inventory.inventory([root], deadline=100, clock=lambda: 1, min_size=1)
    assert dedup.build_plan(data, [root])["groups"] == []


def test_changed_file_before_plan_rejected(tmp_path):
    paths, data = fixture(tmp_path / "evidence")
    paths[1].write_bytes(b"changed")
    with pytest.raises(ValueError, match="historical file changed"):
        dedup.build_plan(data, data["roots"])


@pytest.mark.parametrize("change", ["bytes", "symlink", "parent_link", "mode", "external"])
def test_post_plan_changes_fail_before_mutation(tmp_path, change):
    paths, data = fixture(tmp_path / "evidence")
    plan = dedup.build_plan(data, data["roots"])
    if change == "bytes": paths[1].write_bytes(b"changed")
    elif change == "symlink":
        paths[1].unlink()
        paths[1].symlink_to(paths[0])
    elif change == "parent_link":
        paths[1].parent.rename(paths[1].parent.with_name("moved"))
        paths[1].parent.symlink_to(paths[1].parent.with_name("moved"), target_is_directory=True)
    elif change == "mode": paths[1].chmod(0o600)
    else: os.link(paths[1], tmp_path / "external")
    result, _ = run(plan)
    assert result["status"] == "FAIL_RETAINED_IMMUTABLE_DEDUP"
    assert result["inodes_sealed"] == result["paths_replaced"] == 0
    assert stat.S_IMODE(paths[0].stat().st_mode) == 0o644


def test_equal_stat_content_mutation_is_still_caught(tmp_path):
    paths, data = fixture(tmp_path / "evidence")
    plan = dedup.build_plan(data, data["roots"])
    paths[1].write_bytes(b"X" * len(paths[1].read_bytes()))
    row = next(r for r in plan["groups"][0]["inodes"] if str(paths[1]) in r["paths"])
    row["stat_before"] = dedup.snapshot(paths[1].stat())
    result, _ = run(plan)
    assert result["status"] == "FAIL_RETAINED_IMMUTABLE_DEDUP"
    assert result["paths_replaced"] == 0 and "bytes differ" in result["error"]["reason"]
    assert paths[0].read_bytes() == b"sealed-private-bytes"


def test_xattrs_are_rejected_before_sealing(tmp_path, monkeypatch):
    paths, data = fixture(tmp_path / "evidence")
    monkeypatch.setattr(dedup.os, "listxattr", lambda fd: ["user.secret"])
    with pytest.raises(ValueError, match="xattrs/ACLs"):
        dedup.build_plan(data, data["roots"])
    assert stat.S_IMODE(paths[0].stat().st_mode) == 0o644


@pytest.mark.parametrize("key,value", [("logical_content_changes_authorized", True),
    ("live_metadata_changes_authorized", False), ("access_contract", "WRITABLE_ALIASES")])
def test_no_implicit_aliasing_authority(tmp_path, key, value):
    paths, data = fixture(tmp_path / "evidence")
    plan = dedup.build_plan(data, data["roots"])
    plan[key] = value
    result, _ = run(plan)
    assert result["status"] == "FAIL_RETAINED_IMMUTABLE_DEDUP"
    assert result["inodes_sealed"] == 0 and paths[0].stat().st_ino != paths[1].stat().st_ino


@pytest.mark.parametrize("failure", ["link", "replace", "fsync"])
def test_publication_failure_preserves_original_bytes_and_journal(tmp_path, monkeypatch, failure):
    paths, data = fixture(tmp_path / "evidence")
    plan = dedup.build_plan(data, data["roots"])
    def fail(*args, **kwargs): raise OSError("injected publication failure")
    monkeypatch.setattr(dedup.os, failure, fail)
    result, events = run(plan)
    assert result["status"] == "FAIL_RETAINED_IMMUTABLE_DEDUP"
    assert all(p.read_bytes() == b"sealed-private-bytes" for p in paths)
    assert events[-1]["event"] == "operation_terminal"
    assert result["released_allocated_bytes"] == 0


def test_existing_unknown_temporary_is_not_unlinked(tmp_path):
    paths, data = fixture(tmp_path / "evidence")
    plan = dedup.build_plan(data, data["roots"])
    temporary = paths[1].with_name(".q121-immutable-" + hashlib.sha256(str(paths[1]).encode()).hexdigest() + ".link")
    temporary.write_bytes(b"foreign")
    result, _ = run(plan)
    assert result["status"] == "FAIL_RETAINED_IMMUTABLE_DEDUP"
    assert temporary.read_bytes() == b"foreign"


def test_read_budget_failure_debits_actual_bytes(tmp_path):
    paths, data = fixture(tmp_path / "evidence")
    plan = dedup.build_plan(data, data["roots"])
    result, _ = run(plan, max_read_bytes=1)
    assert result["status"] == "FAIL_RETAINED_IMMUTABLE_DEDUP"
    assert result["read_bytes"] == result["paths_replaced"] == result["inodes_sealed"] == 0


@pytest.mark.parametrize("clock", [lambda: 100, lambda: float("nan"), lambda: -1])
def test_invalid_or_exhausted_clock_fails_without_mutation(tmp_path, clock):
    paths, data = fixture(tmp_path / "evidence")
    result, _ = run(dedup.build_plan(data, data["roots"]), clock=clock)
    assert result["status"] == "FAIL_RETAINED_IMMUTABLE_DEDUP"
    assert result["inodes_sealed"] == 0 and paths[0].stat().st_nlink == 1


def test_wrong_size_is_rejected_before_prefix_only_comparison(tmp_path):
    paths, data = fixture(tmp_path / "evidence")
    plan = dedup.build_plan(data, data["roots"])
    plan["groups"][0]["size_bytes"] = 1
    result, _ = run(plan)
    assert result["status"] == "FAIL_RETAINED_IMMUTABLE_DEDUP"
    assert result["inodes_sealed"] == 0


def test_duplicate_groups_cannot_be_reapplied_as_success(tmp_path):
    _, data = fixture(tmp_path / "evidence")
    plan = dedup.build_plan(data, data["roots"])
    plan["groups"].append(copy.deepcopy(plan["groups"][0]))
    result, _ = run(plan)
    assert result["status"] == "FAIL_RETAINED_IMMUTABLE_DEDUP"
    assert result["groups_complete"] == 1 and "overlapping groups" in result["error"]["reason"]
