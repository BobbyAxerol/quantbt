"""Tiny census controls, no actual cache cleanup or financial execution."""
import os
import fcntl
import json
from pathlib import Path

import pytest

from . import carry167_queue_capacity as cache


def member(tmp_path, name="a", raw=b"authored-cache"):
    root = tmp_path / ".pytest_cache"
    root.mkdir(exist_ok=True)
    path = root / name
    path.write_bytes(raw)
    return root, path


def test_full_census_preserves_source_and_credits_last_link_once(tmp_path):
    root, path = member(tmp_path)
    os.link(path, root / "b")
    before = path.read_bytes()
    plan = cache.census([root])
    assert plan["regular_files"] == 2 and plan["unique_inodes"] == 1
    assert plan["last_link_allocated_bytes"] == path.stat().st_blocks * 512
    assert plan["bytes_read"] == 2 * len(before)
    assert cache.unchanged(plan)["files"] == plan["files"]
    assert path.read_bytes() == before


def test_ancestor_lookup_is_exactly_the_old_protected_prefix_predicate():
    paths = [Path("/a/cache/deep/file"), Path("/a/other/file"), Path("/b/one"), Path("relative/child")]
    ancestors = cache.protected_ancestors(paths)
    for root in map(Path, ("/", "/a", "/a/cache", "/a/cache/deep", "/a/cache/deep/file",
            "/a/cache/deep/file/child", "/a/cache-other", "/a/other", "/b", "/b/two", "/unrelated",
            "relative", "relative/child", "relative/elsewhere")):
        assert (root in ancestors) == any(path == root or path.is_relative_to(root) for path in paths)


def test_nested_cleanup_debit_charges_prior_and_live_elapsed():
    entry = dict(command=["worker", "retire"], prior_debit_seconds=100, started_at=1000, timeout=60)
    assert cache.active_debit(entry, entry["command"], now=1012.5, deadline=2000, cap=900) == 112.5
    assert entry["prior_debit_seconds"] == 100


@pytest.mark.parametrize("change", ["command", "prior", "nan", "future", "timeout", "deadline", "cap"])
def test_active_debit_rejects_command_clock_and_budget_drift(change):
    entry = dict(command=["worker", "retire"], prior_debit_seconds=100, started_at=1000, timeout=60)
    args = dict(now=1012, deadline=2000, cap=900)
    if change == "command": entry["command"] = ["other"]
    elif change == "prior": entry["prior_debit_seconds"] = -1
    elif change == "nan": entry["started_at"] = float("nan")
    elif change == "future": entry["started_at"] = 1013
    elif change == "timeout": entry["timeout"] = 12
    elif change == "deadline": args["deadline"] = 1012
    else: args["cap"] = 112
    with pytest.raises(ValueError):
        cache.active_debit(entry, ["worker", "retire"], **args)


def test_external_links_are_not_credited_as_free_space(tmp_path):
    root, path = member(tmp_path)
    os.link(path, tmp_path / "external")
    assert cache.census([root])["last_link_allocated_bytes"] == 0


@pytest.mark.parametrize("kind", ["path", "inode"])
def test_protected_paths_and_aliases_reject_the_entire_candidate(tmp_path, kind):
    root, path = member(tmp_path)
    protected = path
    if kind == "inode":
        protected = tmp_path / "protected"
        os.link(path, protected)
    with pytest.raises(ValueError, match="protected"):
        cache.census([root], protected=[protected])
    assert path.exists()


@pytest.mark.parametrize("change", ["content", "new", "removed", "mode", "directory"])
def test_changed_roster_stat_or_content_cannot_be_reused(tmp_path, change):
    root, path = member(tmp_path)
    plan = cache.census([root])
    if change == "content": path.write_bytes(b"other-content")
    elif change == "new": (root / "new").write_bytes(b"new")
    elif change == "removed": path.unlink()
    elif change == "mode": path.chmod(0o400)
    else: (root / "new-directory").mkdir()
    with pytest.raises(ValueError): cache.unchanged(plan)


