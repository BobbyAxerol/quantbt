"""Synthetic, stdlib-only inventory inputs; no historical evidence is read."""
from contextlib import contextmanager
import errno
import hashlib
import inspect
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools.q121_runtime import carry167_capacity_inventory as inv


@pytest.fixture(autouse=True)
def isolated_os_protocol(monkeypatch):
    # Observer hooks must not patch pytest's own receipt/filesystem operations.
    monkeypatch.setattr(inv, "os", SimpleNamespace(**vars(os)))


def run(roots, **kwargs):
    options = dict(deadline=100, clock=lambda: 1, min_size=1)
    options.update(kwargs)
    return inv.inventory(roots if isinstance(roots, (list, tuple)) else [roots], **options)


def pair(root, payload=b"private-payload"):
    root.mkdir(exist_ok=True)
    for name in ("a.npy", "b.blob"):
        (root / name).write_bytes(payload)
    return root / "a.npy", root / "b.blob"


def changed(info, **kwargs):
    fields = {"st_" + name: getattr(info, "st_" + name) for name in inv.STAT_FIELDS}
    fields.update(kwargs)
    return SimpleNamespace(**fields)


def assert_failed(result, reason=None):
    assert result["status"] == inv.FAIL and result["complete"] is False
    assert result["error"] is not None and result["groups"] == []
    assert result["summary"]["potential_allocated_savings_bytes"] is None
    assert result["mutation_authorized"] is False
    if reason is not None:
        assert result["error"]["reason"] == reason
    json.dumps(result, allow_nan=False)


def assert_passed(result):
    assert result["status"] == inv.PASS and result["complete"] is True
    assert result["error"] is None and result["mutation_authorized"] is False
    assert result["summary"]["savings_kind"] == "POTENTIAL_ALLOCATED_ONLY"
    for row in result["completed_prefix"]:
        assert row["stat_before"] == row["stat_after_read"] == row["stat_after_verify"]
    json.dumps(result, allow_nan=False)


@pytest.fixture
def audit(monkeypatch):
    """Install after synthetic setup; observe handles and forbid mutating syscalls."""
    def install():
        opened, active_scans, reads = set(), set(), []
        real_open, real_close = os.open, os.close
        real_scandir, real_read = os.scandir, os.read

        def open_at(name, flags, **kwargs):
            assert flags & os.O_NOFOLLOW
            assert not flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)
            fd = real_open(name, flags, **kwargs)
            opened.add(fd)
            return fd

        def close(fd):
            opened.remove(fd)
            return real_close(fd)

        @contextmanager
        def scandir(fd):
            with real_scandir(fd) as entries:
                active_scans.add(fd)
                try:
                    yield entries
                finally:
                    active_scans.remove(fd)

        def read(fd, amount):
            info = os.fstat(fd)
            raw = real_read(fd, amount)
            reads.append(((info.st_dev, info.st_ino), len(raw), amount))
            assert amount <= inv.CHUNK_BYTES
            return raw

        def forbidden(*args, **kwargs):
            raise AssertionError("mutating syscall")

        monkeypatch.setattr(inv.os, "open", open_at)
        monkeypatch.setattr(inv.os, "close", close)
        monkeypatch.setattr(inv.os, "scandir", scandir)
        monkeypatch.setattr(inv.os, "read", read)
        for name in ("unlink", "remove", "rename", "replace", "link", "symlink", "chmod",
                     "fchmod", "truncate", "ftruncate", "write", "pwrite", "mkdir", "rmdir"):
            if hasattr(inv.os, name):
                monkeypatch.setattr(inv.os, name, forbidden)
        return opened, active_scans, reads
    return install


