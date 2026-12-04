"""Frozen v2 publication protocol for a single POSIX local audit producer.

Pending is durable before any chunk. Completion uses the shared checkpoint
primitive; only its successful return permits pending removal. Readers must
not certify a v2 completion while pending is present, even if completion.json
is visible. No recovery path rewrites either historical completion or chunks.
"""

import json
import os
from pathlib import Path

from quantbt.optimization.continuation.storage import read_checkpoint, write_checkpoint

from .identity import canonical


LEGACY_SCHEMA = "quantbt.mode5.diagnostic_audit.v1"
COMPLETION_SCHEMA = "quantbt.mode5.diagnostic_audit.v2"
PUBLICATION_VERSION = 2
PENDING_NAME = "publication_pending.json"
DURABILITY = "POSIX_LOCAL_PENDING_V2"
_PENDING_RECORD = dict(schema="quantbt.mode5.diagnostic_pending.v1",
    completion_schema=COMPLETION_SCHEMA, publication_version=PUBLICATION_VERSION)


class PublicationCleanupError(OSError):
    """Data commit succeeded; pending cleanup alone failed, possibly after unlink."""

    data_committed = True

    def __init__(self, directory, error):
        self.directory = Path(directory)
        self.cleanup_error = error
        super().__init__(f"diagnostic completion is durable; pending cleanup failed: {error}")


def sync_directory(directory):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def begin(directory):
    """Make pending and all newly created directory entries durable before use."""
    directory = Path(directory)
    missing = []
    ancestor = directory
    while not ancestor.exists():
        missing.append(ancestor)
        ancestor = ancestor.parent
    directory.mkdir(parents=True, mode=0o700)
    write_checkpoint(directory / PENDING_NAME, canonical(_PENDING_RECORD))
    # Sync bottom-up through the first existing ancestor, not just the leaf.
    for path in missing:
        sync_directory(path.parent)


def pending(directory):
    path = Path(directory) / PENDING_NAME
    if path.is_symlink():
        raise ValueError("symlinked audit publication pending sentinel")
    try:
        raw = read_checkpoint(path)
    except FileNotFoundError:
        # A concurrent release is safe only because completion is already durable.
        return False
    record = json.loads(raw)
    if (not isinstance(record, dict) or record != _PENDING_RECORD
            or type(record.get("publication_version")) is not int):
        raise ValueError("invalid audit publication pending sentinel/version")
    return True


def validate_version(marker, *, has_pending):
    if not isinstance(marker, dict):
        raise ValueError("invalid audit completion record")
    schema = marker.get("schema")
    if schema == LEGACY_SCHEMA:
        if has_pending or "publication_version" in marker:
            raise ValueError("legacy audit publication version/pending mismatch")
    elif schema == COMPLETION_SCHEMA:
        if (type(marker.get("publication_version")) is not int
                or marker["publication_version"] != PUBLICATION_VERSION
                or marker.get("crash_durable") != DURABILITY):
            raise ValueError("invalid audit publication version/protocol")
    else:
        raise ValueError("unknown diagnostic audit completion schema/version")


def release_pending(directory):
    """Call only after completion file and directory fsync have both succeeded.

    An unlink/cleanup-fsync failure cannot undo that data commit. Keep its
    original exception available, and do not recreate pending or edit completion.
    A crash before cleanup fsync may conservatively restore pending.
    """
    try:
        (Path(directory) / PENDING_NAME).unlink()
        sync_directory(directory)
    except OSError as exc:
        raise PublicationCleanupError(directory, exc) from exc