@pytest.mark.parametrize("kind", ["root_link", "member_link", "fifo"])
def test_links_and_special_members_fail_closed(tmp_path, kind):
    root, path = member(tmp_path)
    if kind == "root_link":
        alias = tmp_path / "alias"
        alias.symlink_to(root, target_is_directory=True)
        roots = [alias]
    else:
        if kind == "member_link": (root / "link").symlink_to(path)
        else: os.mkfifo(root / "pipe")
        roots = [root]
    with pytest.raises(ValueError): cache.census(roots)
    assert path.exists()


def test_nested_or_duplicate_roots_rejected(tmp_path):
    root, _ = member(tmp_path)
    sub = root / "nested"
    sub.mkdir()
    for roots in ([root, root], [root, sub]):
        with pytest.raises(ValueError): cache.census(roots)


@pytest.mark.parametrize("kwargs", [dict(maximum_files=1), dict(maximum_bytes=1), dict(seconds=0)])
def test_inventory_budgets_cannot_be_silently_exceeded(tmp_path, kwargs):
    root, _ = member(tmp_path)
    (root / "second").write_bytes(b"x")
    with pytest.raises(ValueError): cache.census([root], **kwargs)


def test_scope_keeps_libraries_evidence_and_external_roots_out(tmp_path):
    for name in cache.FIXED:
        assert cache.allowed_root(tmp_path / name, tmp_path) == tmp_path / name
    for name in (".maturin", "rust/target/debug", "rust/target/debug/lib_quantbt_native.so", ".venv", "upgrade/alphas"):
        with pytest.raises(ValueError): cache.allowed_root(tmp_path / name, tmp_path)
    with pytest.raises(ValueError): cache.allowed_root(tmp_path.parent, tmp_path)


def test_discovery_accepts_only_reconstructible_bytecode_and_reports_held(tmp_path):
    good = tmp_path / "tools/package/__pycache__"
    good.mkdir(parents=True)
    (good.parent / "a.py").write_bytes(b"# authored source\n")
    (good / "a.cpython-312.pyc").write_bytes(b"authored bytecode")
    bad = tmp_path / "tests/old/__pycache__"
    bad.mkdir(parents=True)
    (bad / "orphan.cpython-312.pyc").write_bytes(b"keep")
    roots, held = cache.discovery(tmp_path)
    assert roots == [good] and set(held) == {str(bad)}
    assert (bad / "orphan.cpython-312.pyc").read_bytes() == b"keep"


def test_bytecode_directory_cannot_hide_non_bytecode_members(tmp_path):
    root = tmp_path / "__pycache__"
    root.mkdir()
    (root / "keep.py").write_bytes(b"# not disposable\n")
    with pytest.raises(ValueError, match="non-bytecode"):
        cache.census([root])


def test_borrowed_owner_preserves_live_flock_and_metadata(tmp_path):
    from tools.q121_runtime.owner import runtime_owner
    path = tmp_path / "owner.lock"
    with runtime_owner(path, phase="authored-owner", command="source-only", inherit_to_child=True) as live:
        expected = {k:v for k,v in live.items() if k != "lock_fd"}
        original = path.read_bytes()
        with cache.borrowed_owner(path, expected) as proof:
            assert proof["fd"] == live["lock_fd"]
            assert proof["release_policy"] == "CONTROLLER_OWNS_RELEASE_NO_CHILD_UNLOCK"
        with path.open("rb") as contender:
            with pytest.raises(BlockingIOError): fcntl.flock(contender.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert path.read_bytes() == original


@pytest.mark.parametrize("change", ["no_descriptor", "metadata", "symlink"])
def test_borrowed_owner_rejects_unqualified_lock_state(tmp_path, change):
    path = tmp_path / "owner.lock"
    expected = dict(pid=os.getpid(), phase="authored", command="source-only")
    path.write_text(json.dumps(expected))
    if change == "metadata": expected["pid"] += 1
    elif change == "symlink":
        target = tmp_path / "real.lock"
        path.rename(target)
        path.symlink_to(target)
    with pytest.raises(ValueError):
        with cache.borrowed_owner(path, expected): pytest.fail("unqualified owner accepted")
