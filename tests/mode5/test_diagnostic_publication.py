"""Storage-only publication controls; all rows are synthetic PRUNED attempts.

Finite child-death roster: completion_renamed, completion_durable,
pending_unlinked. These are process-death barriers, not power-loss emulation.
"""

import json
import multiprocessing
import os
import signal
import stat

import pytest

from quantbt.core.research_audit import ResearchAuditWriteError
from quantbt.optimization.continuation import storage
from tools.mode5_diagnostics import audit_publication as publication
from tools.mode5_diagnostics.audit import DiagnosticAudit, TrialRecord, recover


def pruned():
    return TrialRecord("0", "raw-0", "effective-0", "PRUNED", reason="synthetic storage control")


def populated(directory):
    owner = DiagnosticAudit(directory, chunk_rows=1)
    owner.append_trials([pruned()])
    return owner


def close(owner, *, cancelled=False):
    return owner.close(expected_trial_ids=["0", "1"] if cancelled else ["0"],
        expected_rows={"trial_ledger": 2 if cancelled else 1}, cancelled=cancelled,
        reason="synthetic stop" if cancelled else None,
        missing_range={"first_trial": 1} if cancelled else None)


def replace_json(path, payload):
    path.write_text(json.dumps(payload), encoding="utf-8")


@pytest.mark.parametrize("cancelled", [False, True], ids=["success", "cancel"])
def test_v2_durable_success_and_cancel_release_pending(tmp_path, cancelled):
    owner = populated(tmp_path / "audit")
    assert publication.pending(owner.directory)
    result = close(owner, cancelled=cancelled)
    assert result["status"] == ("PARTIAL_CANCELLED" if cancelled else "COMPLETE")
    assert result["durability"] == publication.DURABILITY
    assert result["marker"]["publication_version"] == 2
    assert result["marker"]["schema"] == publication.COMPLETION_SCHEMA
    assert not result["pending"] and not publication.pending(owner.directory)
    assert result["rows"]["trial_ledger"] == [pruned().__dict__]


@pytest.mark.parametrize("cancelled", [False, True], ids=["success", "cancel"])
@pytest.mark.parametrize("boundary", ["file", "directory"])
def test_completion_fsync_failure_retains_pending_and_original_error(tmp_path, monkeypatch, cancelled, boundary):
    owner = populated(tmp_path / "audit")
    failure = OSError("synthetic late completion fsync failure")
    fsync = storage.os.fsync

    def fail_completion(fd):
        is_directory = stat.S_ISDIR(os.fstat(fd).st_mode)
        if is_directory == (boundary == "directory"):
            raise failure
        return fsync(fd)

    monkeypatch.setattr(storage.os, "fsync", fail_completion)
    with pytest.raises(OSError) as raised:
        close(owner, cancelled=cancelled)
    assert raised.value is failure
    assert not isinstance(raised.value, publication.PublicationCleanupError)
    result = recover(owner.directory)
    assert result["status"] == "PARTIAL_INTERRUPTED"
    assert result["pending"] and result["durability"] == "NOT_CERTIFIED"
    assert result["rows"]["trial_ledger"] == [pruned().__dict__]
    marker_path = owner.directory / "completion.json"
    assert marker_path.exists() == (boundary == "directory")
    if boundary == "directory":
        before = marker_path.read_bytes()
        assert result["marker"]["status"] == ("PARTIAL_CANCELLED" if cancelled else "COMPLETE")
        assert recover(owner.directory)["status"] == "PARTIAL_INTERRUPTED"
        assert marker_path.read_bytes() == before