def test_exact_defaults_and_public_statuses():
    signature = inspect.signature(inv.inventory)
    assert signature.parameters["deadline"].default is inspect.Parameter.empty
    assert signature.parameters["max_entries"].default == 250_000
    assert signature.parameters["max_read_bytes"].default == 32 * 1024**3
    assert signature.parameters["min_size"].default == 64 * 1024
    assert signature.parameters["max_size"].default == 64 * 1024**2
    assert inv.PASS == "PASS_READ_ONLY_DUPLICATE_INVENTORY"
    assert inv.FAIL == "FAIL_RETAINED_INPUT_INVENTORY"


def test_mutation_observer_is_local_to_inventory_protocol(tmp_path, audit):
    pair(tmp_path)
    original = os.mkdir
    opened, scans, _ = audit()
    assert inv.os.mkdir is not original and os.mkdir is original
    assert_passed(run(tmp_path))
    assert not opened and not scans


def test_groups_require_size_mode_and_exact_hash_before_potential_allocation(tmp_path, audit):
    a, b = pair(tmp_path, b"same-content")
    (tmp_path / "different.npy").write_bytes(b"diff-content")
    for path in (a, b, tmp_path / "different.npy"):
        path.chmod(0o644)
    mode = tmp_path / "mode.npy"
    mode.write_bytes(a.read_bytes())
    mode.chmod(0o600)
    (tmp_path / "size.json").write_bytes(b"other-size")
    expected = b.stat().st_blocks * 512
    opened, scans, reads = audit()
    result = run(tmp_path)
    assert_passed(result)
    assert not opened and not scans
    assert result["debits"] == dict(entries=5, read_bytes=72, hashed_inodes=3)
    assert result["skipped_counts"] == {"metadata_singleton_inodes": 2}
    assert len(result["groups"]) == 1
    group = result["groups"][0]
    assert group["paths"] == [str(a), str(b)] and group["canonical_path"] == str(a)
    assert group["sha256"] == hashlib.sha256(b"same-content").hexdigest()
    assert group["potential_allocated_savings_bytes"] == expected
    assert result["summary"]["potential_allocated_savings_bytes"] == expected
    assert sum(size for _, size, _ in reads) == 72
    assert len(result["root_stats"]) == 1
    assert result["root_stats"][0]["stat_before"] == result["root_stats"][0]["stat_after"]


@pytest.mark.parametrize("field", ["st_uid", "st_gid", "st_mode"])
def test_compatibility_buckets_precede_reads(tmp_path, field):
    a, b = pair(tmp_path)
    def hook(info, path, phase):
        return changed(info, **{field: getattr(info, field) + 1}) if path == str(b) else info
    def no_hash():
        raise AssertionError("incompatible singleton must not hash")
    result = run(tmp_path, stat_hook=hook, hasher_factory=no_hash, max_read_bytes=0)
    assert_passed(result)
    assert result["completed_prefix"] == [] and result["groups"] == []
    assert result["debits"]["read_bytes"] == 0
    assert result["skipped_counts"]["metadata_singleton_inodes"] == 2


def test_unique_single_path_metadata_buckets_do_not_hash(tmp_path):
    for size in (1, 2, 3):
        (tmp_path / f"{size}.npy").write_bytes(b"x" * size)
    result = run(tmp_path, max_read_bytes=0)
    assert_passed(result)
    assert result["completed_prefix"] == [] and result["debits"]["hashed_inodes"] == 0
    assert result["skipped_counts"] == {"metadata_singleton_inodes": 3}