@pytest.mark.parametrize("boundary", ["file", "directory", "parent"])
def test_pending_initialization_fsync_failure_prevents_chunk_publication(tmp_path, monkeypatch, boundary):
    directory = tmp_path / "new-parent" / "audit"
    failure = OSError("synthetic pending initialization fsync failure")
    fsync = storage.os.fsync
    directory_syncs = 0

    def fail_pending(fd):
        nonlocal directory_syncs
        is_directory = stat.S_ISDIR(os.fstat(fd).st_mode)
        if is_directory:
            directory_syncs += 1
        if ((boundary == "file" and not is_directory)
                or (boundary == "directory" and is_directory and directory_syncs == 1)
                or (boundary == "parent" and is_directory and directory_syncs == 2)):
            raise failure
        return fsync(fd)

    monkeypatch.setattr(storage.os, "fsync", fail_pending)
    with pytest.raises(OSError) as raised:
        DiagnosticAudit(directory, chunk_rows=1)
    assert raised.value is failure
    assert not list(directory.glob("*-*.json"))
    assert not (directory / "completion.json").exists()
    assert recover(directory)["status"] == "PARTIAL_INTERRUPTED"


def test_chunk_late_fsync_failure_preserves_rows_without_completion(tmp_path, monkeypatch):
    owner = DiagnosticAudit(tmp_path / "audit", chunk_rows=1)
    fsync = storage.os.fsync
    failure = OSError("synthetic chunk directory fsync failure")

    def fail_directory(fd):
        if stat.S_ISDIR(os.fstat(fd).st_mode):
            raise failure
        return fsync(fd)

    monkeypatch.setattr(storage.os, "fsync", fail_directory)
    with pytest.raises(ResearchAuditWriteError) as raised:
        owner.append_trials([pruned()])
    assert raised.value.__cause__ is failure
    with pytest.raises(ValueError, match="incomplete"):
        close(owner)
    result = recover(owner.directory)
    assert result["status"] == "PARTIAL_INTERRUPTED" and result["pending"]
    assert result["rows"]["trial_ledger"] == [pruned().__dict__]
    assert result["marker"] is None


@pytest.mark.parametrize("boundary", ["unlink", "cleanup_fsync"])
def test_post_commit_cleanup_error_is_distinct_and_sealed(tmp_path, monkeypatch, boundary):
    owner = populated(tmp_path / "audit")
    marker_path = owner.directory / "completion.json"
    failure = OSError("synthetic pending cleanup failure")
    completion_bytes = []

    if boundary == "unlink":
        unlink = type(owner.directory).unlink

        def fail_unlink(path, *args, **kwargs):
            if path.name == publication.PENDING_NAME:
                completion_bytes.append(marker_path.read_bytes())
                raise failure
            return unlink(path, *args, **kwargs)

        monkeypatch.setattr(type(owner.directory), "unlink", fail_unlink)
    else:
        fsync = storage.os.fsync

        def fail_cleanup(fd):
            if (stat.S_ISDIR(os.fstat(fd).st_mode)
                    and not (owner.directory / publication.PENDING_NAME).exists()):
                completion_bytes.append(marker_path.read_bytes())
                raise failure
            return fsync(fd)

        monkeypatch.setattr(storage.os, "fsync", fail_cleanup)
    with pytest.raises(publication.PublicationCleanupError, match="completion is durable") as raised:
        close(owner)
    assert raised.value.data_committed is True
    assert raised.value.cleanup_error is failure and raised.value.__cause__ is failure
    assert marker_path.read_bytes() == completion_bytes[0]
    with pytest.raises(ValueError, match="sealed"):
        close(owner)
    result = recover(owner.directory)
    assert result["pending"] == (boundary == "unlink")
    assert result["status"] == ("PARTIAL_INTERRUPTED" if boundary == "unlink" else "COMPLETE")
    assert result["durability"] == ("NOT_CERTIFIED" if boundary == "unlink" else publication.DURABILITY)


@pytest.mark.parametrize("raw", ["{", "null", "[]", "{}",
    '{"schema":"quantbt.mode5.diagnostic_pending.v1","completion_schema":"quantbt.mode5.diagnostic_audit.v2","publication_version":3}',
    '{"schema":"quantbt.mode5.diagnostic_pending.v1","completion_schema":"quantbt.mode5.diagnostic_audit.v2","publication_version":2.0}'],
    ids=["invalid_json", "null", "array", "missing_fields", "future_version", "noninteger_version"])