def test_aliases_across_roots_have_one_hash_and_verification_per_inode(tmp_path, audit):
    left, right = tmp_path / "left", tmp_path / "right"
    left.mkdir()
    right.mkdir()
    a = left / "a.npy"
    a.write_bytes(b"same-payload")
    os.link(a, right / "b.npz")
    os.link(a, left / "alias.log")
    external = right / "c.blob"
    external.write_bytes(a.read_bytes())
    os.link(external, tmp_path / "outside.npy")
    d = right / "d.json"
    d.write_bytes(a.read_bytes())
    expected = d.stat().st_blocks * 512
    opened, scans, reads = audit()
    result = run([right, left])
    assert_passed(result)
    assert not opened and not scans
    assert result["debits"]["read_bytes"] == 6 * len(b"same-payload")
    assert result["debits"]["hashed_inodes"] == 3
    assert len({identity for identity, _, _ in reads}) == 3
    group = result["groups"][0]
    assert group["unique_inodes"] == 3 and len(group["paths"]) == 5
    assert group["canonical_path"] == str(a)
    assert group["potential_allocated_savings_bytes"] == expected
    rows = result["completed_prefix"]
    assert sorted(row["external_link_count"] for row in rows) == [0, 0, 1]
    assert next(row for row in rows if str(a) in row["paths"])["paths"] == sorted(
        [str(a), str(left / "alias.log"), str(right / "b.npz")])


def test_known_alias_only_group_has_no_savings(tmp_path):
    a = tmp_path / "a.npy"
    a.write_bytes(b"linked")
    os.link(a, tmp_path / "alias.log")
    result = run(tmp_path)
    assert_passed(result)
    assert result["debits"]["read_bytes"] == 12
    assert result["groups"][0]["unique_inodes"] == 1
    assert result["summary"]["potential_allocated_savings_bytes"] == 0


def test_sparse_files_use_allocated_blocks_not_logical_lengths(tmp_path):
    size = inv.CHUNK_BYTES + 1
    for name in ("a.npy", "b.npy"):
        with (tmp_path / name).open("wb") as stream:
            stream.seek(size - 1)
            stream.write(b"\x00")
    expected = (tmp_path / "b.npy").stat().st_blocks * 512
    result = run(tmp_path)
    assert_passed(result)
    assert result["debits"]["read_bytes"] == 4 * size
    assert result["summary"]["potential_allocated_savings_bytes"] == expected


def test_suffix_and_inclusive_size_limits_ignore_irrelevant_private_logs(tmp_path):
    for name, size in (("a.npy", 2), ("b.npz", 2), ("c.blob", 4), ("d.json", 4),
                       ("small.npy", 1), ("large.npy", 5), ("private.log", 2), ("upper.NPY", 2)):
        (tmp_path / name).write_bytes(b"x" * size)
    result = run(tmp_path, min_size=2, max_size=4)
    assert_passed(result)
    assert result["debits"] == dict(entries=8, read_bytes=24, hashed_inodes=4)
    assert result["skipped_counts"] == dict(size=2, suffix=2)
    encoded = json.dumps(result)
    assert "private.log" not in encoded and "upper.NPY" not in encoded
    assert "small.npy" not in encoded and "large.npy" not in encoded


def test_known_symlinks_and_nonregular_files_are_not_followed(tmp_path, audit):
    root, outside = tmp_path / "root", tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.npy").write_bytes(b"do-not-read-this")
    a, b = pair(root)
    (root / "linked.npy").symlink_to(outside / "secret.npy")
    (root / "directory").symlink_to(outside, target_is_directory=True)
    (root / "broken.json").symlink_to(outside / "missing")
    os.mkfifo(root / "pipe.npy")
    opened, scans, reads = audit()
    result = run(root)
    assert_passed(result)
    assert not opened and not scans
    assert result["skipped_counts"] == dict(symlink=3, not_regular=1)
    assert {identity for identity, _, _ in reads} == {
        (a.stat().st_dev, a.stat().st_ino), (b.stat().st_dev, b.stat().st_ino)}


@pytest.mark.parametrize("kind", ["relative", "dot", "dotdot", "double", "trailing", "nul", "bytes"])
def test_bad_root_names_are_retained_failures(tmp_path, kind):
    names = dict(relative="relative", dot=str(tmp_path) + "/.", dotdot=str(tmp_path) + "/../x",
        double="/" + str(tmp_path), trailing=str(tmp_path) + "/", nul=str(tmp_path) + "\x00x",
        bytes=os.fsencode(tmp_path))
    result = run([names[kind]])
    assert_failed(result, "invalid_root")
    assert result["debits"] == dict(entries=0, read_bytes=0, hashed_inodes=0)


@pytest.mark.parametrize("roots", [[], None, "scalar", b"bytes", [None], [object()]])
def test_invalid_root_collections_always_return_json_safe_dict(roots):
    result = inv.inventory(roots, deadline=100, clock=lambda: 1)
    assert_failed(result)


def test_duplicate_nested_and_lexically_interleaved_roots(tmp_path):
    a, other, sub = tmp_path / "a", tmp_path / "a-other", tmp_path / "a" / "sub"
    a.mkdir()
    other.mkdir()
    sub.mkdir()
    for roots in ([a, a], [a, sub], [a, other, sub], [sub, other, a]):
        result = run(roots)
        assert_failed(result, "duplicate_or_nested_roots")
        assert result["debits"]["entries"] == 0
    assert_passed(run([a, other]))


@pytest.mark.parametrize("kind", ["root_link", "parent_link", "file", "missing"])
def test_roots_require_real_directories_without_any_symlink_component(tmp_path, kind, audit):
    real = tmp_path / "real"
    real.mkdir()
    (real / "child").mkdir()
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)
    file = tmp_path / "file"
    file.write_bytes(b"x")
    roots = dict(root_link=link, parent_link=link / "child", file=file, missing=tmp_path / "missing")
    opened, scans, reads = audit()
    result = run(roots[kind])
    assert_failed(result)
    assert not opened and not scans and not reads


@pytest.mark.parametrize("name", ["", ".", "..", "../escape.npy", "/absolute.npy", "nul\x00.npy", b"bytes.npy"])
def test_invalid_enumerated_names_are_debited_without_opening(tmp_path, monkeypatch, name):
    closed = []
    @contextmanager
    def names(fd):
        try:
            yield iter([SimpleNamespace(name=name)])
        finally:
            closed.append(True)
    monkeypatch.setattr(inv.os, "scandir", names)
    result = run(tmp_path)
    assert_failed(result, "invalid_entry_name")
    assert result["debits"]["entries"] == 1 and closed == [True]


@pytest.mark.parametrize("deadline", [float("nan"), float("inf"), -float("inf"), 0, 1, -1, True, "100", None])
def test_deadline_must_be_finite_and_future(tmp_path, deadline):
    assert_failed(run(tmp_path, deadline=deadline), "invalid_deadline")


@pytest.mark.parametrize("field", ["max_entries", "max_read_bytes", "min_size", "max_size"])
@pytest.mark.parametrize("value", [-1, float("nan"), float("inf"), -float("inf"), True, "1", 1.5, None])
def test_invalid_limits_never_escape_or_export_nonfinite_values(tmp_path, field, value):
    result = run(tmp_path, **{field: value})
    assert_failed(result, "invalid_limits")
    assert result["debits"]["read_bytes"] == 0


@pytest.mark.parametrize("options", [dict(max_entries=0), dict(max_entries=inv.ENTRY_CAP + 1),
    dict(max_read_bytes=inv.READ_CAP + 1), dict(max_size=inv.FILE_CAP + 1), dict(min_size=3, max_size=2)])
def test_caps_and_size_order_are_enforced(tmp_path, options):
    assert_failed(run(tmp_path, **options), "invalid_limits")


@pytest.mark.parametrize("now", [float("nan"), float("inf"), -float("inf"), -1, True, None])
def test_bad_clock_hooks_are_retained(tmp_path, now):
    assert_failed(run(tmp_path, clock=lambda: now), "invalid_clock")


def test_default_clock_is_monotonic(tmp_path, monkeypatch):
    monkeypatch.setattr(inv.time, "monotonic", lambda: 7)
    result = inv.inventory([tmp_path], deadline=8)
    assert_passed(result)
    assert result["observed_at"] == 7