def test_malformed_pending_never_certifies_completion(tmp_path, raw):
    owner = populated(tmp_path / "audit")
    close(owner)
    (owner.directory / publication.PENDING_NAME).write_text(raw, encoding="utf-8")
    with pytest.raises(ValueError):
        recover(owner.directory)


@pytest.mark.parametrize("name", [publication.PENDING_NAME, "completion.json"])
def test_symlinked_publication_records_are_rejected(tmp_path, name):
    owner = populated(tmp_path / "audit")
    close(owner)
    path = owner.directory / name
    target = tmp_path / "record.json"
    if path.exists():
        path.rename(target)
    path.symlink_to(target)
    with pytest.raises(ValueError, match="symlinked"):
        recover(owner.directory)


@pytest.mark.parametrize("field,value", [("schema", "quantbt.mode5.diagnostic_audit.v3"),
    ("publication_version", None), ("publication_version", 3),
    ("publication_version", 2.0), ("publication_version", True),
    ("crash_durable", "POSIX_LOCAL_CHUNKS_AND_FINAL_MARKER")],
    ids=["unknown_schema", "missing_version", "future_version", "float_version", "bool_version", "old_protocol"])
def test_completion_version_protocol_validation(tmp_path, field, value):
    owner = populated(tmp_path / "audit")
    marker = close(owner)["marker"]
    if value is None:
        marker.pop(field)
    else:
        marker[field] = value
    replace_json(owner.directory / "completion.json", marker)
    with pytest.raises(ValueError, match="schema/version|version/protocol"):
        recover(owner.directory)


@pytest.mark.parametrize("marker", [None, [], "completion"])
def test_nonobject_completion_is_rejected(tmp_path, marker):
    owner = populated(tmp_path / "audit")
    close(owner)
    replace_json(owner.directory / "completion.json", marker)
    with pytest.raises(ValueError, match="completion record"):
        recover(owner.directory)


@pytest.mark.parametrize("cancelled", [False, True], ids=["complete", "cancelled"])
def test_legacy_logical_status_is_not_newly_durability_certified(tmp_path, cancelled):
    owner = populated(tmp_path / "audit")
    marker = close(owner, cancelled=cancelled)["marker"]
    marker["schema"] = publication.LEGACY_SCHEMA
    marker.pop("publication_version")
    marker["crash_durable"] = "POSIX_LOCAL_CHUNKS_AND_FINAL_MARKER"
    marker_path = owner.directory / "completion.json"
    replace_json(marker_path, marker)
    before = marker_path.read_bytes()
    result = recover(owner.directory)
    assert result["status"] == ("PARTIAL_CANCELLED" if cancelled else "COMPLETE")
    assert result["durability"] == "LEGACY_UNCERTIFIED" and not result["pending"]
    assert result["marker"] == marker and marker_path.read_bytes() == before


@pytest.mark.parametrize("mismatch", ["version", "pending"])
def test_legacy_marker_cannot_claim_v2_protocol(tmp_path, mismatch):
    owner = populated(tmp_path / "audit")
    pending_bytes = (owner.directory / publication.PENDING_NAME).read_bytes()
    marker = close(owner)["marker"]
    marker["schema"] = publication.LEGACY_SCHEMA
    if mismatch == "pending":
        marker.pop("publication_version")
        (owner.directory / publication.PENDING_NAME).write_bytes(pending_bytes)
    replace_json(owner.directory / "completion.json", marker)
    with pytest.raises(ValueError, match="legacy.*mismatch"):
        recover(owner.directory)


def test_missing_pending_blocks_export_and_completion(tmp_path):
    owner = DiagnosticAudit(tmp_path / "audit", chunk_rows=1)
    (owner.directory / publication.PENDING_NAME).unlink()
    with pytest.raises(ResearchAuditWriteError, match="pending sentinel"):
        owner.append_trials([pruned()])
    with pytest.raises(ValueError, match="pending sentinel"):
        close(owner)
    assert recover(owner.directory)["status"] == "PARTIAL_INTERRUPTED"
    assert not list(owner.directory.glob("*-*.json"))