@pytest.mark.parametrize("cap", [1, 2])
def test_entry_budget_stops_before_another_name_and_never_passes_partial(tmp_path, cap, audit):
    pair(tmp_path)
    (tmp_path / "third.json").write_bytes(b"private-payload")
    opened, scans, reads = audit()
    result = run(tmp_path, max_entries=cap)
    assert_failed(result, "entry_budget_exhausted")
    assert result["debits"] == dict(entries=cap, read_bytes=0, hashed_inodes=0)
    assert not opened and not scans and not reads and not result["completed_prefix"]


def test_exact_entry_cap_fails_conservatively_without_eof_probe(tmp_path):
    (tmp_path / "a.npy").write_bytes(b"x")
    assert_failed(run(tmp_path, max_entries=1), "entry_budget_exhausted")


@pytest.mark.parametrize("budget, prefix", [(0, 0), (4, 0), (8, 1), (12, 1)])
def test_read_budget_exact_debits_and_completed_prefix(tmp_path, budget, prefix, audit):
    pair(tmp_path, b"12345678")
    opened, scans, reads = audit()
    result = run(tmp_path, max_read_bytes=budget)
    assert_failed(result, "read_budget_exhausted")
    assert result["debits"] == dict(entries=2, read_bytes=budget, hashed_inodes=prefix)
    assert len(result["completed_prefix"]) == prefix
    assert sum(size for _, size, _ in reads) == budget
    assert not opened and not scans


def test_exact_read_budget_succeeds_and_chunks_are_bounded(tmp_path, monkeypatch, audit):
    pair(tmp_path, b"12345678")
    monkeypatch.setattr(inv, "CHUNK_BYTES", 3)
    opened, scans, reads = audit()
    result = run(tmp_path, max_read_bytes=32)
    assert_passed(result)
    assert result["debits"]["read_bytes"] == 32
    assert [size for _, size, _ in reads] == [3, 3, 2] * 4
    assert not opened and not scans


@pytest.mark.parametrize("now, reason", [(100, "deadline_exhausted"), (0.5, "invalid_clock"),
                                         (-1, "invalid_clock"), (float("nan"), "invalid_clock")])
def test_time_or_clock_race_after_read_keeps_exact_debit(tmp_path, monkeypatch, now, reason):
    pair(tmp_path, b"12345678")
    state, read = [1], os.read
    def late(fd, amount):
        raw = read(fd, amount)
        state[0] = now
        return raw
    monkeypatch.setattr(inv.os, "read", late)
    result = run(tmp_path, clock=lambda: state[0])
    assert_failed(result, reason)
    assert result["debits"]["read_bytes"] == 8 and result["completed_prefix"] == []


@pytest.mark.parametrize("field, value", [("st_size", -1), ("st_blocks", -1), ("st_nlink", -1),
    ("st_nlink", 0), ("st_dev", -1), ("st_ino", -1), ("st_mode", -1), ("st_uid", -1),
    ("st_gid", -1), ("st_mtime_ns", float("nan")), ("st_ctime_ns", 1.5)])
def test_negative_or_invalid_stat_hooks_fail_before_read(tmp_path, field, value):
    pair(tmp_path)
    def hook(info, path, phase):
        return changed(info, **{field: value}) if phase == "entry" else info
    result = run(tmp_path, stat_hook=hook)
    assert_failed(result, "invalid_stat")
    assert result["debits"]["entries"] == 1 and result["debits"]["read_bytes"] == 0


@pytest.mark.parametrize("phase", ["file_open", "file_after_read", "file_path_after_read", "file_verify",
                                  "directory_after", "directory_verify"])
def test_changed_stat_identity_fails_with_prefix_and_postread_evidence(tmp_path, phase):
    pair(tmp_path, b"12345678")
    def hook(info, path, current):
        return changed(info, st_mtime_ns=info.st_mtime_ns + 1) if current == phase else info
    result = run(tmp_path, stat_hook=hook)
    assert_failed(result, "changed_input")
    if phase in ("file_after_read", "file_path_after_read"):
        assert result["debits"]["read_bytes"] == 8
    if phase in ("file_verify", "directory_verify"):
        assert len(result["completed_prefix"]) == 2
        assert all(row["stat_after_read"] for row in result["completed_prefix"])


def test_unhashed_singleton_is_still_stat_verified(tmp_path):
    file = tmp_path / "a.npy"
    file.write_bytes(b"x")
    def hook(info, path, phase):
        return changed(info, st_size=2) if phase == "file_verify" else info
    result = run(tmp_path, stat_hook=hook)
    assert_failed(result, "changed_input")
    assert result["debits"]["read_bytes"] == 0 and result["completed_prefix"] == []


@pytest.mark.parametrize("mutation", ["grow", "truncate", "same_size", "replace_symlink"])
def test_real_file_mutation_during_hash_is_not_partial_success(tmp_path, mutation):
    a, b = pair(tmp_path, b"12345678")
    class MutatingHash:
        def __init__(self):
            self.inner = hashlib.sha256()
        def update(self, raw):
            self.inner.update(raw)
            if mutation == "grow":
                a.write_bytes(b"123456789")
            elif mutation == "truncate":
                a.write_bytes(b"")
            elif mutation == "same_size":
                a.write_bytes(b"87654321")
            else:
                a.unlink()
                a.symlink_to(b)
        def hexdigest(self):
            return self.inner.hexdigest()
    def coarse_metadata(info, path, phase):
        return changed(info, st_mtime_ns=1, st_ctime_ns=1)
    result = run(tmp_path, hasher_factory=MutatingHash,
                 stat_hook=coarse_metadata if mutation == "same_size" else None)
    assert_failed(result)
    if mutation == "same_size":
        assert result["error"]["phase"] == "content_verify"
        assert 24 <= result["debits"]["read_bytes"] <= 32
        assert len(result["completed_prefix"]) == 2
    else:
        assert result["debits"]["read_bytes"] == 8 and result["completed_prefix"] == []


def test_verification_reads_share_the_original_budget(tmp_path):
    pair(tmp_path, b"12345678")
    result = run(tmp_path, max_read_bytes=16)
    assert_failed(result, "read_budget_exhausted")
    assert result["debits"] == dict(entries=2, read_bytes=16, hashed_inodes=2)
    assert len(result["completed_prefix"]) == 2
    assert all(row["stat_after_verify"] is None for row in result["completed_prefix"])


def test_symlink_substitution_before_open_is_not_followed(tmp_path, monkeypatch):
    root = tmp_path / "root"
    a, _ = pair(root)
    outside = tmp_path / "outside.npy"
    outside.write_bytes(b"secret-outside")
    real_open = os.open
    swapped = []
    def substitute(name, flags, **kwargs):
        if name == a.name and not flags & os.O_DIRECTORY and not swapped:
            a.unlink()
            a.symlink_to(outside)
            swapped.append(True)
        return real_open(name, flags, **kwargs)
    monkeypatch.setattr(inv.os, "open", substitute)
    result = run(root)
    assert_failed(result)
    assert swapped and result["debits"]["read_bytes"] == 0