def test_publication_io_order_includes_new_parent_entries(tmp_path, monkeypatch):
    directory = tmp_path / "new-parent" / "audit"
    events = []
    replace = storage.os.replace
    fsync = storage.os.fsync
    unlink = type(directory).unlink
    sync = publication.sync_directory
    synced_directories = []
    active = None

    def record_replace(source, destination):
        nonlocal active
        result = replace(source, destination)
        active = destination.name
        events.append(("replace", active))
        return result

    def record_fsync(fd):
        kind = "directory" if stat.S_ISDIR(os.fstat(fd).st_mode) else "file"
        result = fsync(fd)
        events.append(("fsync", kind, active))
        return result

    def record_unlink(path, *args, **kwargs):
        result = unlink(path, *args, **kwargs)
        events.append(("unlink", path.name))
        return result

    def record_sync(path):
        result = sync(path)
        synced_directories.append(path)
        return result

    monkeypatch.setattr(storage.os, "replace", record_replace)
    monkeypatch.setattr(storage.os, "fsync", record_fsync)
    monkeypatch.setattr(type(directory), "unlink", record_unlink)
    monkeypatch.setattr(publication, "sync_directory", record_sync)
    owner = populated(directory)
    close(owner)
    pending = publication.PENDING_NAME
    chunk = "trial_ledger-00000000.json"
    assert events == [
        ("fsync", "file", None), ("replace", pending),
        ("fsync", "directory", pending), ("fsync", "directory", pending),
        ("fsync", "directory", pending),
        ("fsync", "file", pending), ("replace", chunk), ("fsync", "directory", chunk),
        ("fsync", "file", chunk), ("replace", "completion.json"),
        ("fsync", "directory", "completion.json"), ("unlink", pending),
        ("fsync", "directory", "completion.json")]
    assert synced_directories == [directory.parent, tmp_path, directory]


def _publication_child(directory, boundary, connection):
    from unittest.mock import patch

    def barrier():
        connection.send(boundary)
        while True:
            signal.pause()

    owner = populated(directory)
    replace = storage.os.replace
    release = publication.release_pending
    sync = publication.sync_directory

    def stop_after_replace(source, destination):
        result = replace(source, destination)
        if destination.name == "completion.json" and boundary == "completion_renamed":
            barrier()
        return result

    def stop_before_release(path):
        if boundary == "completion_durable":
            barrier()
        return release(path)

    def stop_before_cleanup_sync(path):
        if boundary == "pending_unlinked" and not (path / publication.PENDING_NAME).exists():
            barrier()
        return sync(path)

    with patch.object(storage.os, "replace", stop_after_replace), \
            patch.object(publication, "release_pending", stop_before_release), \
            patch.object(publication, "sync_directory", stop_before_cleanup_sync):
        close(owner)


@pytest.mark.skipif(os.name != "posix", reason="publication requires POSIX local storage")
@pytest.mark.parametrize("boundary", ["completion_renamed", "completion_durable", "pending_unlinked"])
def test_child_death_at_publication_barriers(tmp_path, boundary):
    context = multiprocessing.get_context("fork")
    receiver, sender = context.Pipe(duplex=False)
    directory = tmp_path / "audit"
    child = context.Process(target=_publication_child, args=(directory, boundary, sender))
    child.start()
    sender.close()
    try:
        assert receiver.poll(10), f"child did not reach {boundary}"
        assert receiver.recv() == boundary
        os.kill(child.pid, signal.SIGKILL)
        child.join(10)
        assert child.exitcode == -signal.SIGKILL
    finally:
        if child.is_alive():
            child.kill()
            child.join(10)
        receiver.close()
        child.close()
    marker_path = directory / "completion.json"
    before = marker_path.read_bytes()
    result = recover(directory)
    released = boundary == "pending_unlinked"
    assert result["status"] == ("COMPLETE" if released else "PARTIAL_INTERRUPTED")
    assert result["pending"] is not released
    assert result["durability"] == (publication.DURABILITY if released else "NOT_CERTIFIED")
    assert result["rows"]["trial_ledger"] == [pruned().__dict__]
    assert marker_path.read_bytes() == before