@pytest.mark.parametrize("stage", ["factory", "update", "digest"])
def test_hashlib_exception_custody_retains_prefix_debits_and_not_private_text(tmp_path, stage, audit):
    pair(tmp_path, b"raw-private-secret")
    calls = []
    class AuthoredHashError(RuntimeError):
        pass
    class Hash:
        def __init__(self, fail):
            self.fail, self.inner = fail, hashlib.sha256()
        def update(self, raw):
            if self.fail and stage == "update":
                raise AuthoredHashError("raw-private-secret from update")
            self.inner.update(raw)
        def hexdigest(self):
            if self.fail and stage == "digest":
                raise AuthoredHashError("raw-private-secret from digest")
            return self.inner.hexdigest()
    def factory():
        calls.append(True)
        if len(calls) == 2 and stage == "factory":
            raise AuthoredHashError("raw-private-secret from factory")
        return Hash(len(calls) == 2)
    opened, scans, _ = audit()
    result = run(tmp_path, hasher_factory=factory)
    assert_failed(result, "scan_exception")
    assert result["error"]["exception_type"].endswith(".AuthoredHashError")
    assert result["error"]["phase"] == "hasher_" + ("digest" if stage == "digest" else stage)
    assert result["debits"]["hashed_inodes"] == 1 and len(result["completed_prefix"]) == 1
    assert result["debits"]["read_bytes"] == len(b"raw-private-secret") * (1 if stage == "factory" else 2)
    assert "raw-private-secret" not in json.dumps(result)
    assert not opened and not scans


def test_io_exception_custody_charges_only_returned_bytes(tmp_path, monkeypatch):
    pair(tmp_path, b"12345678")
    real_read, calls = os.read, []
    monkeypatch.setattr(inv, "CHUNK_BYTES", 4)
    def read(fd, size):
        calls.append(size)
        if len(calls) == 2:
            raise OSError(errno.EIO, "private-error-text")
        return real_read(fd, size)
    monkeypatch.setattr(inv.os, "read", read)
    result = run(tmp_path)
    assert_failed(result, "scan_exception")
    assert result["debits"]["read_bytes"] == 4 and not result["completed_prefix"]
    assert result["error"]["errno"] == errno.EIO
    assert "private-error-text" not in json.dumps(result)


def test_noatime_is_attempted_and_permission_fallback_remains_read_only(tmp_path, monkeypatch):
    pair(tmp_path)
    if not hasattr(os, "O_NOATIME"):
        pytest.skip("platform has no O_NOATIME")
    real_open, attempts = os.open, []
    def open_at(name, flags, **kwargs):
        assert flags & os.O_NOFOLLOW
        assert not flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC)
        attempts.append((name, bool(flags & os.O_NOATIME)))
        if flags & os.O_NOATIME:
            raise PermissionError(errno.EPERM, "synthetic noatime restriction")
        return real_open(name, flags, **kwargs)
    monkeypatch.setattr(inv.os, "open", open_at)
    result = run(tmp_path)
    assert_passed(result)
    assert all(attempts[i][1] and not attempts[i + 1][1] for i in range(0, len(attempts), 2))


def test_raw_json_values_are_never_decoded_or_exported(tmp_path, monkeypatch):
    raw = b'{"private_strategy":"never-export-this-value"}'
    for name in ("a.json", "b.json"):
        (tmp_path / name).write_bytes(raw)
    def no_decode(*args, **kwargs):
        raise AssertionError("JSON decode is forbidden")
    monkeypatch.setattr(json, "loads", no_decode)
    result = run(tmp_path)
    assert_passed(result)
    encoded = json.dumps(result)
    assert "never-export-this-value" not in encoded and "private_strategy" not in encoded
    assert result["groups"][0]["sha256"] == hashlib.sha256(raw).hexdigest()


def test_every_indexed_directory_gets_final_identity_verification(tmp_path):
    nested = tmp_path / "one" / "two"
    nested.mkdir(parents=True)
    pair(nested)
    seen = []
    def hook(info, path, phase):
        if phase == "directory_verify":
            seen.append(path)
        return info
    assert_passed(run(tmp_path, stat_hook=hook))
    assert set(seen) == {str(tmp_path), str(tmp_path / "one"), str(nested)}


def test_stdlib_only_source_has_no_domain_imports_or_mutation_calls():
    import ast
    import sys
    tree = ast.parse(Path(inv.__file__).read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            assert all(alias.name.split(".")[0] in sys.stdlib_module_names for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0 and node.module.split(".")[0] in sys.stdlib_module_names
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            assert node.func.attr not in {"unlink", "link", "chmod", "write", "write_bytes", "write_text"}
